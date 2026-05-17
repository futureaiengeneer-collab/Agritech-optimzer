import os
import sys
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

root_path = Path(__file__).parent.parent
if str(root_path) not in sys.path:
    sys.path.insert(0, str(root_path))

load_dotenv()

from app.utils.auth import (
    auth_bridge_url,
    bootstrap_auth,
    finalize_demo_session,
    get_cookie_manager,
    init_session_state,
    logout,
    streamlit_public_url,
    verify_login,
)

if "ui_theme" not in st.session_state:
    st.session_state["ui_theme"] = "dark"

st.set_page_config(
    page_title="AgriTech Optimizer AI",
    page_icon="🌱",
    layout="wide",
    initial_sidebar_state="expanded",
)


def load_css():
    css_path = Path(__file__).parent / "styles" / "theme.css"
    if css_path.exists():
        with open(css_path, encoding="utf-8") as f:
            st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)
    if st.session_state.get("ui_theme") == "light":
        st.markdown(
            """
            <style>
            :root { --bg-color: #f8fafc; --text-main: #0f172a; --text-muted: #64748b; --card-bg: rgba(255,255,255,0.75); }
            .stApp { background-color: #f1f5f9 !important; color: #0f172a !important; }
            h1,h2,h3,h4,h5,h6 { color: #0f172a !important; -webkit-text-fill-color: initial !important; }
            </style>
            """,
            unsafe_allow_html=True,
        )


