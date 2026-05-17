import sys
from pathlib import Path

import streamlit as st

root_path = Path(__file__).parent.parent.parent
if str(root_path) not in sys.path:
    sys.path.append(str(root_path))

from app.memory.context import build_memory_context_block
from app.services import mongo_store
from app.services.ai_service import ai_service
from app.utils.auth import require_auth, session_user_key

require_auth()

st.title("💬 AI Chat Assistant")
st.caption(f"LLM backend: contextual memory from Mongo + local fallbacks.")

if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": "Hello — I am your AgriTech copilot. Ask about soil, crops, livestock, markets, or climate risk. I will use your saved farm profile when available.",
        }
    ]

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input("Ask about crops, weather, soil, livestock, or farm management…"):
    with st.chat_message("user"):
        st.markdown(prompt)
    st.session_state.messages.append({"role": "user", "content": prompt})

    mem = build_memory_context_block(session_user_key())
    with st.chat_message("assistant"):
        placeholder = st.empty()
        full = ""
        stream = ai_service.chat_response_stream(st.session_state.messages, memory_context=mem)
        for chunk in stream:
            full += chunk
            placeholder.markdown(full + "▌")
        placeholder.markdown(full)

    st.session_state.messages.append({"role": "assistant", "content": full})
    mongo_store.append_chat_turn(session_user_key(), prompt, full)
