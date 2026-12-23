import html as html_lib
import re
import uuid
import streamlit as st
import techwise_ui as ui
import chat_db as db
import rate_limit as rl
from techwise_backend import get_techwise_reply
from datetime import datetime, timedelta, timezone

PHT = timezone(timedelta(hours=8))


def _to_pht(iso_str: str) -> str:
    try:
        dt = datetime.fromisoformat(str(iso_str).replace("Z", "+00:00"))
        return dt.astimezone(PHT).strftime("%b %d, %Y · %I:%M %p PHT")
    except Exception:
        return str(iso_str)[:16]

st.set_page_config(page_title="TechWise", page_icon="🖥️", layout="wide",
                   initial_sidebar_state="expanded")
st.markdown(ui.CSS, unsafe_allow_html=True)


def html(s: str) -> None:
    """Render raw HTML. Lines are left-stripped so Markdown never turns them into code blocks."""
    st.markdown("\n".join(line.strip() for line in s.strip().splitlines()), unsafe_allow_html=True)


# data (used for the landing page preview card)
SAMPLE_BUILD = {
    "title": "₱40K student gaming PC",
    "intro": ("₱40,000 is a great sweet spot for a student rig. This build handles schoolwork, "
              "programming and 1080p gaming without a major bottleneck between the CPU and GPU."),
    "parts": [
        ("CPU", "AMD Ryzen 5 5600", "6 cores — smooth for games, coding and multitasking", 6500),
        ("GPU", "NVIDIA RTX 4060 8GB", "High settings at 1080p, efficient on power", 18500),
        ("MOBO", "MSI B550M PRO-VDH WIFI", "AM4 board with built-in Wi-Fi, room to upgrade", 5200),
        ("RAM", "16GB (2×8GB) DDR4-3200", "Dual-channel; plenty for IDEs plus a game", 2300),
        ("SSD", "1TB NVMe PCIe Gen 4", "Fast boot and load times, space for games", 3400),
        ("PSU", "650W 80+ Bronze", "Safe headroom now and for a future GPU", 2900),
        ("CASE", "Tecware Nexus Air M", "Mesh front for good airflow on a budget", 1200),
    ],
    "stats": [("Target", "1080p · High"), ("Est. power draw", "~350W"),
              ("PSU headroom", "~46%"), ("Budget used", "100% of ₱40K")],
    "compat": ["AM4 socket ↔ B550 chipset", "DDR4 RAM ↔ B550 board",
               "Micro-ATX board fits the case", "650W covers est. ~350W draw"],
    "upgrades": ["Add 2×8GB later for 32GB", "Drop-in AM4 CPU upgrade", "PSU has room for a bigger GPU"],
}

DECODER = {
    "CPU": ("Processor", "The “brain” of your computer. It follows instructions and runs your apps — more cores means it can juggle more tasks at once."),
    "GPU": ("Graphics card", "The artist that draws every frame you see. It matters most for games and video editing."),
    "RAM": ("Memory", "Your desk space. More RAM lets you keep more programs open without things slowing down."),
    "SSD": ("Storage", "A very fast filing cabinet. It decides how quickly the PC boots and games load."),
    "PSU": ("Power supply", "Feeds power to every part. Extra wattage “headroom” keeps it cool, quiet and upgrade-ready."),
    "MOBO": ("Motherboard", "The city streets connecting every part. It decides which CPU and RAM types fit."),
    "VRAM": ("Video memory", "The graphics card’s own workspace — like a painter’s palette. More of it holds sharper textures."),
    "TDP": ("Thermal design power", "Roughly how much heat a chip makes under load — a hint for how big a cooler and PSU you need."),
}

CATEGORIES = [("Gaming", ":material/sports_esports:"), ("Programming", ":material/code:"),
              ("Video editing", ":material/movie:"), ("Office work", ":material/work:"),
              ("Phones & tablets", ":material/smartphone:")]

CATEGORY_PROMPTS = {
    "Gaming": "I'm looking for a Gaming PC or laptop setup. What are the best sweet-spot budgets right now in the Philippines?",
    "Programming": "I need a laptop or PC for programming and schoolwork. What specs should I prioritize, and what do you recommend?",
    "Video editing": "I need a setup for video editing and creative work. What specs matter most, and what are good options by budget?",
    "Office work": "I'm looking for a reliable, affordable computer for office work and productivity. What are my best choices?",
    "Phones & tablets": "I want to buy a smartphone or tablet. What are the best value picks in the Philippines across different budgets?",
}

QUICK_STARTS = ["Gaming PC under ₱40K", "Laptop for coding", "Best GPU for my budget", "Upgrade my PC"]

_ACTIVE_KEYS: set[str] = set()


def _safe_key(key: str) -> str:
    """Guarantees Streamlit element keys are 100% unique within each render pass."""
    if key not in _ACTIVE_KEYS:
        _ACTIVE_KEYS.add(key)
        return key
    i = 2
    while f"{key}_{i}" in _ACTIVE_KEYS:
        i += 1
    unique_key = f"{key}_{i}"
    _ACTIVE_KEYS.add(unique_key)
    return unique_key

# state
ss = st.session_state
if "user_id" not in ss:
    uid = st.query_params.get("uid") or st.context.cookies.get("tw_uid")
    if not uid or not re.match(r"^[a-f0-9]{12}$", str(uid)):
        uid = uuid.uuid4().hex[:12]
    st.query_params["uid"] = uid
    ss.user_id = uid

def _oauth_enabled(provider: str) -> bool:
    try:
        return hasattr(st, "login") and "auth" in st.secrets and provider in st.secrets["auth"]
    except Exception:
        return False


def _oidc_user_id() -> str | None:
    if not (_oauth_enabled("google") or _oauth_enabled("microsoft")):
        return None
    if not getattr(st.user, "is_logged_in", False):
        return None
    iss = str(st.user.get("iss", "")).lower()
    prefix = "ms" if "microsoft" in iss else "google"
    return f"{prefix}:{st.user.get('sub') or st.user.get('email')}"


def _active_uid() -> str:
    if oidc_uid := _oidc_user_id():
        return oidc_uid
    return ss.get("auth_user_id") or ss.user_id


if _oidc_uid := _oidc_user_id():
    if ss.get("_claimed_for") != _oidc_uid:
        db.claim_guest_chats(ss.user_id, _oidc_uid)
        ss._claimed_for = _oidc_uid

if "page" not in ss:
    cid = st.query_params.get("chat")
    if cid and (saved_msgs := db.get_messages(str(cid), _active_uid())):
        ss.page = "chat"
        ss.chat_id = str(cid)
        ss.messages = saved_msgs
    else:
        st.query_params.pop("chat", None)
        ss.page = "landing"
        ss.chat_id = None
        ss.messages = []