def login_ui():
    err = st.session_state.get("_auth_error")
    if err:
        st.error(err)
        st.session_state["_auth_error"] = None

    st.markdown(
        '<div style="text-align: center; padding-top: 3rem;">',
        unsafe_allow_html=True,
    )
    st.title("AgriTech Optimizer AI")
    st.markdown(
        "<p style='color: #94a3b8;'>Unified intelligent agricultural operating system.</p>",
        unsafe_allow_html=True,
    )
    st.markdown("</div>", unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown("### Sign in")
        st.caption(
            "Clerk handles Google OAuth and email securely. After configuring keys, open the bridge in the same browser."
        )
        bridge = auth_bridge_url()
        st.link_button(
            "Continue with Google or Email (Clerk)",
            bridge,
            use_container_width=True,
            type="primary",
        )
        st.markdown(
            f"<p style='font-size:12px;color:#94a3b8;'>Bridge URL: <code>{bridge}</code><br>"
            f"Return URL: <code>{streamlit_public_url()}</code></p>",
            unsafe_allow_html=True,
        )

        st.markdown("---")
        tab1, tab2 = st.tabs(["Email login (demo)", "Sign Up (demo)"])
        with tab1:
            with st.form("login_form"):
                email = st.text_input("Email", placeholder="admin@farm.local")
                password = st.text_input("Password", type="password")
                submit = st.form_submit_button("Sign In", use_container_width=True)
                if submit:
                    ok, user_info = verify_login(email, password)
                    if ok:
                        finalize_demo_session(user_info)
                        st.rerun()
                    else:
                        st.error(
                            "Invalid credentials, or demo login is disabled. Set DEMO_AUTH_ENABLED=true for local demo."
                        )

        with tab2:
            with st.form("signup_form"):
                st.text_input("Full Name", key="su_name")
                st.text_input("Email", key="su_email")
                st.text_input("Password", type="password", key="su_pw")
                st.form_submit_button("Create Account", use_container_width=True)
            st.caption("Production sign-up uses Clerk on the bridge. This tab is UI-only for now.")

    st.markdown(
        """
        <style>
            [data-testid="collapsedControl"] {display: none;}
            [data-testid="stSidebar"] {display: none;}
        </style>
        """,
        unsafe_allow_html=True,
    )


def main_dashboard():
    from app.auth.middleware import auth_aware_sidebar
    auth_aware_sidebar()

    st.markdown(
        """
        <div style="text-align: center; margin-bottom: 3rem; padding-top: 2rem;">
            <h1 style="font-size: 3rem; font-weight: 800; margin-bottom: 1rem;">AgriTech AI Operating System</h1>
            <p style="font-size: 1.2rem; color: #94a3b8; max-width: 800px; margin: 0 auto;">
                The complete platform for crop intelligence, livestock management, computer vision, and predictive farm analytics.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Services Grid
    st.markdown("### 🚀 Platform Services")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown(
            """
            <div style="background: var(--card-bg); padding: 1.5rem; border-radius: 12px; border: 1px solid var(--border-color); height: 100%;">
                <h3 style="margin-top: 0;">📊 Farm Dashboard</h3>
                <p style="color: var(--text-muted); font-size: 0.9rem;">Real-time analytics, yield forecasting, and weather patterns monitoring.</p>
            </div>
            """, unsafe_allow_html=True
        )
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown(
            """
            <div style="background: var(--card-bg); padding: 1.5rem; border-radius: 12px; border: 1px solid var(--border-color); height: 100%;">
                <h3 style="margin-top: 0;">💬 AI Assistant</h3>
                <p style="color: var(--text-muted); font-size: 0.9rem;">Context-aware copilot for agronomy, livestock health, and farm economics.</p>
            </div>
            """, unsafe_allow_html=True
        )

    with col2:
        st.markdown(
            """
            <div style="background: var(--card-bg); padding: 1.5rem; border-radius: 12px; border: 1px solid var(--border-color); height: 100%;">
                <h3 style="margin-top: 0;">🎯 Crop Optimizer</h3>
                <p style="color: var(--text-muted); font-size: 0.9rem;">Precision soil analysis, fertilizer optimization, and yield prediction.</p>
            </div>
            """, unsafe_allow_html=True
        )
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown(
            """
            <div style="background: var(--card-bg); padding: 1.5rem; border-radius: 12px; border: 1px solid var(--border-color); height: 100%;">
                <h3 style="margin-top: 0;">🐄 Livestock AI</h3>
                <p style="color: var(--text-muted); font-size: 0.9rem;">Health triage, vaccination scheduling, and feed optimization for your herd.</p>
            </div>
            """, unsafe_allow_html=True
        )

    with col3:
        st.markdown(
            """
            <div style="background: var(--card-bg); padding: 1.5rem; border-radius: 12px; border: 1px solid var(--border-color); height: 100%;">
                <h3 style="margin-top: 0;">👁️ Vision AI</h3>
                <p style="color: var(--text-muted); font-size: 0.9rem;">Computer vision for plant disease detection and farm condition scoring.</p>
            </div>
            """, unsafe_allow_html=True
        )
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown(
            """
            <div style="background: var(--card-bg); padding: 1.5rem; border-radius: 12px; border: 1px solid var(--border-color); height: 100%;">
                <h3 style="margin-top: 0;">📚 Deep Research</h3>
                <p style="color: var(--text-muted); font-size: 0.9rem;">Automated agricultural research, citation generation, and reporting.</p>
            </div>
            """, unsafe_allow_html=True
        )
        
    st.markdown("<br><hr style='border-color: var(--border-color); opacity: 0.5;'>", unsafe_allow_html=True)
    
    # System Status
    st.markdown("### ⚙️ System Status")
    def _prov_label():
        if os.getenv("OPENAI_API_KEY", "").strip():
            return "OpenAI"
        if os.getenv("ANTHROPIC_API_KEY", "").strip():
            return "Anthropic"
        if os.getenv("GOOGLE_API_KEY", "").strip() or os.getenv("GEMINI_API_KEY", "").strip():
            return "Gemini"
        return "Ollama / local"

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("AI Engine", _prov_label(), "Online")
    c2.metric("Authentication", "Clerk Secure", "Active")
    c3.metric("Database", "MongoDB Atlas", "Connected")
    c4.metric("Vision Model", "TensorFlow / Gemini", "Ready")

load_css()
init_session_state()
cm = get_cookie_manager()
bootstrap_auth(cm)

if st.session_state.get("authentication_status") is True:
    load_css()
    main_dashboard()
else:
    login_ui()
