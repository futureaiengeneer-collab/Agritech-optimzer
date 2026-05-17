import sys
from pathlib import Path

import streamlit as st

root_path = Path(__file__).parent.parent.parent
if str(root_path) not in sys.path:
    sys.path.append(str(root_path))

from app.services import mongo_store
from app.utils.auth import require_auth, session_user_key
from app.vision.analyze import analyze_uploaded_image

require_auth()

st.title("👁️ Computer vision — farm & livestock imaging")
st.markdown("Extends the Optimizer upload flow: disease cues, leaf health heuristics, and multimodal LLM when Gemini keys are present.")

up = st.file_uploader("Upload leaf, canopy, fruit, or animal photo", type=["jpg", "png", "jpeg"])
if up:
    st.image(up, use_container_width=True)
    if st.button("Analyze", type="primary"):
        raw = up.read()
        with st.spinner("Analyzing…"):
            res = analyze_uploaded_image(raw, up.name)
        st.metric("Farm / canopy score", res["farm_condition_score"])
        st.markdown(res["ai_summary"])
        mongo_store.append_image_analysis(session_user_key(), {"filename": up.name, "module": "vision_page", **res})
