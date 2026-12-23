"""Hybrid persistence layer for TechWise: uses Supabase (PostgreSQL + Auth) when configured,
and falls back to local SQLite automatically when offline or unconfigured.
"""

from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
import re
import sqlite3
import uuid
import requests
import streamlit as st

DB_PATH = "techwise_chats.db"


def _get_secret(name: str) -> str | None:
    try:
        if name in st.secrets:
            val = str(st.secrets[name]).strip()
            if val and not val.startswith("your-"):
                return val
    except Exception:
        pass
    return os.getenv(name)


def _sb_creds() -> tuple[str, str] | None:
    url = _get_secret("SUPABASE_URL")
    key = _get_secret("SUPABASE_KEY")
    if url and key:
        clean_url = re.sub(r"/rest/v1/?$", "", url.strip().rstrip("/"))
        return clean_url, key
    return None


def _set_db_err(msg: str | None) -> None:
    try:
        if msg:
            st.session_state["_db_err"] = msg[:180]
        else:
            st.session_state.pop("_db_err", None)
    except Exception:
        pass


def auth_enabled() -> bool:
    return _sb_creds() is not None


def _sb_headers(key: str, extra: dict | None = None) -> dict:
    h = {"apikey": key, "Content-Type": "application/json"}
    if key.startswith("eyJ"):
        h["Authorization"] = f"Bearer {key}"
    if extra:
        h.update(extra)
    return h


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# --------------------------------------------------------------------------- SQLite fallback
def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _init_sqlite() -> None:
    with closing(_connect()) as conn, conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL DEFAULT 'legacy',
                title TEXT NOT NULL,
                category TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                build_json TEXT,
                is_error INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS shared_builds (
                id TEXT PRIMARY KEY,
                build_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT,
                conversation_id TEXT,
                message_index INTEGER,
                rating INTEGER NOT NULL,
                prompt_preview TEXT,
                created_at TEXT NOT NULL
            );
        """)
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(conversations)").fetchall()]
        if "user_id" not in cols:
            conn.execute("ALTER TABLE conversations ADD COLUMN user_id TEXT NOT NULL DEFAULT 'legacy'")


if not auth_enabled():
    _init_sqlite()


def _parse_build(raw) -> dict | None:
    if not raw:
        return None
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return None
    return None


# --------------------------------------------------------------------------- Auth (Supabase)
def sign_up(email: str, password: str) -> tuple[bool, dict | str]:
    creds = _sb_creds()
    if not creds:
        return False, "Cloud accounts are not configured yet."
    url, key = creds
    try:
        r = requests.post(
            f"{url}/auth/v1/signup",
            headers=_sb_headers(key),
            json={"email": email.strip(), "password": password},
            timeout=10,
        )
        data = r.json()
        if not r.ok:
            return False, data.get("msg") or data.get("error_description") or data.get("message") or "Sign up failed."
        user = data.get("user") or (data if data.get("id") else None)
        if user and (data.get("access_token") or data.get("session")):
            return True, {"id": user["id"], "email": user.get("email", email)}
        if user:
            return False, "Account created! Please check your email to confirm, then sign in."
        return False, "Sign up failed. Please try again."
    except Exception as e:
        return False, f"Network error: {e}"


def sign_in(email: str, password: str) -> tuple[bool, dict | str]:
    creds = _sb_creds()
    if not creds:
        return False, "Cloud accounts are not configured yet."
    url, key = creds
    try:
        r = requests.post(
            f"{url}/auth/v1/token?grant_type=password",
            headers=_sb_headers(key),
            json={"email": email.strip(), "password": password},
            timeout=10,
        )
        data = r.json()
        if not r.ok:
            return False, data.get("error_description") or data.get("msg") or "Invalid email or password."
        user = data.get("user", {})
        if user.get("id"):
            return True, {"id": user["id"], "email": user.get("email", email)}
        return False, "Login failed."
    except Exception as e:
        return False, f"Network error: {e}"


def _clear_db_cache() -> None:
    list_conversations.clear()
    get_messages.clear()
    get_user_context_summary.clear()

def claim_guest_chats(guest_uid: str, auth_uid: str) -> None:
    """Moves any chats created during the current guest session into the signed-in user's account."""
    if not guest_uid or not auth_uid or guest_uid == auth_uid:
        return
    if creds := _sb_creds():
        url, key = creds
        try:
            requests.patch(
                f"{url}/rest/v1/conversations?user_id=eq.{guest_uid}",
                headers=_sb_headers(key),
                json={"user_id": auth_uid},
                timeout=10,
            )
        except Exception:
            pass
    else:
        _init_sqlite()
        with closing(_connect()) as conn, conn:
            conn.execute("UPDATE conversations SET user_id = ? WHERE user_id = ?", (auth_uid, guest_uid))
    _clear_db_cache()