ss.setdefault("decoder_term", "GPU")
ss.setdefault("category", None)
ss.setdefault("slot_idx", 0)

def _user_profile() -> dict:
    """Extracts logged-in user's name, email, avatar picture, and provider."""
    if _oidc_user_id():
        full_name = str(st.user.get("name") or st.user.get("email") or st.user.get("preferred_username") or "User").strip()
        first_name = str(st.user.get("given_name") or (full_name.split()[0] if full_name.split() else "User")).strip()
        email = str(st.user.get("email") or st.user.get("preferred_username") or "").strip()
        pic = str(st.user.get("picture") or "").strip()
        if not pic.startswith("https://"):
            pic = ""
        provider = "Microsoft" if "microsoft" in str(st.user.get("iss", "")).lower() else "Google"
        return {"logged_in": True, "name": full_name, "first_name": first_name, "email": email, "picture": pic, "provider": provider}

    if ss.get("auth_user_id"):
        email = str(ss.get("auth_email") or "").strip()
        handle = email.split("@")[0].replace(".", " ").replace("_", " ").strip()
        first_name = (handle.split()[0].title() if handle.split() else "User")
        return {"logged_in": True, "name": handle.title() or email, "first_name": first_name, "email": email, "picture": "", "provider": "Email"}

    return {"logged_in": False, "name": "Guest", "first_name": "", "email": "", "picture": "", "provider": "Guest"}

def _is_admin() -> bool:
    prof = _user_profile()
    if not prof["logged_in"] or not prof["email"]:
        return False
    raw = str(db._get_secret("ADMIN_EMAILS") or "")
    admins = {e.strip().lower() for e in raw.split(",") if e.strip()}
    return prof["email"].strip().lower() in admins

def _flip_slot() -> None:
    ss.slot_idx = 1 - ss.get("slot_idx", 0)

def go_chat(first_prompt: str | None = None) -> None:
    ss.page = "chat"
    if first_prompt:
        ss.chat_id = None
        ss.messages = []
        ss.category = None
        st.query_params.pop("chat", None)
        _flip_slot()
        ss.pending_prompt = first_prompt


def new_chat() -> None:
    ss.chat_id = None
    ss.messages = []
    ss.category = None
    st.query_params.pop("chat", None)
    _flip_slot()
    ss.page = "chat"
    ss.pop("_rate_limit_msg", None)


def _retry_last() -> None:
    if len(ss.messages) >= 2:
        ss.messages.pop()
        last_user = ss.messages.pop()
        if ss.chat_id:
            db.pop_last_two_messages(ss.chat_id)
        _flip_slot()
        ss.pending_prompt = last_user["content"]
        ss.retrying = True


# render: sources & build card
def render_sources(sources: list[dict]) -> None:
    if not sources:
        return
    src_rows = []
    for s in sources:
        if s.get("direct_url"):
            pills = (
                f'<a href="{s["direct_url"]}" target="_blank" rel="noopener noreferrer" '
                f'style="font-size:11px;color:#EDEDEF;text-decoration:none;background:#1E1E23;'
                f'border:1px solid rgba(255,255,255,.18);padding:3px 8px;border-radius:6px">'
                f'{html_lib.escape(s.get("direct_label", "Open source"))} ↗</a>'
            )
        else:
            stores_map = s.get("stores", {})
            store_pills = []
            for store_name, fallback_key in (("Bermor", "bermor"), ("DynaQuest", "dynaquest"), ("DataBlitz", "datablitz")):
                hit = stores_map.get(store_name)
                if hit:
                    is_best = store_name == s.get("live_store")
                    pill_style = (
                        f"font-size:11px;color:#09090B;font-weight:600;text-decoration:none;"
                        f"background:{ui.ACCENT};padding:3px 8px;border-radius:6px"
                        if is_best else
                        "font-size:11px;color:#EDEDEF;text-decoration:none;background:#1E1E23;"
                        "border:1px solid rgba(255,255,255,.18);padding:3px 8px;border-radius:6px"
                    )
                    store_pills.append(
                        f'<a href="{hit["url"]}" target="_blank" rel="noopener noreferrer" '
                        f'title="{html_lib.escape(hit.get("title", ""), quote=True)}" '
                        f'style="{pill_style}">{store_name} ₱{hit["price"]:,} ↗</a>'
                    )
                else:
                    store_pills.append(
                        f'<a href="{s[fallback_key]}" target="_blank" rel="noopener noreferrer" '
                        f'style="font-size:11px;color:#8B8B94;text-decoration:none;background:#1E1E23;'
                        f'border:1px solid rgba(255,255,255,.08);padding:3px 8px;border-radius:6px">{store_name} ↗</a>'
                    )
            pills = "".join(store_pills)

        src_rows.append(
            f'<div class="tw-row" style="justify-content:space-between;flex-wrap:wrap;gap:8px">'
            f'<div><span class="tw-k" style="margin-right:8px">{html_lib.escape(s["key"])}</span>'
            f'<span style="color:#EDEDEF">{html_lib.escape(s["name"])}</span></div>'
            f'<div style="display:flex;gap:6px;flex-wrap:wrap">{pills}</div></div>'
        )
    html(f"""
<div class="tw-surf" style="padding:16px;margin-top:12px">
<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:6px">
<b style="font-size:13px">Sources &amp; live price check</b>
<span style="font-size:11px;color:#8B8B94">Green = live in-stock PH price · direct product &amp; web links</span>
</div>{"".join(src_rows)}</div>""")

