"""Thread-safe in-memory per-user rate limiter to protect free LLM/search API quotas."""

import threading
import time
import streamlit as st

GUEST_HOURLY_LIMIT = 15
USER_HOURLY_LIMIT = 40
WINDOW_SECONDS = 3600
COOLDOWN_SECONDS = 3.0


@st.cache_resource
def _store() -> tuple[dict[str, list[float]], threading.Lock]:
    return {}, threading.Lock()


def check_and_consume(user_id: str, is_logged_in: bool) -> tuple[bool, str, int]:
    """Checks hourly quota and short cooldown. Returns (allowed, error_message, remaining)."""
    buckets, lock = _store()
    now = time.time()
    limit = USER_HOURLY_LIMIT if is_logged_in else GUEST_HOURLY_LIMIT

    with lock:
        # Periodic cleanup so memory stays tiny with many visitors
        if len(buckets) > 2000:
            stale = [uid for uid, ts in buckets.items() if not ts or (now - ts[-1]) > WINDOW_SECONDS]
            for uid in stale:
                buckets.pop(uid, None)

        stamps = [t for t in buckets.get(user_id, []) if (now - t) < WINDOW_SECONDS]

        if stamps and (now - stamps[-1]) < COOLDOWN_SECONDS:
            buckets[user_id] = stamps
            return False, "Slow down a bit—please wait a couple seconds before sending another message.", max(0, limit - len(stamps))

        if len(stamps) >= limit:
            buckets[user_id] = stamps
            wait_min = max(1, int((WINDOW_SECONDS - (now - stamps[0])) // 60) + 1)
            if not is_logged_in:
                return (
                    False,
                    f"You've used all {GUEST_HOURLY_LIMIT} free guest prompts this hour. "
                    f"Sign in for free to unlock {USER_HOURLY_LIMIT}/hour, or try again in ~{wait_min} min.",
                    0,
                )
            return False, f"You've reached the hourly limit ({USER_HOURLY_LIMIT} prompts/hr). Try again in ~{wait_min} min.", 0

        stamps.append(now)
        buckets[user_id] = stamps
        return True, "", limit - len(stamps)