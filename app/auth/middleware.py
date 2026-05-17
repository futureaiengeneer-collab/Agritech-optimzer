"""
Authentication middleware for AgriTech OS.
Provides decorators and helpers to protect Streamlit pages.
"""
from __future__ import annotations

import streamlit as st
from app.utils.auth import require_auth, bootstrap_auth, init_session_state

def ensure_authenticated():
    """
    Standard check for every page.
    Bootstraps auth from cookies/params and stops execution if not authed.
    """
    init_session_state()
    bootstrap_auth()
    
    if not st.session_state.get("authentication_status"):
        # We allow main.py to handle its own login UI, but other pages should stop.
        # However, require_auth() already handles the stop logic.
        require_auth()

def auth_aware_sidebar():
    """Render a sidebar that is aware of the user's login state."""
    if st.session_state.get("authentication_status"):
        ui = st.session_state.get("user_info") or {}
        with st.sidebar:
            st.markdown("---")
            col1, col2 = st.columns([1, 3])
            with col1:
                if ui.get("image_url"):
                    st.image(ui["image_url"], width=40)
                else:
                    st.markdown("👤")
            with col2:
                st.markdown(f"**{ui.get('name', 'User')}**")
                st.caption(ui.get("email", ""))
            
            if st.button("Logout", use_container_width=True, key="sidebar_logout"):
                from app.utils.auth import logout
                logout()