def render_laptop_cards(data: dict) -> None:
    laptops = data.get("laptops", [])
    if not laptops:
        return
    for lap in laptops:
        upgradable_badge = (
            f'<span class="tw-badge-ram">{html_lib.escape(lap["ram_upgradable"])}</span>'
            if "Upgradable" in lap["ram_upgradable"] else
            f'<span class="tw-badge-soldered">{html_lib.escape(lap["ram_upgradable"])}</span>'
        )
        srcs = lap.get("sources", {})
        stores_map = lap.get("stores", {})
        store_pills = []
        for store_name, fallback_key in (("DataBlitz", "datablitz"), ("PC Express", "pcexpress"), ("DynaQuest", "dynaquest")):
            hit = stores_map.get(store_name)
            if hit:
                is_best = store_name == lap.get("live_store")
                pill_style = (
                    f"font-size:11px;color:#09090B;font-weight:600;text-decoration:none;"
                    f"background:{ui.ACCENT};padding:4px 9px;border-radius:6px"
                    if is_best else
                    "font-size:11px;color:#EDEDEF;text-decoration:none;background:#1E1E23;"
                    "border:1px solid rgba(255,255,255,.18);padding:4px 9px;border-radius:6px"
                )
                store_pills.append(
                    f'<a href="{hit["url"]}" target="_blank" rel="noopener noreferrer" '
                    f'title="{html_lib.escape(hit.get("title", ""), quote=True)}" '
                    f'style="{pill_style}">{store_name} ₱{hit["price"]:,} ↗</a>'
                )
            else:
                store_pills.append(
                    f'<a href="{srcs.get(fallback_key, "#")}" target="_blank" rel="noopener noreferrer" '
                    f'style="font-size:11px;color:#8B8B94;text-decoration:none;background:#1E1E23;'
                    f'border:1px solid rgba(255,255,255,.08);padding:4px 9px;border-radius:6px">{store_name} ↗</a>'
                )
        pills = "".join(store_pills)
        pros = " · ".join(lap.get("pros", []))
        html(f"""
<div class="tw-lap-card">
<div class="tw-lap-head">
<div><span class="tw-mono" style="font-size:11px;color:#8B8B94">{lap["brand"]} · {lap["category"]}</span>
<div class="tw-lap-title">{html_lib.escape(lap["name"])}</div></div>
<div class="tw-lap-price">₱{lap["price_php"]:,}</div>
</div>
<div class="tw-lap-grid">
<div><b>Processor</b>{lap["cpu"]}</div>
<div><b>Graphics</b>{lap["gpu"]}</div>
<div><b>Memory</b>{lap["ram"]} {upgradable_badge}</div>
<div><b>Storage</b>{lap["storage"]}</div>
<div><b>Display</b>{lap["display"]}</div>
<div><b>Portability</b>{lap["weight_kg"]}kg · {lap["battery_hrs"]}</div>
</div>
<div style="font-size:13px;color:#A1A1AA;margin-bottom:12px">
<b style="color:#EDEDEF">Best for:</b> {html_lib.escape(lap["best_for"])}<br>
<b style="color:#EDEDEF">Highlights:</b> {html_lib.escape(pros)}
</div>
<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;padding-top:10px;border-top:1px solid rgba(255,255,255,.06)">
<span style="font-size:12px;color:#8B8B94">Check stock &amp; promos:</span>
<div style="display:flex;gap:6px">{pills}</div>
</div>
</div>""")

def render_mobile_cards(data: dict) -> None:
    devices = data.get("devices", [])
    if not devices:
        return
    for d in devices:
        srcs = d.get("sources", {})
        stores_map = d.get("stores", {})
        store_pills = []
        for store_name, fallback_key in (("DataBlitz", "datablitz"), ("Kimstore", "kimstore"), ("Digital Walker", "digitalwalker")):
            hit = stores_map.get(store_name)
            if hit:
                is_best = store_name == d.get("live_store")
                pill_style = (
                    f"font-size:11px;color:#09090B;font-weight:600;text-decoration:none;"
                    f"background:{ui.ACCENT};padding:4px 9px;border-radius:6px"
                    if is_best else
                    "font-size:11px;color:#EDEDEF;text-decoration:none;background:#1E1E23;"
                    "border:1px solid rgba(255,255,255,.18);padding:4px 9px;border-radius:6px"
                )
                store_pills.append(
                    f'<a href="{hit["url"]}" target="_blank" rel="noopener noreferrer" '
                    f'title="{html_lib.escape(hit.get("title", ""), quote=True)}" '
                    f'style="{pill_style}">{store_name} ₱{hit["price"]:,} ↗</a>'
                )
            else:
                store_pills.append(
                    f'<a href="{srcs.get(fallback_key, "#")}" target="_blank" rel="noopener noreferrer" '
                    f'style="font-size:11px;color:#8B8B94;text-decoration:none;background:#1E1E23;'
                    f'border:1px solid rgba(255,255,255,.08);padding:4px 9px;border-radius:6px">{store_name} ↗</a>'
                )
        pros = " · ".join(d.get("pros", []))
        html(f"""
<div class="tw-lap-card">
<div class="tw-lap-head">
<div><span class="tw-mono" style="font-size:11px;color:#8B8B94">{html_lib.escape(d["brand"])} · {html_lib.escape(d["category"])}</span>
<div class="tw-lap-title">{html_lib.escape(d["name"])}</div></div>
<div class="tw-lap-price">₱{d["price_php"]:,}</div>
</div>
<div class="tw-lap-grid">
<div><b>Chipset</b>{html_lib.escape(d["chipset"])}</div>
<div><b>Memory</b>{html_lib.escape(d["memory"])}</div>
<div><b>Display</b>{html_lib.escape(d["display"])}</div>
<div><b>Battery</b>{html_lib.escape(d["battery"])}</div>
<div><b>Camera</b>{html_lib.escape(d["camera"])}</div>
</div>
<div style="font-size:13px;color:#A1A1AA;margin-bottom:12px">
<b style="color:#EDEDEF">Best for:</b> {html_lib.escape(d["best_for"])}<br>
<b style="color:#EDEDEF">Highlights:</b> {html_lib.escape(pros)}
</div>
<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;padding-top:10px;border-top:1px solid rgba(255,255,255,.06)">
<span style="font-size:12px;color:#8B8B94">Check live PH stock:</span>
<div style="display:flex;gap:6px;flex-wrap:wrap">{"".join(store_pills)}</div>
</div>
</div>""")

