import streamlit as st
from core.auth import init_auth, is_authenticated, login, logout

st.set_page_config(
    page_title="AgriTech Optimizer",
    page_icon="🌾",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Inject custom CSS
with open("assets/style.css") as f:
    st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

init_auth()

if not is_authenticated():
    # ── LOGIN PAGE ──────────────────────────────────────────────
    col1, col2, col3 = st.columns([1, 1.2, 1])
    with col2:
        st.markdown("## 🌾 AgriTech Optimizer")
        st.markdown("### Secure Login")
        with st.form("login_form"):
            username = st.text_input("Username", placeholder="e.g. admin")
            password = st.text_input("Password", type="password", placeholder="e.g. password")
            submitted = st.form_submit_button("Sign In", use_container_width=True)
            if submitted:
                if login(username, password):
                    st.success("✅ Login successful!")
                    st.rerun()
                else:
                    st.error("❌ Invalid credentials. Try admin / password")
else:
    # ── SIDEBAR ──────────────────────────────────────────────────
    with st.sidebar:
        st.markdown(f"### 🌾 AgriTech AI")
        st.markdown(f"**{st.session_state.display_name}** · Pro Member")
        if st.button("🚪 Sign Out", use_container_width=True):
            logout()
    
    # ── LANDING ──────────────────────────────────────────────────
    st.title("🌾 Welcome to AgriTech Optimizer")
    st.info("👈 Use the sidebar to navigate between pages.")
    
    # Quick dashboard preview metrics
    from core.data_store import get_herd, get_inventory
    herd = get_herd()
    inv = get_inventory()
    c1, c2, c3 = st.columns(3)
    c1.metric("🐄 Total Animals", len(herd))
    c2.metric("🌿 Supplies (kg)", inv["hay_kg"] + inv["silage_kg"])
    c3.metric("💉 Vaccine Doses", inv["vaccines_doses"])