# --------------------------------------------------------------------------- CRUD
def create_conversation(title: str, category: str | None = None, user_id: str = "default") -> str:
    conv_id = uuid.uuid4().hex[:12]
    now = _now()
    clean_title = title.strip() or "New chat"
    if creds := _sb_creds():
        url, key = creds
        try:
            r = requests.post(
                f"{url}/rest/v1/conversations",
                headers=_sb_headers(key, {"Prefer": "return=minimal"}),
                json={"id": conv_id, "user_id": user_id, "title": clean_title,
                      "category": category, "created_at": now, "updated_at": now},
                timeout=10,
            )
            if not r.ok:
                _set_db_err(f"Save chat failed ({r.status_code}): {r.text[:120]}")
                print(f"[Supabase create_conversation error {r.status_code}]: {r.text[:200]}")
            else:
                _set_db_err(None)
        except Exception as e:
            _set_db_err(f"Save chat error: {e}")
        _clear_db_cache()
        return conv_id

    _init_sqlite()
    with closing(_connect()) as conn, conn:
        conn.execute(
            "INSERT INTO conversations (id, user_id, title, category, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            (conv_id, user_id, clean_title, category, now, now),
        )
    _clear_db_cache()
    return conv_id


def update_conversation_title(conv_id: str, title: str) -> None:
    now = _now()
    if creds := _sb_creds():
        url, key = creds
        try:
            requests.patch(
                f"{url}/rest/v1/conversations?id=eq.{conv_id}",
                headers=_sb_headers(key),
                json={"title": title.strip(), "updated_at": now},
                timeout=10,
            )
        except Exception:
            pass
        _clear_db_cache()
        return

    with closing(_connect()) as conn, conn:
        conn.execute(
            "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ?",
            (title.strip(), now, conv_id),
        )
    _clear_db_cache()


