import sys
from pathlib import Path

import streamlit as st

root_path = Path(__file__).parent.parent.parent
if str(root_path) not in sys.path:
    sys.path.append(str(root_path))

from app.services import mongo_store
from app.utils.auth import require_auth, session_user_key

require_auth()

ui = st.session_state.get("user_info") or {}

st.title("⚙️ Settings & profile")

tab1, tab2, tab3 = st.tabs(["Profile", "Farm memory", "API keys"])

with tab1:
    st.subheader("User profile")
    name = st.text_input("Full name", value=ui.get("name") or "")
    st.text_input("Email", value=ui.get("email") or "", disabled=True)
    st.text_input("Auth", value=ui.get("auth_provider", "clerk"), disabled=True)
    if st.button("Save display name to memory DB"):
        mongo_store.merge_user_profile(session_user_key(), {"display_name": name})
        st.success("Saved to Mongo `ai_memory.profile` (when database is connected).")

with tab2:
    st.subheader("Persistent AI memory")
    st.caption("Used by Chat and research to personalize answers.")
    farm_type = st.text_input("Farm type", placeholder="Mixed crop-livestock / horticulture / aquaculture")
    soil_type = st.text_input("Dominant soil texture", placeholder="Clay loam, sandy loam…")
    crops = st.text_input("Crops in rotation", placeholder="Maize, beans, cassava…")
    livestock = st.text_input("Livestock", placeholder="Broilers, layers, small ruminants…")
    region = st.text_input("Region / climate", placeholder="Guinea savanna, highland tropics…")
    if st.button("Save farm memory", type="primary"):
        mongo_store.merge_user_profile(
            session_user_key(),
            {
                "farm_type": farm_type,
                "soil_type": soil_type,
                "crops": crops,
                "livestock": livestock,
                "region": region,
            },
        )
        st.success("Farm memory updated.")

with tab3:
    st.subheader("AI provider configuration")
    st.markdown("Keys are read from environment (`.env` / hosting secrets). Priority: **OpenAI → Anthropic → Gemini → Ollama**.")
    st.code(
        "OPENAI_API_KEY=\nANTHROPIC_API_KEY=\nGOOGLE_API_KEY=\nOLLAMA_BASE_URL=http://127.0.0.1:11434",
        language="text",
    )
