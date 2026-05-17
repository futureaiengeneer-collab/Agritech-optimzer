import streamlit as st
import json
from core.auth import require_auth
from core.logic import (
    ollama_available,
    ollama_chat,
    synthesize_with_sources,
    web_search,
    retrieve_relevant_memory,
    save_ai_memory,
    load_ai_memory,
    fallback_general_answer,
    fallback_research_answer,
    generate_farm_report_pptx,
    generate_farm_report_pdf,
    generate_farm_report_text,
    send_report_via_email,
    OLLAMA_MODEL
)
import os
from core.logic import DATA_DIR

require_auth()

st.title("🤖 AI Farm Assistant")

col1, col2 = st.columns([3, 1])
with col1:
    st.write("Your personal AI assistant for farm management, agronomy, and business analysis.")
with col2:
    if ollama_available():
        st.success("🟢 AI Online")
    else:
        st.warning("🔴 AI Offline")

mode = st.radio("Select Mode", ["Agronomist", "Vet", "Business Analyst", "Assistant"], horizontal=True)

# Chat UI
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

# Display chat history
for msg in st.session_state.chat_history:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if "citations" in msg and msg["citations"]:
            with st.expander("Sources"):
                for cite in msg["citations"]:
                    st.markdown(f"- [{cite['title']}]({cite['url']})")

# Chat input
if prompt := st.chat_input("Ask a question..."):
    with st.chat_message("user"):
        st.markdown(prompt)
    
    st.session_state.chat_history.append({"role": "user", "content": prompt})
    
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            past_context = retrieve_relevant_memory(st.session_state.username, prompt)
            
            prompts = {
                "Agronomist": "You are a senior Agronomist. Provide expert advice on crops, soil, and general farming.",
                "Vet": "You are a professional Veterinarian. Focus on livestock health, disease prevention, and treatment.",
                "Business Analyst": "You are a Farm Business Analyst. Help with market prices, budgeting, and scaling operations.",
                "Assistant": "You are a helpful Farm Assistant. Help with daily tasks, schedules, and reminders."
            }
            sys_prompt = prompts.get(mode, prompts["Assistant"]) + " Use the provided context to give a precise and helpful response."
            
            query_lower = prompt.lower()
            web_intent_terms = ("price", "market", "news", "latest", "today", "export", "import", "forecast")
            should_research = mode == "Business Analyst" or any(term in query_lower for term in web_intent_terms)
            
            citations = []
            answer = ""
            
            if should_research:
                citations = web_search(prompt)
                try:
                    answer = synthesize_with_sources(prompt, sys_prompt, st.session_state.chat_history, citations, past_context)
                except Exception:
                    answer = fallback_research_answer(prompt, citations)
            else:
                full_prompt = f"User Question: {prompt}\n\n"
                if past_context:
                    full_prompt += f"Related Past Info:\n{past_context}\n\n"
                
                messages = [{"role": "system", "content": sys_prompt}]
                for m in st.session_state.chat_history[-6:-1]:
                    messages.append({"role": m["role"], "content": m["content"]})
                messages.append({"role": "user", "content": full_prompt})
                
                try:
                    answer = ollama_chat(messages, model=OLLAMA_MODEL)
                except Exception:
                    answer = fallback_general_answer(mode, prompt, past_context)
            
            st.markdown(answer)
            if citations:
                with st.expander("Sources"):
                    for cite in citations:
                        st.markdown(f"- [{cite.get('title', 'Link')}]({cite.get('url', '#')})")
            
            # Save state and memory
            msg_obj = {"role": "assistant", "content": answer, "citations": citations}
            st.session_state.chat_history.append(msg_obj)
            
            mem = load_ai_memory()
            user_mem = mem.get(st.session_state.username, [])
            user_mem.extend([{"role": "user", "content": prompt}, msg_obj])
            mem[st.session_state.username] = user_mem[-20:]
            save_ai_memory(mem)

st.divider()

with st.expander("📄 Generate Farm Report"):
    topic = st.text_input("Report Topic", "Weekly Farm Status")
    format_type = st.radio("Format", ["PDF", "PPTX", "TXT"], horizontal=True)
    email = st.text_input("Email (optional, sends a copy)")
    
    if st.button("Generate Report", type="primary"):
        with st.spinner(f"Generating {format_type} report..."):
            # Dummy data for the report logic (we use the fallback builder here for simplicity since full report builder uses Ollama)
            from api.index import build_fallback_report_data
            data = build_fallback_report_data(topic)
            
            filename = None
            if format_type == "PPTX":
                filename = generate_farm_report_pptx(data)
            elif format_type == "PDF":
                filename = generate_farm_report_pdf(data)
            else:
                filename = generate_farm_report_text(data)
                
            if filename:
                filepath = os.path.join(DATA_DIR, filename)
                st.success(f"Report generated: {filename}")
                
                with open(filepath, "rb") as f:
                    st.download_button("Download Report", f, file_name=filename, use_container_width=True)
                
                if email:
                    with open(filepath, "r" if format_type == "TXT" else "rb") as f:
                        content = f.read() if format_type == "TXT" else "Binary report generated."
                    status = send_report_via_email(f"{topic} Report", "Please find the report generated.", email)
                    st.info(f"Email status: {status}")
            else:
                st.error("Failed to generate report.")