def render_build(build: dict, key_prefix: str = "b", allow_share: bool = True) -> None:
    accent_rgb = ui.RGB
    total = sum(p[3] for p in build["parts"])

    stats = "".join(f'<div class="tw-surf tw-stat"><span>{l}</span><span>{v}</span></div>' for l, v in build["stats"])
    html(f'<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:4px 0 14px">{stats}</div>')

    rows = "".join(
        f'<tr><td><span class="tw-mono" style="font-size:11px;background:#1E1E23;border:1px solid rgba(255,255,255,.1);'
        f'padding:4px 8px;border-radius:8px">{k}</span></td><td style="color:#EDEDEF;font-weight:500">{p}</td>'
        f'<td>{w}</td><td class="tw-mono tw-num" style="text-align:right;white-space:nowrap">₱{c:,}</td></tr>'
        for k, p, w, c in build["parts"])
    html(f"""
<div class="tw-table-wrap">
<table>
<thead><tr><th>Part</th><th>Recommended</th><th>Why it’s here</th><th style="text-align:right">Est. price</th></tr></thead>
<tbody>{rows}
<tr><td colspan="3" style="color:#EDEDEF;font-weight:500">Estimated total</td>
<td class="tw-num" style="text-align:right;font-size:20px;font-weight:600;color:{ui.ACCENT}">₱{total:,}</td></tr>
</tbody></table>
</div>""")

    shares = sorted(build["parts"], key=lambda p: -p[3])
    alphas = [1, .82, .68, .55, .44, .34, .26, .19, .13]
    bar = "".join(f'<span style="width:{p[3] / total * 100:.1f}%;background:rgba({accent_rgb},{alphas[min(i, 8)]})"></span>'
                  for i, p in enumerate(shares))
    legend = "".join(f'<span><i style="background:rgba({accent_rgb},{alphas[min(i, 8)]})"></i>{p[0]} '
                     f'<b class="tw-num" style="color:#EDEDEF">{round(p[3] / total * 100)}%</b></span>'
                     for i, p in enumerate(shares))
    html(f"""
<div class="tw-surf" style="padding:16px;margin:14px 0">
<div style="display:flex;justify-content:space-between;font-size:13px;flex-wrap:wrap;gap:8px">
<b>Where your money goes</b><span style="color:#8B8B94">Cost breakdown across components</span></div>
<div class="tw-bar">{bar}</div><div class="tw-legend">{legend}</div></div>""")

    checks = "".join(f'<div class="tw-check">{ui.check_icon()}{c}</div>' for c in build["compat"])
    ups = "".join(f'<div class="tw-check"><span class="tw-mono" style="font-size:11px;color:#8B8B94">0{i + 1}</span>{u}</div>'
                  for i, u in enumerate(build["upgrades"]))
    html(f"""
<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px">
<div class="tw-surf" style="padding:16px"><b style="font-size:13px">Compatibility check</b><div style="margin-top:8px">{checks}</div></div>
<div class="tw-surf" style="padding:16px"><b style="font-size:13px">Upgrade path</b><div style="margin-top:8px">{ups}</div></div>
</div>""")

    render_sources(build.get("sources", []))

    total = sum(p[3] for p in build["parts"])
    lines = [f"TechWise Build — {build.get('title', 'Custom PC')}", "-" * 40]
    lines += [f"- {k}: {p} (~₱{c:,})" for k, p, _, c in build["parts"]]
    lines += ["-" * 40, f"Estimated Total: ₱{total:,}", "Built at https://techwise.streamlit.app"]
    shopping_txt = "\n".join(lines)

    st.write("")
    c_copy, c_share = st.columns(2)
    with c_copy, st.popover("📋 Copy shopping list", use_container_width=True):
        st.caption("Show or send this exact list to PC store staff:")
        st.code(shopping_txt, language=None)
        st.caption("Tip: Ask for official receipts & warranty, and avoid swapping the PSU for a generic unbranded one.")

    if allow_share:
        share_btn_key = _safe_key(f"share_{key_prefix}")
        if c_share.button("🔗 Share this build", use_container_width=True, key=share_btn_key):
            bid = db.save_shared_build(build)
            base_url = "https://techwise.streamlit.app"
            if "localhost" in st.context.headers.get("Host", ""):
                base_url = f"http://{st.context.headers.get('Host')}"
            ss[f"share_url_{key_prefix}"] = f"{base_url}/?build={bid}"

    if share_url := ss.get(f"share_url_{key_prefix}"):
        st.caption("Shareable link (copy & send to friends):")
        st.code(share_url, language=None)

    has_periph = any(p[0] in ("MON", "GEAR") for p in build["parts"])
    if allow_share:
        st.write("Want me to adjust any component or tweak the budget?" if has_periph
                 else "Want me to add a monitor and peripherals, or tweak the budget?")

@st.dialog(" ", width="small")
def auth_dialog(default_mode: str = "login") -> None:
    is_signup = default_mode == "signup"
    title = "Create your account" if is_signup else "Log in or sign up"
    html(f"""
<div style="text-align:center;margin-bottom:14px">
<h2 style="font-size:26px;font-weight:600;margin:0 0 6px">{title}</h2>
<p style="font-size:13px;color:#A1A1AA;margin:0">Save your PC builds, chat history, and get tailored recommendations.</p>
</div>""")

    has_google = _oauth_enabled("google")
    has_ms = _oauth_enabled("microsoft")
    if has_google:
        if st.button("Continue with Google", use_container_width=True, key="dlg_google"):
            st.login("google")
    if has_ms:
        if st.button("Continue with Microsoft", use_container_width=True, key="dlg_ms"):
            st.login("microsoft")

    if (has_google or has_ms) and db.auth_enabled():
        html('<div style="display:flex;align-items:center;gap:12px;color:#8B8B94;font-size:11px;margin:10px 0">'
             '<span style="flex:1;height:1px;background:rgba(255,255,255,.1)"></span>OR'
             '<span style="flex:1;height:1px;background:rgba(255,255,255,.1)"></span></div>')

    if db.auth_enabled():
        tab_in, tab_up = st.tabs(["Log in", "Sign up"]) if not is_signup else st.tabs(["Sign up", "Log in"])
        login_tab = tab_in if not is_signup else tab_up
        signup_tab = tab_up if not is_signup else tab_in

        with login_tab, st.form("dlg_login_form", border=False):
            em = st.text_input("Email address", placeholder="Email address", label_visibility="collapsed", key="dlg_li_em")
            pw = st.text_input("Password", type="password", placeholder="Password", label_visibility="collapsed", key="dlg_li_pw")
            if st.form_submit_button("Continue", type="primary", use_container_width=True):
                ok, res = db.sign_in(em, pw)
                if ok:
                    db.claim_guest_chats(ss.user_id, res["id"])
                    ss.auth_user_id = res["id"]
                    ss.auth_email = res["email"]
                    _flip_slot()
                    st.rerun()
                else:
                    st.error(res)

        with signup_tab, st.form("dlg_signup_form", border=False):
            em = st.text_input("Email address", placeholder="Email address", label_visibility="collapsed", key="dlg_su_em")
            pw = st.text_input("Password", type="password", placeholder="Create password (min 6 chars)", label_visibility="collapsed", key="dlg_su_pw")
            if st.form_submit_button("Continue", type="primary", use_container_width=True):
                ok, res = db.sign_up(em, pw)
                if ok:
                    db.claim_guest_chats(ss.user_id, res["id"])
                    ss.auth_user_id = res["id"]
                    ss.auth_email = res["email"]
                    _flip_slot()
                    st.rerun()
                else:
                    st.info(res)