def add_message(
    conv_id: str,
    role: str,
    content: str,
    build: dict | None = None,
    is_error: bool = False,
) -> None:
    now = _now()
    if creds := _sb_creds():
        url, key = creds
        try:
            r = requests.post(
                f"{url}/rest/v1/messages",
                headers=_sb_headers(key, {"Prefer": "return=minimal"}),
                json={"conversation_id": conv_id, "role": role, "content": content,
                      "build_json": build, "is_error": is_error, "created_at": now},
                timeout=10,
            )
            if not r.ok:
                _set_db_err(f"Save msg failed ({r.status_code}): {r.text[:120]}")
                print(f"[Supabase add_message error {r.status_code}]: {r.text[:200]}")
            requests.patch(
                f"{url}/rest/v1/conversations?id=eq.{conv_id}",
                headers=_sb_headers(key),
                json={"updated_at": now},
                timeout=10,
            )
        except Exception as e:
            _set_db_err(f"Save msg error: {e}")
        _clear_db_cache()
        return

    build_json = json.dumps(build, ensure_ascii=False) if build else None
    with closing(_connect()) as conn, conn:
        conn.execute(
            """INSERT INTO messages (conversation_id, role, content, build_json, is_error, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (conv_id, role, content, build_json, int(is_error), now),
        )
        conn.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (now, conv_id))
    _clear_db_cache()


def pop_last_two_messages(conv_id: str) -> None:
    """Removes the last failed assistant reply and user prompt on retry."""
    if creds := _sb_creds():
        url, key = creds
        try:
            r = requests.get(
                f"{url}/rest/v1/messages?conversation_id=eq.{conv_id}&select=id&order=id.desc&limit=2",
                headers=_sb_headers(key),
                timeout=10,
            )
            if r.ok and (ids := [str(row["id"]) for row in r.json()]):
                requests.delete(
                    f"{url}/rest/v1/messages?id=in.({','.join(ids)})",
                    headers=_sb_headers(key),
                    timeout=10,
                )
        except Exception:
            pass
        _clear_db_cache()
        return

    with closing(_connect()) as conn, conn:
        conn.execute(
            """DELETE FROM messages WHERE id IN (
                   SELECT id FROM messages WHERE conversation_id = ?
                   ORDER BY id DESC LIMIT 2
               )""",
            (conv_id,),
        )
    _clear_db_cache()


@st.cache_data(ttl=60, show_spinner=False)
def list_conversations(user_id: str, limit: int = 12) -> list[dict]:
    if creds := _sb_creds():
        url, key = creds
        try:
            r = requests.get(
                f"{url}/rest/v1/conversations?user_id=eq.{user_id}&select=id,title,category,updated_at&order=updated_at.desc&limit={limit}",
                headers=_sb_headers(key),
                timeout=10,
            )
            if not r.ok:
                print(f"[Supabase list_conversations error {r.status_code}]: {r.text[:200]}")
                return []
            return r.json()
        except Exception as e:
            print(f"[Supabase list_conversations network error]: {e}")
            return []

    _init_sqlite()
    with closing(_connect()) as conn, conn:
        rows = conn.execute(
            "SELECT id, title, category, updated_at FROM conversations WHERE user_id = ? ORDER BY updated_at DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    return [dict(r) for r in rows]


@st.cache_data(ttl=60, show_spinner=False)
def get_messages(conv_id: str, user_id: str) -> list[dict]:
    if creds := _sb_creds():
        url, key = creds
        try:
            chk = requests.get(
                f"{url}/rest/v1/conversations?id=eq.{conv_id}&user_id=eq.{user_id}&select=id",
                headers=_sb_headers(key),
                timeout=10,
            )
            if not chk.ok or not chk.json():
                return []
            r = requests.get(
                f"{url}/rest/v1/messages?conversation_id=eq.{conv_id}&select=role,content,build_json,is_error&order=id.asc",
                headers=_sb_headers(key),
                timeout=10,
            )
            if not r.ok:
                return []
            return [
                {
                    "role": row["role"],
                    "content": row["content"],
                    "build": _parse_build(row.get("build_json")),
                    "error": bool(row.get("is_error")),
                }
                for row in r.json()
            ]
        except Exception:
            return []

    _init_sqlite()
    with closing(_connect()) as conn, conn:
        rows = conn.execute(
            """SELECT m.role, m.content, m.build_json, m.is_error
               FROM messages m
               JOIN conversations c ON c.id = m.conversation_id
               WHERE m.conversation_id = ? AND c.user_id = ?
               ORDER BY m.id ASC""",
            (conv_id, user_id),
        ).fetchall()
    return [
        {
            "role": r["role"],
            "content": r["content"],
            "build": _parse_build(r["build_json"]),
            "error": bool(r["is_error"]),
        }
        for r in rows
    ]


def delete_conversation(conv_id: str, user_id: str) -> None:
    if creds := _sb_creds():
        url, key = creds
        try:
            requests.delete(
                f"{url}/rest/v1/conversations?id=eq.{conv_id}&user_id=eq.{user_id}",
                headers=_sb_headers(key),
                timeout=10,
            )
        except Exception:
            pass
        _clear_db_cache()
        return

    with closing(_connect()) as conn, conn:
        conn.execute("DELETE FROM conversations WHERE id = ? AND user_id = ?", (conv_id, user_id))
    _clear_db_cache()

@st.cache_data(ttl=120, show_spinner=False)
def get_user_context_summary(user_id: str, exclude_conv_id: str | None = None, limit: int = 3) -> str:
    """Builds a brief summary of the user's past chats/builds for long-term context."""
    convs = [c for c in list_conversations(user_id, limit=limit + 1) if c["id"] != exclude_conv_id][:limit]
    notes = []
    for c in convs:
        msgs = get_messages(c["id"], user_id)[-4:]
        build_info = ""
        last_user = ""
        for m in reversed(msgs):
            if not build_info and m.get("build") and "parts" in m["build"]:
                parts = ", ".join(f"{k}:{p}" for k, p, _, _ in m["build"]["parts"][:4])
                build_info = f" (Built: {parts})"
            if not last_user and m["role"] == "user":
                last_user = m["content"][:80]
        notes.append(f"- Past chat '{c['title']}': {last_user}{build_info}")
    return "\n".join(notes)


# --------------------------------------------------------------------------- Shared Builds & Feedback
def save_shared_build(build: dict) -> str:
    """Stores a build snapshot for public sharing without exposing private chats."""
    sig = json.dumps({"title": build.get("title"), "parts": build.get("parts")}, sort_keys=True)
    build_id = hashlib.sha256(sig.encode()).hexdigest()[:8]
    now = _now()

    _init_sqlite()
    with closing(_connect()) as conn, conn:
        conn.execute(
            "INSERT OR REPLACE INTO shared_builds (id, build_json, created_at) VALUES (?, ?, ?)",
            (build_id, json.dumps(build, ensure_ascii=False), now),
        )

    if creds := _sb_creds():
        url, key = creds
        try:
            r = requests.post(
                f"{url}/rest/v1/shared_builds?on_conflict=id",
                headers=_sb_headers(key, {"Prefer": "resolution=merge-duplicates,return=minimal"}),
                json={"id": build_id, "build_json": build, "created_at": now},
                timeout=10,
            )
            if not r.ok:
                print(f"[Supabase save_shared_build error {r.status_code}]: {r.text[:200]}")
        except Exception as e:
            print(f"[Supabase save_shared_build network error]: {e}")

    return build_id


@st.cache_data(ttl=300, show_spinner=False)
def get_shared_build(build_id: str) -> dict | None:
    if creds := _sb_creds():
        url, key = creds
        try:
            r = requests.get(
                f"{url}/rest/v1/shared_builds?id=eq.{build_id}&select=build_json",
                headers=_sb_headers(key),
                timeout=10,
            )
            if r.ok:
                rows = r.json()
                if rows:
                    return _parse_build(rows[0].get("build_json"))
        except Exception:
            pass

    _init_sqlite()
    try:
        with closing(_connect()) as conn, conn:
            row = conn.execute("SELECT build_json FROM shared_builds WHERE id = ?", (build_id,)).fetchone()
        return _parse_build(row["build_json"]) if row else None
    except Exception:
        return None


def save_feedback(user_id: str, conv_id: str | None, msg_idx: int, rating: int, prompt_preview: str = "") -> None:
    now = _now()
    if creds := _sb_creds():
        url, key = creds
        try:
            requests.post(
                f"{url}/rest/v1/feedback",
                headers=_sb_headers(key, {"Prefer": "return=minimal"}),
                json={
                    "user_id": user_id,
                    "conversation_id": conv_id,
                    "message_index": msg_idx,
                    "rating": rating,
                    "prompt_preview": prompt_preview[:140],
                    "created_at": now,
                },
                timeout=5,
            )
        except Exception:
            pass
        return

    _init_sqlite()
    with closing(_connect()) as conn, conn:
        conn.execute(
            """INSERT INTO feedback (user_id, conversation_id, message_index, rating, prompt_preview, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (user_id, conv_id, msg_idx, rating, prompt_preview[:140], now),
        )

@st.cache_data(ttl=30, show_spinner=False)
def get_admin_stats() -> dict:
    """Fetches high-level analytics from Supabase (or local SQLite) for the admin dashboard."""
    stats = {
        "total_chats": 0,
        "unique_users": 0,
        "shared_builds": 0,
        "recent_chats": [],
        "feedback": [],
        "live_prices": [],
    }

    if creds := _sb_creds():
        url, key = creds
        headers = _sb_headers(key)
        try:
            r_c = requests.get(
                f"{url}/rest/v1/conversations?select=id,user_id,title,category,updated_at&order=updated_at.desc&limit=200",
                headers=headers, timeout=10,
            )
            if r_c.ok:
                convs = r_c.json()
                stats["total_chats"] = len(convs)
                stats["unique_users"] = len({c.get("user_id") for c in convs if c.get("user_id")})
                stats["recent_chats"] = convs[:30]

            r_s = requests.get(f"{url}/rest/v1/shared_builds?select=id&limit=500", headers=headers, timeout=10)
            if r_s.ok:
                stats["shared_builds"] = len(r_s.json())

            r_f = requests.get(
                f"{url}/rest/v1/feedback?select=rating,prompt_preview,created_at&order=created_at.desc&limit=100",
                headers=headers, timeout=10,
            )
            if r_f.ok:
                stats["feedback"] = r_f.json()

            r_p = requests.get(
                f"{url}/rest/v1/live_prices?select=cache_key,store,price,updated_at&order=updated_at.desc&limit=200",
                headers=headers, timeout=10,
            )
            if r_p.ok:
                stats["live_prices"] = r_p.json()
        except Exception as e:
            stats["error"] = str(e)
        return stats

    _init_sqlite()
    with closing(_connect()) as conn, conn:
        convs = [dict(r) for r in conn.execute(
            "SELECT id, user_id, title, category, updated_at FROM conversations ORDER BY updated_at DESC LIMIT 200"
        ).fetchall()]
        stats["total_chats"] = len(convs)
        stats["unique_users"] = len({c["user_id"] for c in convs})
        stats["recent_chats"] = convs[:30]
        stats["shared_builds"] = conn.execute("SELECT COUNT(*) FROM shared_builds").fetchone()[0]
        stats["feedback"] = [dict(r) for r in conn.execute(
            "SELECT rating, prompt_preview, created_at FROM feedback ORDER BY id DESC LIMIT 100"
        ).fetchall()]
    return stats