# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
Gemini API key fallback: if the primary key's quota is exhausted
(RESOURCE_EXHAUSTED / 429), automatically switch to a secondary key for all
subsequent calls, retrying the call that just failed once with the new key.

GOOGLE_API_KEY is the primary key; GOOGLE_API_KEY_FALLBACK is the secondary.
"""

import os

from dotenv import load_dotenv

load_dotenv()

_PRIMARY = os.environ.get("GOOGLE_API_KEY")
_FALLBACK = os.environ.get("GOOGLE_API_KEY_FALLBACK")
_active_key = _PRIMARY


def active_api_key() -> str | None:
    return _active_key


def has_fallback() -> bool:
    return bool(_FALLBACK) and _FALLBACK != _PRIMARY


def is_quota_exhausted(exc: Exception) -> bool:
    msg = str(exc)
    return "RESOURCE_EXHAUSTED" in msg or "429" in msg


def switch_to_fallback() -> bool:
    """Switch the active key to the fallback. Returns True if a switch
    happened (a fallback exists and we weren't already on it)."""
    global _active_key
    if _FALLBACK and _active_key != _FALLBACK:
        _active_key = _FALLBACK
        print("[gemini_keys] Primary Gemini API key quota exhausted — switching to fallback key.")
        return True
    return False


def call_with_fallback(fn):
    """fn: zero-arg callable that performs a Gemini call, reading
    active_api_key() itself (e.g. by building the model fresh inside fn).
    Retries once with the fallback key if the active key's quota is
    exhausted; re-raises otherwise (or if there's no fallback left)."""
    try:
        return fn()
    except Exception as e:
        if is_quota_exhausted(e) and switch_to_fallback():
            return fn()
        raise