def render_auth_controls(prefix: str = "chat") -> None:
    if not db.auth_enabled() and not _oauth_enabled("google") and not _oauth_enabled("microsoft"):
        return

    prof = _user_profile()
    if prof["logged_in"]:
        initials = "".join(w[0].upper() for w in prof["name"].split()[:2]) or "U"
        av_html = (
            f'<img class="tw-prof-av" src="{html_lib.escape(prof["picture"], quote=True)}" alt="avatar">'
            if prof["picture"] else
            f'<div class="tw-prof-init">{html_lib.escape(initials)}</div>'
        )
        saved_count = len(db.list_conversations(_active_uid(), limit=10))

        with st.container(key=f"{prefix}_acct"):
            if prof["picture"]:
                pic_esc = html_lib.escape(prof["picture"], quote=True)
                st.markdown(
                    f'<style>.st-key-{prefix}_acct button::before{{content:"";display:inline-block;'
                    f'width:20px;height:20px;border-radius:50%;background:url("{pic_esc}") center/cover;'
                    f'margin-right:6px;flex-shrink:0;}}</style>',
                    unsafe_allow_html=True,
                )
            btn_icon = None if prof["picture"] else ":material/account_circle:"
            with st.popover(prof["first_name"], icon=btn_icon, use_container_width=True):
                html(f"""
<div class="tw-prof-card">
{av_html}
<div style="min-width:0">
<div style="font-size:14px;font-weight:600;color:#EDEDEF;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{html_lib.escape(prof["name"])}</div>
<div style="font-size:12px;color:#8B8B94;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{html_lib.escape(prof["email"])}</div>
<div style="font-size:11px;color:{ui.ACCENT};margin-top:2px">{prof["provider"]} · {saved_count} saved chats</div>
</div></div>""")
                if _is_admin():
                    if st.button("Admin Dashboard", icon=":material/analytics:", use_container_width=True, key=f"{prefix}_admin"):
                        ss.page = "admin"
                        st.rerun()
                if st.button("Sign out", icon=":material/logout:", use_container_width=True, key=f"{prefix}_logout"):
                    ss.pop("_claimed_for", None)
                    ss.pop("auth_user_id", None)
                    ss.pop("auth_email", None)
                    new_chat()
                    if _oidc_user_id():
                        st.logout()
                    else:
                        st.rerun()
        return

    b1, b2 = st.columns(2)
    if b1.button("Log in", type="primary", use_container_width=True, key=f"{prefix}_open_li"):
        auth_dialog("login")
    if b2.button("Sign up", use_container_width=True, key=f"{prefix}_open_su"):
        auth_dialog("signup")

# page: landing
def landing() -> None:
    nav_l, nav_auth, nav_r = st.columns([3.5, 1.5, 1], vertical_alignment="center")
    with nav_l:
        html(ui.logo())
    with nav_auth:
        render_auth_controls("home")
    with nav_r:
        st.button("Open app →", type="primary", use_container_width=True, on_click=go_chat)

    html("""
<div class="tw-hero">
<span class="tw-pill"><b>NEW</b>Budget builds in Philippine pesos</span>
<h1>Smarter tech choices.<br><span class="tw-dots">Built around you.</span></h1>
<p class="tw-sub">Cut through the specs and endless reviews. Tell TechWise your needs and budget — get a clear, compatible recommendation in seconds.</p>
</div>""")

    _, mid, _ = st.columns([1, 3, 1])
    with mid:
        with st.form("hero_ask", border=False):
            c1, c2 = st.columns([6, 1])
            q = c1.text_input("Ask", placeholder="What technology are you looking for today?", label_visibility="collapsed")
            if c2.form_submit_button("Ask →", type="primary", use_container_width=True) and q.strip():
                go_chat(q.strip())
                st.rerun()
        cols = st.columns(len(QUICK_STARTS))
        for col, label in zip(cols, QUICK_STARTS):
            col.button(label, use_container_width=True, on_click=go_chat, args=(label,), key=f"qs_{label}")

    # product preview
    parts = "".join(f'<div class="tw-row"><span class="tw-k">{k}</span><span style="flex:1">{p}</span>'
                    f'<span class="tw-mono tw-num" style="color:#C9C9CF">₱{c:,}</span></div>'
                    for k, p, _, c in SAMPLE_BUILD["parts"])
    dots = "".join(f'<span style="aspect-ratio:1;border-radius:2px;background:{ui.ACCENT};opacity:{0.3 + i / 13 * 0.7:.2f}"></span>'
                   for i in range(14))
    html(f"""
<div style="position:relative;margin-top:36px">
<div style="position:absolute;left:10%;right:10%;top:40px;height:280px;background:{ui.ACCENT};opacity:.12;filter:blur(90px)"></div>
<div style="position:relative;background:#0F0F12;border:1px solid rgba(255,255,255,.1);border-radius:22px;box-shadow:0 40px 120px rgba(0,0,0,.8);overflow:hidden">
<div style="display:flex;align-items:center;gap:8px;padding:12px 16px;border-bottom:1px solid rgba(255,255,255,.06)">
<span style="width:10px;height:10px;border-radius:50%;background:#2A2A30"></span><span style="width:10px;height:10px;border-radius:50%;background:#2A2A30"></span><span style="width:10px;height:10px;border-radius:50%;background:#2A2A30"></span>
<span style="margin:0 auto;font-size:12px;color:#8B8B94;background:#18181C;padding:4px 40px;border-radius:8px">techwise.ai</span></div>
<div style="padding:24px 28px;display:flex;flex-direction:column;gap:16px">
<div style="align-self:flex-end;background:#1E1E23;padding:10px 14px;border-radius:16px 16px 4px 16px;font-size:14px">Gaming PC for school, ₱40K</div>
<div style="display:flex;flex-wrap:wrap;gap:16px">
<div class="tw-surf" style="flex:1 1 360px;padding:6px 16px">{parts}</div>
<div style="flex:1 1 220px;display:flex;flex-direction:column;gap:12px">
<div class="tw-surf" style="padding:16px"><div style="font-size:12px;color:#8B8B94">Estimated total</div>
<div class="tw-num" style="font-size:36px;font-weight:600;letter-spacing:-0.03em;color:{ui.ACCENT}">₱40,000</div></div>
<div class="tw-surf" style="padding:16px;display:flex;flex-direction:column;gap:10px">
<div style="display:flex;justify-content:space-between;font-size:12px"><span style="color:#8B8B94">Compatibility</span><span style="color:{ui.ACCENT}">7/7</span></div>
<div style="display:grid;grid-template-columns:repeat(14,1fr);gap:3px">{dots}</div>
<div style="display:flex;justify-content:space-between;font-size:12px"><span style="color:#8B8B94">PSU headroom</span><span>~46%</span></div>
</div></div></div></div></div></div>""")

    # how it works
    html('<div style="height:56px"></div><div class="tw-eyebrow">HOW IT WORKS</div><h2 style="font-size:40px;margin:6px 0 18px">From budget to build in three steps</h2>')
    steps = [("01", "Tell us your budget & needs", "Gaming, coding, editing or school — plus how much you want to spend. Plain words are fine."),
             ("02", "Get a build that fits", "A complete, compatible list with estimated prices, power headroom and a future upgrade path."),
             ("03", "Understand every part", "Tap any term and the Tech Decoder explains it simply — so you buy with confidence.")]
    for col, (n, t, d) in zip(st.columns(3), steps):
        with col:
            html(f'<div class="tw-surf tw-card"><span class="tw-mono" style="align-self:flex-start;font-size:13px;color:{ui.ACCENT};'
                 f'background:#1E1E23;padding:6px 10px;border-radius:8px">{n}</span><h3>{t}</h3><p>{d}</p></div>')

    # features
    html('<div style="height:56px"></div><div class="tw-eyebrow">FEATURES</div><h2 style="font-size:40px;margin:6px 0 18px">Six tools. One honest advisor.</h2>')
    feats = [("01 · CONFIGURATOR", "Complete builds for any budget", "Balanced part lists — CPU to case — tuned to your budget and target resolution (1080p, 1440p or 4K)."),
             ("02 · COMPATIBILITY", "Nothing that won’t fit", "Checks sockets, chipsets, DDR4 vs DDR5, form factors and PSU wattage before you buy."),
             ("03 · TECH DECODER", "Jargon, translated", "TDP, VRAM, PCIe Gen 4, IPS vs OLED — explained with plain, everyday analogies."),
             ("04 · COMPARE", "Head-to-head, side by side", "Specs, pros, cons and performance per peso for two or more products."),
             ("05 · BOTTLENECK", "Find what holds you back", "Spots what limits your setup and plans the most cost-effective upgrade order."),
             ("06 · ALTERNATIVES", "Over budget? Keep the performance.", "High-value and previous-gen picks whenever a part blows past your ceiling.")]
    for row in (feats[:3], feats[3:]):
        for col, (tag, t, d) in zip(st.columns(3), row):
            with col:
                html(f'<div class="tw-surf tw-card" style="margin-bottom:16px"><span class="tw-tag">{tag}</span><h3>{t}</h3><p>{d}</p></div>')

    with st.container(key="tw_cta"):
        html("""
<div style="text-align:center">
<h2 style="font-size:48px;line-height:1.05;margin:0;padding:0">Stop guessing.<br><span class="tw-dots">Start building.</span></h2>
<p style="color:#A1A1AA;margin:14px 0 8px">Free to use. No sign-up needed to ask your first question.</p></div>""")
        _, c, _ = st.columns([2, 1, 2])
        c.button("Ask TechWise →", type="primary", use_container_width=True, on_click=go_chat, key="cta")
    html('<p class="tw-fine" style="margin-top:32px">TechWise — a CS365 project by Group Veveco · Estimates only. Verify prices &amp; availability with official sources.</p>')


