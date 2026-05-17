"""
Session and JWT management for AgriTech OS.
Handles JWT persistence and token validation lifecycle.
"""
from __future__ import annotations

import streamlit as st
from typing import Any, Dict, Optional
from app.auth.clerk_jwt import decode_clerk_session_token, claims_to_user_info
from app.services import mongo_store

class SessionManager:
    @staticmethod
    def get_jwt() -> Optional[str]:
        return st.session_state.get("clerk_jwt")

    @staticmethod
    def set_session(token: str, mode: str = "clerk"):
        try:
            claims = decode_clerk_session_token(token)
            user_info = claims_to_user_info(claims)
            
            # Sync with MongoDB
            mongo_store.upsert_user_from_clerk(user_info)
            
            st.session_state["authentication_status"] = True
            st.session_state["user_info"] = user_info
            st.session_state["clerk_jwt"] = token
            st.session_state["auth_mode"] = mode
            return True, user_info
        except Exception as e:
            st.session_state["_auth_error"] = f"Session activation failed: {str(e)}"
            return False, None

    @staticmethod
    def clear_session():
        st.session_state["authentication_status"] = None
        st.session_state["user_info"] = None
        st.session_state["clerk_jwt"] = None
        st.session_state["auth_mode"] = None

    @staticmethod
    def is_active() -> bool:
        return bool(st.session_state.get("authentication_status"))

session_manager = SessionManager()
