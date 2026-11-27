"""Cookie-based session persistence without login.

Uses Streamlit's synchronous `st.context.cookies` for instant zero-flash reads on
page reload, paired with `extra_streamlit_components.CookieManager` for browser
cookie writes/deletes. No server-side user accounts or login are required.
"""

from __future__ import annotations

from datetime import datetime, timedelta
import json
from typing import Any
from urllib.parse import unquote

import extra_streamlit_components as stx
import streamlit as st

COOKIE_KEY = "animashelf_profile"
COOKIE_EXPIRY_DAYS = 180
PREF_KEYS = ("sfw_only", "exclude_franchise", "allow_external_covers", "top_k")


def get_cookie_manager() -> stx.CookieManager:
    return stx.CookieManager(key="animashelf_cookies")


def parse_profile_payload(raw: Any) -> dict[str, Any] | None:
    """Parse raw cookie value (plain JSON, URL-encoded JSON, or dict) into a profile dict."""
    if not raw:
        return None
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        for candidate in (raw, unquote(raw)):
            try:
                parsed = json.loads(candidate)
                if isinstance(parsed, dict):
                    return parsed
            except (json.JSONDecodeError, TypeError):
                continue
    return None


def _sanitize_seeds(raw_seeds: Any) -> dict[str, float]:
    if not isinstance(raw_seeds, dict):
        return {}
    clean: dict[str, float] = {}
    for k, v in raw_seeds.items():
        if isinstance(k, str) and ":" in k:
            try:
                num = float(v)
            except (TypeError, ValueError):
                num = 1.0
            clean[k] = -1.0 if num < 0 else 1.0
    return clean


def save_profile(
    cookie_manager: stx.CookieManager,
    seeds: dict[str, float],
    prefs: dict[str, Any] | None = None,
) -> None:
    """Persist the current taste profile and display preferences into a browser cookie."""
    payload: dict[str, Any] = {"seeds": seeds}
    if prefs:
        payload["prefs"] = prefs
    serialized = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    try:
        cookie_manager.set(
            COOKIE_KEY,
            serialized,
            expires_at=datetime.now() + timedelta(days=COOKIE_EXPIRY_DAYS),
            same_site="lax",
            key="save_profile_cookie",
        )
    except Exception:
        pass


def load_profile(cookie_manager: stx.CookieManager | None = None) -> dict[str, Any] | None:
    """Read previously saved taste profile from st.context.cookies first, then CookieManager."""
    try:
        ctx_cookies = getattr(st, "context", None)
        if ctx_cookies is not None and hasattr(ctx_cookies, "cookies"):
            parsed = parse_profile_payload(ctx_cookies.cookies.get(COOKIE_KEY))
            if parsed is not None:
                return parsed
    except Exception:
        pass

    if cookie_manager is not None:
        try:
            return parse_profile_payload(cookie_manager.get(COOKIE_KEY))
        except Exception:
            return None
    return None


def clear_profile(cookie_manager: stx.CookieManager) -> None:
    """Remove the saved profile cookie safely (must run on a non-aborted render pass)."""
    try:
        # Expire the cookie using the exact same attributes (path='/', same_site='lax') used when setting it
        cookie_manager.set(
            COOKIE_KEY,
            "",
            expires_at=datetime.now() - timedelta(days=1),
            same_site="lax",
            key="delete_profile_cookie",
        )
    except Exception:
        pass
    st.session_state["_last_saved_signature"] = _snapshot_signature({}, _current_prefs())


def request_clear_profile() -> None:
    """Clear session seeds and defer cookie deletion to the post-rerun render pass."""
    st.session_state.seeds = {}
    st.session_state["_pending_clear_cookie"] = True


def _snapshot_signature(seeds: dict[str, float], prefs: dict[str, Any]) -> str:
    return json.dumps({"seeds": seeds, "prefs": prefs}, sort_keys=True, separators=(",", ":"))


def _current_prefs() -> dict[str, Any]:
    return {k: st.session_state.get(k) for k in PREF_KEYS if k in st.session_state}


def restore_session_from_cookie(cookie_manager: stx.CookieManager) -> bool:
    """Restore seeds and preferences from browser cookie into session state once per session."""
    if st.session_state.get("_cookie_restored"):
        return False

    profile = load_profile(cookie_manager)
    if profile is not None:
        clean_seeds = _sanitize_seeds(profile.get("seeds"))
        if clean_seeds:
            st.session_state.seeds = clean_seeds
        prefs = profile.get("prefs")
        if isinstance(prefs, dict):
            for pref_key in PREF_KEYS:
                if pref_key in prefs:
                    st.session_state[pref_key] = prefs[pref_key]

    st.session_state["_cookie_restored"] = True
    # Snapshot baseline right after restore so initial page load never overwrites cookies
    st.session_state["_last_saved_signature"] = _snapshot_signature(
        st.session_state.get("seeds", {}),
        _current_prefs(),
    )
    return bool(st.session_state.get("seeds"))


def auto_save_on_change(cookie_manager: stx.CookieManager, seeds: dict[str, float]) -> None:
    """Persist seeds and preferences to cookie (or flush a pending clear) without calling st.rerun()."""
    if st.session_state.pop("_pending_clear_cookie", False):
        clear_profile(cookie_manager)
        return
    prefs = _current_prefs()
    sig = _snapshot_signature(seeds, prefs)
    prev_sig = st.session_state.get("_last_saved_signature")
    if prev_sig is None:
        st.session_state["_last_saved_signature"] = sig
        return
    if sig != prev_sig:
        save_profile(cookie_manager, seeds, prefs)
        st.session_state["_last_saved_signature"] = sig
