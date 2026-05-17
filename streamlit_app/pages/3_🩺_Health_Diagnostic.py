import streamlit as st
from core.auth import require_auth
from core.logic import diagnose_symptoms, DISEASES, ollama_chat, OLLAMA_DIAGNOSIS_MODEL

require_auth()

st.title("🩺 Interactive Health Diagnostic Wizard")
st.write("Select observed symptoms below to get an AI-driven health assessment.")

# Extract all unique symptoms
all_symptoms = set()
for d in DISEASES.values():
    all_symptoms.update(d["symptoms"])
all_symptoms = sorted(list(all_symptoms))

st.warning("⚠️ Disclaimer: This AI tool is for informational purposes only. Always consult a certified veterinarian for definitive medical advice.")

col1, col2 = st.columns([1, 1.5])

with col1:
    st.subheader("Observed Symptoms")
    selected_symptoms = st.multiselect("Select symptoms", all_symptoms)
    species = st.text_input("Species (optional)", placeholder="e.g. Cattle")
    
    run_btn = st.button("🔬 Run Diagnostic Analysis", type="primary")

with col2:
    st.subheader("Diagnostic Results")
    if run_btn:
        if not selected_symptoms:
            st.error("Please select at least one symptom.")
        else:
            with st.spinner("Analyzing symptoms..."):
                results = diagnose_symptoms(selected_symptoms, species)
                matches = results.get("potential_diseases", [])
                
                if matches:
                    for match in matches:
                        with st.expander(f"{match['disease_name']} ({match['match_percentage']}% match)", expanded=True):
                            sev = match["severity"].lower()
                            color = "🟡" if sev == "medium" else "🟠" if sev == "high" else "🔴" if sev == "critical" else "⚫"
                            st.write(f"**Severity:** {color} {match['severity'].capitalize()}")
                            st.write(f"**Treatment:** {match['treatment']}")
                            st.caption(f"Matched symptoms: {', '.join(match['matching_symptoms'])}")
                else:
                    st.info("No matching diseases found in our local database for these symptoms.")
                
                st.markdown("---")
                st.subheader("🤖 AI Veterinary Assistant Analysis")
                try:
                    prompt = f"A farmer's {species or 'animal'} is showing the following symptoms: {', '.join(selected_symptoms)}. Based on veterinary knowledge, what could be the likely cause and recommended immediate actions? Keep the response concise, informative, and under 4 short sentences."
                    ai_analysis = ollama_chat(
                        [
                            {"role": "system", "content": "You are an expert veterinary AI. Provide safe, actionable preliminary advice."},
                            {"role": "user", "content": prompt}
                        ],
                        model=OLLAMA_DIAGNOSIS_MODEL,
                        temperature=0.2
                    )
                    st.info(ai_analysis)
                except Exception as e:
                    st.warning(f"AI analysis temporarily unavailable. Check your Ollama connection. Details: {e}")
    else:
        st.info("Select symptoms and click 'Run Diagnostic Analysis' to see results.")
