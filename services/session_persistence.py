"""Single-cookie session persistence with explicit user consent and cloud-iframe support.

Stores consent, taste seeds, and display preferences in one compact JSON cookie
(`animashelf_profile`) so saves and clears are atomic with zero multi-iframe race.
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


def _cookie_security_attrs() -> tuple[str, bool]:
    """Use SameSite=None; Secure on HTTPS (required inside cloud iframes), Lax on HTTP localhost."""
    try:
        url = str(getattr(getattr(st, "context", None), "url", "") or "")
        if url.startswith("https://"):
            return "none", True
    except Exception:
        pass
    return "lax", False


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


def _read_cookie_raw(name: str, cookie_manager: stx.CookieManager | None = None) -> Any:
    try:
        ctx_cookies = getattr(st, "context", None)
        if ctx_cookies is not None and hasattr(ctx_cookies, "cookies"):
            val = ctx_cookies.cookies.get(name)
            if val is not None and val != "":
                return val
    except Exception:
        pass
    if cookie_manager is not None:
        try:
            val = cookie_manager.get(name)
            if val is not None and val != "":
                return val
        except Exception:
            return None
    return None


def save_profile(
    cookie_manager: stx.CookieManager,
    seeds: dict[str, float],
    prefs: dict[str, Any] | None = None,
    consent: bool = True,
) -> None:
    """Persist consent, taste profile, and preferences atomically in a single cookie."""
    same_site, secure = _cookie_security_attrs()
    payload: dict[str, Any] = {"consent": consent}
    if consent:
        payload["seeds"] = seeds
        if prefs:
            payload["prefs"] = prefs
    serialized = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    try:
        cookie_manager.set(
            COOKIE_KEY,
            serialized,
            expires_at=datetime.now() + timedelta(days=COOKIE_EXPIRY_DAYS),
            same_site=same_site,
            secure=secure if secure else None,
            key="save_profile_cookie",
        )
    except Exception:
        pass


def load_profile(cookie_manager: stx.CookieManager | None = None) -> dict[str, Any] | None:
    """Read previously saved profile payload from st.context.cookies or CookieManager."""
    return parse_profile_payload(_read_cookie_raw(COOKIE_KEY, cookie_manager))


def clear_profile(cookie_manager: stx.CookieManager) -> None:
    """Overwrite the profile cookie with cleared consent & empty seeds (more reliable than past-expiry in cloud iframes)."""
    same_site, secure = _cookie_security_attrs()
    cleared_payload = json.dumps({"consent": None, "seeds": {}}, separators=(",", ":"))
    try:
        cookie_manager.set(
            COOKIE_KEY,
            cleared_payload,
            expires_at=datetime.now() + timedelta(days=COOKIE_EXPIRY_DAYS),
            same_site=same_site,
            secure=secure if secure else None,
            key="delete_profile_cookie",
        )
    except Exception:
        pass
    st.session_state["_last_saved_signature"] = _snapshot_signature({}, _current_prefs(), None)


def _bump_consent_widget() -> None:
    st.session_state["_consent_widget_gen"] = int(st.session_state.get("_consent_widget_gen", 0)) + 1


def request_clear_profile() -> None:
    """Clear session seeds/consent and defer cookie clear to the post-rerun render pass."""
    st.session_state["seeds"] = {}
    st.session_state["cookie_consent"] = None
    _bump_consent_widget()
    st.session_state["_pending_clear_cookie"] = True


def request_set_consent(allowed: bool) -> None:
    """Record user cookie consent choice and flush to browser cookie on post-rerun pass."""
    st.session_state["cookie_consent"] = allowed
    _bump_consent_widget()
    st.session_state["_last_saved_signature"] = None


def _snapshot_signature(seeds: dict[str, float], prefs: dict[str, Any], consent: bool | None) -> str:
    return json.dumps({"consent": consent, "seeds": seeds, "prefs": prefs}, sort_keys=True, separators=(",", ":"))


def _current_prefs() -> dict[str, Any]:
    return {k: st.session_state.get(k) for k in PREF_KEYS if k in st.session_state}


def restore_session_from_cookie(cookie_manager: stx.CookieManager) -> bool:
    """Restore consent, seeds, and prefs from cookie once CookieManager is ready."""
    if st.session_state.get("_cookie_restored"):
        return False

    cm_cookies = getattr(cookie_manager, "cookies", None)
    cm_ready = isinstance(cm_cookies, dict) and len(cm_cookies) > 0
    profile = load_profile(cookie_manager)

    # Behind cloud proxies (Streamlit Cloud), st.context.cookies may omit JS cookies and
    # CookieManager returns default={} on Render #1 until React mounts and triggers Render #2.
    if profile is None and not cm_ready:
        passes = int(st.session_state.get("_cookie_probe_passes", 0))
        if passes < 1:
            st.session_state["_cookie_probe_passes"] = passes + 1
            return False

    if profile is not None:
        if "consent" in profile:
            raw_consent = profile.get("consent")
            consent_val: bool | None = True if raw_consent is True else False if raw_consent is False else None
        else:
            # Backwards compatibility for older cookies written without explicit consent field
            consent_val = True if profile.get("seeds") else None

        st.session_state["cookie_consent"] = consent_val
        _bump_consent_widget()
        if consent_val is True:
            clean_seeds = _sanitize_seeds(profile.get("seeds"))
            if clean_seeds:
                st.session_state["seeds"] = clean_seeds
            prefs = profile.get("prefs")
            if isinstance(prefs, dict):
                for pref_key in PREF_KEYS:
                    if pref_key in prefs:
                        st.session_state[pref_key] = prefs[pref_key]

    st.session_state["_cookie_restored"] = True
    st.session_state["_last_saved_signature"] = _snapshot_signature(
        st.session_state.get("seeds", {}),
        _current_prefs(),
        st.session_state.get("cookie_consent"),
    )
    return bool(st.session_state.get("seeds"))


def auto_save_on_change(cookie_manager: stx.CookieManager, seeds: dict[str, float]) -> None:
    """Persist consent, seeds, and preferences atomically when consented & changed."""
    if st.session_state.pop("_pending_clear_cookie", False):
        clear_profile(cookie_manager)
        return

    if not st.session_state.get("_cookie_restored"):
        return

    consent = st.session_state.get("cookie_consent")
    if consent is None:
        return

    prefs = _current_prefs()
    effective_seeds = seeds if consent is True else {}
    effective_prefs = prefs if consent is True else {}
    sig = _snapshot_signature(effective_seeds, effective_prefs, consent)
    prev_sig = st.session_state.get("_last_saved_signature")
    if sig != prev_sig:
        save_profile(cookie_manager, effective_seeds, effective_prefs, consent=bool(consent))
        st.session_state["_last_saved_signature"] = sig