# page: chat
def sidebar() -> None:
    with st.sidebar:
        html(ui.logo())
        st.write("")
        st.button("New chat", icon=":material/add:", type="primary", use_container_width=True, on_click=new_chat)
        html('<div class="tw-side-label">Categories</div>')
        for name, icon in CATEGORIES:
            is_active = ss.category == name
            if st.button(name, icon=icon, type="primary" if is_active else "secondary",
                         use_container_width=True, key=f"cat_{name}"):
                ss.category = name
                ss.chat_id = None
                ss.messages = []
                st.query_params.pop("chat", None)
                _flip_slot()
                ss.pending_prompt = CATEGORY_PROMPTS[name]
                st.rerun()

        history = db.list_conversations(_active_uid(), limit=10)
        if db_err := ss.get("_db_err"):
            st.caption(f"⚠️ {db_err}")
        if history:
            html('<div class="tw-side-label">Recent chats</div>')
            for conv in history:
                label = conv["title"] if len(conv["title"]) <= 22 else conv["title"][:21] + "…"
                is_current = ss.chat_id == conv["id"]
                c_btn, c_del = st.columns([5, 1], vertical_alignment="center")
                if c_btn.button(label, icon=":material/chat_bubble_outline:",
                                type="primary" if is_current else "secondary",
                                use_container_width=True, key=f"hist_{conv['id']}"):
                    ss.chat_id = conv["id"]
                    ss.messages = db.get_messages(conv["id"], _active_uid())
                    ss.category = conv["category"]
                    ss.page = "chat"
                    st.query_params["chat"] = conv["id"]
                    _flip_slot()
                    st.rerun()
                if c_del.button("", icon=":material/delete:", help="Delete chat",
                                use_container_width=True, key=f"del_{conv['id']}"):
                    db.delete_conversation(conv["id"], _active_uid())
                    if is_current:
                        new_chat()
                    st.rerun()

        html('<div class="tw-side-label">Navigate</div>')
        st.button("Home", icon=":material/home:", use_container_width=True,
                  on_click=lambda: (ss.update(page="landing"), st.query_params.pop("chat", None)))
        st.write("")
        html("""<div class="tw-surf tw-note"><b>ⓘ Good to know</b><br>
Prices are estimates, not guaranteed<br>No purchases are made in chat<br>Recommendations are unsponsored</div>""")

@st.fragment
def empty_state() -> None:
    prof = _user_profile()
    greeting = f"Hi, {html_lib.escape(prof['first_name'])}." if prof["logged_in"] else "Hi, I’m TechWise."
    html(f"""<div class="tw-empty"><span class="tw-logo-mark">{ui.LOGO_SVG.replace('width="16" height="16"', 'width="28" height="28"')}</span>
<h2>{greeting}<br><span style="color:#A1A1AA">Let’s find tech that fits your budget.</span></h2></div>""")
    _, mid, _ = st.columns([1, 4, 1])
    with mid, st.container(border=True):
        top_l, top_r = st.columns([1, 1])
        top_l.markdown("**Quick setup**")
        top_r.markdown('<div style="text-align:right;font-size:12px;color:#8B8B94">₱20K – ₱150K</div>', unsafe_allow_html=True)
        st.slider("Budget", 20000, 150000, 40000, 5000, key="qs_budget", format="₱%d")
        use = st.pills(
            "Mostly for (pick one or more)",
            ["Gaming", "Programming", "Video editing", "School & office"],
            default=["Gaming"],
            selection_mode="multi",
            key="qs_uses",
        )
        res = st.segmented_control("Target resolution", ["1080p", "1440p", "4K"], default="1080p", key="qs_res")
        inc_periph = st.toggle("Include monitor & peripherals in budget", value=False, key="qs_periph")
        if st.button("Generate my build →", type="primary", use_container_width=True):
            ss.chat_id = None
            ss.messages = []
            st.query_params.pop("chat", None)
            _flip_slot()
            use_txt = " & ".join(use) if use else "general use"
            periph_txt = " including a monitor and peripherals" if inc_periph else ""
            ss.pending_prompt = (f"Build me a PC for {use_txt} at {res or '1080p'} "
                                 f"with a budget of ₱{ss.qs_budget:,}{periph_txt}.")
            st.rerun(scope="app")           

