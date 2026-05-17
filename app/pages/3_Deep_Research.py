import sys
from pathlib import Path

import streamlit as st

root_path = Path(__file__).parent.parent.parent
if str(root_path) not in sys.path:
    sys.path.append(str(root_path))

from app.research.web_snippets import fetch_snippets
from app.services import mongo_store
from app.services.ai_service import ai_service
from app.utils.auth import require_auth, session_user_key

require_auth()

st.title("🔬 Deep Research AI")
st.markdown("**Mode 1 — General research** (no upload). **Mode 2 — Document-aware** (optional PDF/CSV/text context).")

mode = st.radio("Research mode", ["General (no upload)", "Documents + synthesis"], horizontal=True)

col1, col2 = st.columns([1, 2])

with col1:
    topic = st.text_input("Research topic / question", placeholder="e.g., Regenerative practices for maize in sub-humid tropics")
    depth = st.select_slider("Depth", options=["Brief overview", "Standard analysis", "Deep dive"])
    sources = st.multiselect(
        "Angles",
        ["Academic framing", "Market & trade", "Climate risk", "On-farm operations", "Policy"],
        default=["Academic framing", "On-farm operations"],
    )
    uploaded_files = None
    if mode.startswith("Documents"):
        uploaded_files = st.file_uploader(
            "Optional: PDF / CSV / TXT for grounding", accept_multiple_files=True, type=["pdf", "csv", "txt"]
        )
    start_btn = st.button("Run research", type="primary", use_container_width=True)

with col2:
    st.subheader("Output")
    if start_btn and topic.strip():
        doc_context = ""
        if uploaded_files:
            parts = []
            for uf in uploaded_files:
                try:
                    raw = uf.read()
                    if uf.name.lower().endswith(".pdf"):
                        parts.append(f"[{uf.name}] (PDF binary omitted — summarize from filename and user topic.)")
                    else:
                        text = raw.decode("utf-8", errors="ignore")[:12000]
                        parts.append(f"### {uf.name}\n{text}")
                except Exception as exc:
                    parts.append(f"{uf.name}: read error {exc}")
            doc_context = "\n\n".join(parts)

        snippets = fetch_snippets(topic, max_results=7)
        with st.status("Running research pipeline…", expanded=True) as status:
            st.write("Gathering open-web snippets…")
            st.write("Merging document context…" if doc_context else "No uploads — general synthesis.")
            report = ai_service.generate_research_report(
                topic=topic,
                depth=depth,
                sources=sources,
                context=doc_context,
                web_snippets=snippets,
            )
            status.update(label="Complete", state="complete")

        st.markdown(report)
        mongo_store.append_research_session(
            session_user_key(),
            {"topic": topic, "mode": mode, "depth": depth, "has_upload": bool(uploaded_files)},
        )
        st.download_button("Download report (.md)", data=report, file_name="deep_research.md", mime="text/markdown")
    elif start_btn:
        st.warning("Enter a topic to begin.")
    else:
        st.info("Configure parameters and run research. Web snippets use DuckDuckGo when `duckduckgo-search` is installed.")
