import sys
from pathlib import Path

import streamlit as st

root_path = Path(__file__).parent.parent.parent
if str(root_path) not in sys.path:
    sys.path.append(str(root_path))

from app.ai_engine.llm_client import chat_complete
from app.utils.auth import require_auth

require_auth()

st.title("🧭 Smart farm planner")
st.markdown("Autonomous-style planning: rotation, fertilizer windows, climate risk — LLM-augmented.")

prev = st.text_input("Previous season crops", placeholder="Maize → soy → fallow")
target = st.text_input("Target crops next season", placeholder="Rice + relay legume")
risk = st.slider("Drought risk concern (1-5)", 1, 5, 3)
if st.button("Generate plan", type="primary"):
    st.markdown(
        chat_complete(
            [
                {
                    "role": "system",
                    "content": "You are a farm systems planner. Output week-by-week priorities and risk mitigations.",
                },
                {
                    "role": "user",
                    "content": f"Rotation context: {prev}. Targets: {target}. Drought concern={risk}/5.",
                },
            ],
            temperature=0.4,
        )
    )