@st.fragment
def decoder_panel() -> None:
    html('<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">'
         f'<b style="font-size:14px">Tech Decoder</b><span style="font-size:12px;color:#8B8B94">{len(DECODER)} terms</span></div>')
    term = st.pills("Term", list(DECODER), key="decoder_term", label_visibility="collapsed")
    if term:
        full, desc = DECODER[term]
        html(f'<div class="tw-surf tw-decoder"><div class="head"><b>{term}</b><span style="color:#8B8B94">{full}</span></div><p>{desc}</p></div>')
    else:
        html('<div class="tw-surf tw-note" style="border-style:dashed;text-align:center">Pick a term to see it explained in plain language.</div>')

_ACTIVE_KEYS.clear()

def _initial_thinking_label(prompt: str, is_retry: bool) -> str:
    if is_retry:
        return "Retrying your request…"
    low = prompt.lower()
    if any(k in low for k in ("laptop", "notebook", "macbook")):
        return "Analyzing your laptop needs & budget…"
    if any(k in low for k in ("pc", "build", "desktop", "rig", "₱", "budget")):
        return "Analyzing your budget & hardware requirements…"
    if any(k in low for k in ("phone", "smartphone", "tablet", "ipad")):
        return "Finding top mobile & tablet picks…"
    if any(k in low for k in ("compare", " vs ", "better")):
        return "Comparing specs & value side-by-side…"
    if any(k in low for k in ("bottleneck", "upgrade", "compatib", "psu")):
        return "Evaluating your current hardware setup…"
    return "Thinking through your question…"


def _set_thinking(slot, text: str) -> None:
    safe = html_lib.escape(text)
    slot.markdown(
        f'<div class="tw-thinking-card">'
        f'<div class="tw-thinking-title">'
        f'<svg class="tw-thinking-spark" width="16" height="16" viewBox="0 0 24 24" style="width:16px;height:16px;min-width:16px;"><path d="M12 0L14.59 9.41L24 12L14.59 14.59L12 24L9.41 14.59L0 12L9.41 9.41L12 0Z"/></svg>'
        f'<span class="tw-thinking-text">{safe}</span>'
        f'</div>'
        f'<span class="tw-thinking-dots"><span></span><span></span><span></span></span>'
        f'</div>',
        unsafe_allow_html=True,
    )

def chat() -> None:
    sidebar()
    title = next((m["build"]["title"] for m in ss.messages if m.get("build") and "title" in m["build"]), ss.category or "New chat")
    h_l, h_tog, h_auth = st.columns([3.5, 1.3, 1.6], vertical_alignment="center")
    h_l.markdown(f'<div style="font-size:15px;color:#C9C9CF;font-weight:500">{title}</div>', unsafe_allow_html=True)
    h_tog.toggle("Beginner mode", value=True, key="beginner")
    with h_auth:
        render_auth_controls("chat")
    st.divider()

    main, side = st.columns([3, 1], gap="large")
    with side:
        decoder_panel()
    with main:
        slots = (st.empty(), st.empty())
        active_slot = slots[ss.slot_idx]
        other_slot = slots[1 - ss.slot_idx]
        other_slot.empty()

        with active_slot.container():
            if not ss.messages and "pending_prompt" not in ss:
                empty_state()
            for idx, m in enumerate(ss.messages):
                with st.chat_message(m["role"], avatar=None):
                    st.markdown(m["content"])
                    if b := m.get("build"):
                        if "laptops" in b:
                            render_laptop_cards(b)
                        elif "devices" in b:
                            render_mobile_cards(b)
                        elif "_sources_only" in b:
                            render_sources(b["_sources_only"])
                        else:
                            render_build(b, key_prefix=f"m_{idx}")
                    is_retryable = (
                        m.get("error")
                        or m.get("can_retry")
                        or "Cloud AI busy" in m.get("content", "")
                        or "Local fallback active" in m.get("content", "")
                    )
                    if is_retryable and idx == len(ss.messages) - 1 and len(ss.messages) >= 2:
                        st.button("↻ Retry", help="Re-run this prompt with Cloud AI", key=f"retry_{idx}", on_click=_retry_last)
                    elif m["role"] == "assistant" and not is_retryable and hasattr(st, "feedback"):
                        fb_key = f"fb_{ss.chat_id}_{idx}"
                        fb = st.feedback("thumbs", key=fb_key)
                        if fb is not None and ss.get(f"_saved_{fb_key}") != fb:
                            prev_q = ss.messages[idx - 1]["content"] if idx > 0 else ""
                            db.save_feedback(_active_uid(), ss.chat_id, idx, int(fb), prev_q)
                            ss[f"_saved_{fb_key}"] = fb
                            st.toast("Thanks for your feedback!", icon="✅")

            prompt = ss.pop("pending_prompt", None)
            if prompt:
                is_retry = ss.pop("retrying", False)
                prof = _user_profile()
                if not is_retry:
                    allowed, limit_msg, remaining = rl.check_and_consume(_active_uid(), prof["logged_in"])
                    if not allowed:
                        ss["_rate_limit_msg"] = limit_msg
                        st.rerun()
                    ss.pop("_rate_limit_msg", None)
                    if 0 < remaining <= 3:
                        st.toast(f"{remaining} prompt{'s' if remaining != 1 else ''} left this hour.", icon="⏳")

                ss.messages.append({"role": "user", "content": prompt})
                with st.chat_message("user", avatar=None):
                    st.markdown(prompt)

                with st.chat_message("assistant", avatar=None):
                    slot = st.empty()
                    _set_thinking(slot, _initial_thinking_label(prompt, is_retry))

                    if not ss.chat_id:
                        initial_title = ss.category or (prompt[:36] + ("…" if len(prompt) > 36 else ""))
                        ss.chat_id = db.create_conversation(initial_title, ss.category, user_id=_active_uid())
                        st.query_params["chat"] = ss.chat_id
                    db.add_message(ss.chat_id, "user", prompt)

                    history = []
                    for m in ss.messages:
                        if m.get("error") and not m.get("build"):
                            continue
                        txt = m["content"]
                        if b := m.get("build"):
                            if "parts" in b:
                                parts_str = ", ".join(f"{k}: {p}" for k, p, _, _ in b["parts"])
                                txt += f"\n[Recommended PC parts: {parts_str}]"
                            elif "laptops" in b:
                                items_str = ", ".join(f"{l['name']} (₱{l['price_php']:,})" for l in b["laptops"])
                                txt += f"\n[Recommended laptops: {items_str}]"
                            elif "devices" in b:
                                items_str = ", ".join(f"{d['name']} (₱{d['price_php']:,})" for d in b["devices"])
                                txt += f"\n[Recommended phones/tablets: {items_str}]"
                            elif "_sources_only" in b:
                                items_str = ", ".join(s["name"] for s in b["_sources_only"][:5])
                                txt += f"\n[Shown product sources: {items_str}]"
                        history.append({"role": m["role"], "content": txt})

                    prof = _user_profile()
                    user_ctx = db.get_user_context_summary(_active_uid(), exclude_conv_id=ss.chat_id)
                    if prof["logged_in"]:
                        user_ctx = f"Signed-in user: {prof['first_name']} ({prof['name']})\n{user_ctx}".strip()

                    reply = get_techwise_reply(
                        history,
                        beginner_mode=ss.get("beginner", True),
                        category=ss.get("category"),
                        user_context=user_ctx,
                        on_status=lambda msg: _set_thinking(slot, msg),
                    )
                    slot.empty()

                build_payload = reply.get("build") or ({"_sources_only": reply["sources"]} if reply.get("sources") else None)
                db.add_message(
                    ss.chat_id,
                    "assistant",
                    reply["content"],
                    build=build_payload,
                    is_error=reply.get("error", False) or reply.get("can_retry", False),
                )
                if build_payload and build_payload.get("title"):
                    db.update_conversation_title(ss.chat_id, build_payload["title"])

                ss.messages.append({
                    "role": "assistant",
                    "content": reply["content"],
                    "build": build_payload,
                    "error": reply.get("error", False),
                    "can_retry": reply.get("can_retry", False),
                })
                st.rerun()

    if lim_msg := ss.get("_rate_limit_msg"):
        st.warning(f"⏳ {lim_msg}")
        if not _user_profile()["logged_in"] and (db.auth_enabled() or _oauth_enabled("google") or _oauth_enabled("microsoft")):
            if st.button("Sign in for free (40 prompts/hr) →", type="primary", key="rl_signin"):
                ss.pop("_rate_limit_msg", None)
                auth_dialog("login")

