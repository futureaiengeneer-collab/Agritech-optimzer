"""
Authentication: Clerk session JWT (Google + email via Clerk), optional demo login,
cookie persistence, and MongoDB user sync.
"""
from __future__ import annotations

import os
from typing import Any, Dict, Optional, Tuple

import streamlit as st
from dotenv import load_dotenv

from app.utils.secrets_bridge import hydrate_streamlit_secrets_into_environ

hydrate_streamlit_secrets_into_environ()
load_dotenv()

from app.auth.clerk_jwt import claims_to_user_info, decode_clerk_session_token
from app.services import mongo_store

COOKIE_NAME = os.getenv("AGRI_AUTH_COOKIE", "agritech_clerk_jwt")
DEMO_AUTH = os.getenv("DEMO_AUTH_ENABLED", "").lower() in ("1", "true", "yes")
DEMO_USERS = {
    "admin": "password",
    "farmer": "farm123",
}


def get_cookie_manager():
    try:
        from extra_streamlit_components import CookieManager

        return CookieManager(key="agritech_auth_cookie_mgr")
    except Exception:
        return None


def init_session_state():
    if "authentication_status" not in st.session_state:
        st.session_state["authentication_status"] = None
    if "user_info" not in st.session_state:
        st.session_state["user_info"] = None
    if "clerk_jwt" not in st.session_state:
        st.session_state["clerk_jwt"] = None
    if "auth_mode" not in st.session_state:
        st.session_state["auth_mode"] = None
    if "_auth_error" not in st.session_state:
        st.session_state["_auth_error"] = None


def verify_clerk_token(token: str) -> Tuple[bool, Optional[Dict[str, Any]]]:
    try:
        claims = decode_clerk_session_token(token.strip())
        user_info = claims_to_user_info(claims)
        return True, user_info
    except Exception:
        return False, None


def persist_cookie(cookie_manager, token: str):
    if not cookie_manager:
        return
    try:
        days = int(os.getenv("AGRI_AUTH_COOKIE_DAYS", "7"))
        cookie_manager.set(COOKIE_NAME, token, max_age=days * 86400)
    except Exception:
        pass


def read_cookie_token(cookie_manager) -> Optional[str]:
    if not cookie_manager:
        return None
    try:
        return cookie_manager.get(COOKIE_NAME)
    except Exception:
        return None


def clear_cookie(cookie_manager):
    if not cookie_manager:
        return
    try:
        cookie_manager.delete(COOKIE_NAME)
    except Exception:
        try:
            cookie_manager.set(COOKIE_NAME, "", max_age=0)
        except Exception:
            pass


def _set_authenticated(user_info: Dict[str, Any], jwt_token: Optional[str], mode: str):
    st.session_state["authentication_status"] = True
    st.session_state["user_info"] = user_info
    st.session_state["clerk_jwt"] = jwt_token
    st.session_state["auth_mode"] = mode


def _clear_auth():
    st.session_state["authentication_status"] = None
    st.session_state["user_info"] = None
    st.session_state["clerk_jwt"] = None
    st.session_state["auth_mode"] = None


from app.auth.session_manager import session_manager

def bootstrap_auth(cookie_manager=None) -> None:
    """
    Restore Clerk session from query param or cookie; refresh Clerk JWT on each run.
    Call early on each run (e.g. from main.py and require_auth).
    """
    init_session_state()
    cm = cookie_manager if cookie_manager is not None else get_cookie_manager()

    # 1. Check for incoming token from Clerk Bridge
    qp = st.query_params
    if "clerk_token" in qp and qp.get("clerk_token"):
        token = str(qp.get("clerk_token"))
        ok, user_info = session_manager.set_session(token, "clerk")
        if ok:
            persist_cookie(cm, token)
            # Remove token from URL to keep it clean
            try:
                st.query_params.clear()
            except Exception:
                pass
            st.rerun()
        else:
            try:
                st.query_params.clear()
            except Exception:
                pass
            st.session_state["_auth_error"] = (
                "Sign-in failed. The token may be expired or invalid. "
                "Check your Clerk JWKS configuration."
            )
        return

    # 2. Skip if already authenticated in demo mode (no token refresh needed)
    if st.session_state.get("authentication_status") is True and st.session_state.get("auth_mode") == "demo":
        return

    # 3. If authenticated with Clerk, verify token is still valid
    if st.session_state.get("authentication_status") is True:
        tok = st.session_state.get("clerk_jwt")
        if tok:
            ok, user_info = verify_clerk_token(str(tok))
            if ok and user_info:
                # Refresh user info from Mongo periodically if needed
                st.session_state["user_info"] = user_info
                return
        
        # If verification fails, try to restore from cookie or clear
        _clear_auth()
        clear_cookie(cm)

    # 4. Attempt session restoration from cookie
    cookie_tok = read_cookie_token(cm)
    if cookie_tok:
        ok, user_info = session_manager.set_session(str(cookie_tok), "clerk")
        if ok:
            return
        # If cookie token is invalid, clear it
        clear_cookie(cm)


def verify_login(email: str, password: str) -> Tuple[bool, Optional[Dict[str, Any]]]:
    """
    Optional local demo login (DEMO_AUTH_ENABLED=true). Production uses Clerk on the bridge.
    """
    if not DEMO_AUTH:
        return False, None
    if not email or not password:
        return False, None
    key = email.split("@")[0].lower()
    if DEMO_USERS.get(key) == password:
        return True, {
            "email": email,
            "name": key.capitalize(),
            "clerk_user_id": f"demo:{email}",
            "auth_provider": "demo",
            "image_url": "",
        }
    return False, None


def require_auth():
    init_session_state()
    bootstrap_auth()
    if st.session_state.get("authentication_status") is not True:
        st.warning("Please sign in from the home page to access this module.")
        try:
            if st.button("Go to sign-in"):
                st.switch_page("main.py")
        except Exception:
            st.caption("Open **main.py** (home) in the sidebar to sign in with Clerk.")
        st.stop()


def logout():
    cm = get_cookie_manager()
    _clear_auth()
    clear_cookie(cm)
    st.rerun()


def finalize_demo_session(user_info: Dict[str, Any]) -> None:
    init_session_state()
    mongo_store.upsert_user_from_clerk(user_info)
    _set_authenticated(user_info, None, "demo")


def auth_bridge_url() -> str:
    explicit = os.getenv("AGRI_AUTH_BRIDGE_URL", "").strip()
    if explicit:
        return explicit
    base = os.getenv("BACKEND_PUBLIC_URL", "").strip().rstrip("/")
    if base:
        return f"{base}/auth/clerk-bridge"
    return os.getenv("AGRI_AUTH_BRIDGE_DEFAULT", "http://127.0.0.1:8000/auth/clerk-bridge").strip()


def streamlit_public_url() -> str:
    return os.getenv("STREAMLIT_PUBLIC_URL", "http://127.0.0.1:8501").strip()


def session_user_key() -> str:
    """Stable key for Mongo memory (Clerk user id, email, or demo id)."""
    init_session_state()
    ui = st.session_state.get("user_info") or {}
    return str(ui.get("clerk_user_id") or ui.get("email") or "anonymous")
