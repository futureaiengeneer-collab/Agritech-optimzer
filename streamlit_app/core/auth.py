import streamlit as st

VALID_USERS = {
    "admin": "password",
    "farmer": "farm123",
}

def init_auth():
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False
        st.session_state.username = ""
        st.session_state.display_name = ""

def is_authenticated() -> bool:
    return st.session_state.get("authenticated", False)

def login(username: str, password: str) -> bool:
    if VALID_USERS.get(username) == password:
        st.session_state.authenticated = True
        st.session_state.username = username
        st.session_state.display_name = username.capitalize()
        return True
    return False

def logout():
    st.session_state.authenticated = False
    st.session_state.username = ""
    st.session_state.display_name = ""
    st.rerun()

def require_auth():
    """Call at the top of every page to enforce login."""
    init_auth()
    if not is_authenticated():
        st.warning("🔐 Please log in to access this page.")
        st.stop()