_ACTIVE_KEYS.clear()

def shared_build_view(build: dict) -> None:
    nav_l, nav_r = st.columns([4, 1.4], vertical_alignment="center")
    with nav_l:
        html(ui.logo())
    with nav_r:
        if st.button("Build my own →", type="primary", use_container_width=True):
            st.query_params.pop("build", None)
            go_chat()
            st.rerun()
    st.divider()
    st.markdown(f"### {html_lib.escape(build.get('title', 'Shared PC Build'))}")
    st.markdown(build.get("intro", ""))
    render_build(build, key_prefix="shared", allow_share=False)

def admin_dashboard_view() -> None:
    top_l, top_r1, top_r2 = st.columns([4, 1, 1.2], vertical_alignment="center")
    with top_l:
        html(ui.logo())
    with top_r1:
        if st.button("↻ Refresh", use_container_width=True):
            db.get_admin_stats.clear()
            st.rerun()
    with top_r2:
        if st.button("← Back to app", type="primary", use_container_width=True):
            st.query_params.pop("admin", None)
            ss.page = "chat"
            st.rerun()

    st.markdown("### Admin Analytics & Feedback")
    st.divider()

    stats = db.get_admin_stats()
    if err := stats.get("error"):
        st.error(f"Could not load stats: {err}")

    fb = stats["feedback"]
    up = sum(1 for f in fb if f.get("rating") == 1)
    down = sum(1 for f in fb if f.get("rating") == 0)
    sat = f"{round(up / (up + down) * 100)}%" if (up + down) else "—"

    kpis = [
        ("Total Chats", f"{stats['total_chats']:,}"),
        ("Unique Users", f"{stats['unique_users']:,}"),
        ("Shared Builds", f"{stats['shared_builds']:,}"),
        ("Satisfaction", f"{sat} ({up}👍 / {down}👎)"),
    ]
    kpi_html = "".join(f'<div class="tw-surf tw-stat"><span>{l}</span><span>{v}</span></div>' for l, v in kpis)
    html(f'<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin-bottom:18px">{kpi_html}</div>')

    t_fb, t_prices, t_chats = st.tabs([
        f"Feedback ({len(fb)})",
        f"Live Prices ({len(stats['live_prices'])})",
        f"Recent Chats ({len(stats['recent_chats'])})",
    ])

    with t_fb:
        only_down = st.toggle("Show 👎 negative feedback only", value=False)
        rows = [
            {
                "Rating": "👍 Good" if f.get("rating") == 1 else "👎 Needs work",
                "User Prompt": f.get("prompt_preview") or "(no preview)",
                "Date": _to_pht(f.get("created_at", "")),
            }
            for f in fb
            if not only_down or f.get("rating") == 0
        ]
        if rows:
            st.dataframe(rows, use_container_width=True, hide_index=True)
        else:
            st.info("No matching feedback entries yet.")

    with t_prices:
        prices = stats["live_prices"]
        if prices:
            last_sync = _to_pht(prices[0].get("updated_at", ""))
            st.caption(f"Last nightly sync: **{last_sync}** · **{len(prices)}** items cached")
            st.dataframe(
                [
                    {"Item": p["cache_key"], "Store": p["store"], "Price (₱)": f"₱{p['price']:,}",
                     "Synced": _to_pht(p.get("updated_at", ""))}
                    for p in prices
                ],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No synced live prices found in Supabase yet.")

    with t_chats:
        if stats["recent_chats"]:
            st.dataframe(
                [
                    {"Title": c.get("title"), "Category": c.get("category") or "General",
                     "Updated": _to_pht(c.get("updated_at", ""))}
                    for c in stats["recent_chats"]
                ],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No conversations recorded yet.")

# router
page_slot = st.empty()
chat_slot = st.empty()
shared_bid = st.query_params.get("build")

if shared_bid and re.match(r"^[a-f0-9]{8}$", str(shared_bid)):
    chat_slot.empty()
    shared_b = db.get_shared_build(str(shared_bid))
    if shared_b:
        with page_slot.container():
            shared_build_view(shared_b)
    else:
        with page_slot.container():
            nav_l, nav_r = st.columns([4, 1.4], vertical_alignment="center")
            with nav_l:
                html(ui.logo())
            st.divider()
            st.warning("⚠️ Shared build not found or expired. Make sure your database is connected.")
            if st.button("Go to TechWise Home →", type="primary"):
                st.query_params.pop("build", None)
                st.rerun()
elif (ss.page == "admin" or st.query_params.get("admin") == "1") and _is_admin():
    chat_slot.empty()
    with page_slot.container():
        admin_dashboard_view()
elif ss.page == "landing":
    chat_slot.empty()
    with page_slot.container():
        landing()
else:
    page_slot.empty()
    with chat_slot.container():
        chat()
    if q := st.chat_input("Ask about budget, specs, or compare products…"):
        if q.strip():
            ss.pending_prompt = q.strip()
            st.rerun()
    st.caption("TechWise can make mistakes. Verify prices, availability and specs with official sources.")