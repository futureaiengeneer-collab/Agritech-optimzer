import sys
from pathlib import Path

import streamlit as st

root_path = Path(__file__).parent.parent.parent
if str(root_path) not in sys.path:
    sys.path.append(str(root_path))

from app.ai_engine.llm_client import chat_complete
from app.utils.auth import require_auth

require_auth()

try:
    from api.index import DISEASES, HEALTH_SCHEDULES, SPECIES_DATA
except Exception:
    SPECIES_DATA = {
        "cattle": {"dmi_multiplier": 0.025, "name": "Cattle", "default_weight": 450.0},
        "poultry (broilers/layers)": {"dmi_multiplier": 0.05, "name": "Poultry", "default_weight": 2.0},
        "goat": {"dmi_multiplier": 0.03, "name": "Goat", "default_weight": 50.0},
        "pigs": {"dmi_multiplier": 0.035, "name": "Pigs", "default_weight": 100.0},
    }
    DISEASES = {}
    HEALTH_SCHEDULES = {}

st.title("🐄 Livestock & animal intelligence")
st.markdown("Poultry, cattle, goats, sheep, fish, pigs — feeding, health, schedules, and AI vet triage.")

species_keys = list(SPECIES_DATA.keys())
animal = st.selectbox("Animal system", species_keys, format_func=lambda k: SPECIES_DATA[k]["name"])
weight = st.number_input("Body weight (kg)", value=float(SPECIES_DATA[animal].get("default_weight", 50.0)))
stage = st.selectbox(
    "Life stage",
    ["Maintenance", "Growth", "Lactation (high yield)", "Lactation (low yield)", "Finishing"],
)

tab_a, tab_b, tab_c, tab_d = st.tabs(["Feed optimization", "AI animal doctor", "Vaccination & health", "Production tracking"])

with tab_a:
    mult = SPECIES_DATA[animal]["dmi_multiplier"]
    if stage.lower() == "growth":
        mult *= 1.2
    elif "high" in stage.lower():
        mult *= 1.4
    elif "low" in stage.lower():
        mult *= 1.15
    dmi = weight * mult
    st.metric("Estimated daily DMI (kg)", f"{dmi:.2f}")
    st.caption("Illustrative dry-matter intake — validate with a nutritionist and forage tests.")
    if st.button("Generate ration narrative", type="primary"):
        st.markdown(
            chat_complete(
                [
                    {"role": "system", "content": "You are a monogastric and ruminant nutritionist. Be species-specific."},
                    {
                        "role": "user",
                        "content": f"Species key={animal}, weight_kg={weight}, stage={stage}, DMI estimate={dmi:.2f} kg. Outline concentrate/roughage split and risks.",
                    },
                ],
                temperature=0.35,
            )
        )

with tab_b:
    symptoms = st.multiselect(
        "Symptoms observed",
        ["fever", "coughing", "nasal discharge", "lameness", "reduced feed intake", "bloating", "nervous signs"],
    )
    if st.button("Run AI triage", type="primary") and symptoms:
        matches = []
        for code, info in DISEASES.items():
            overlap = [s for s in info.get("symptoms", []) if s in symptoms]
            if overlap:
                matches.append((info["name"], len(overlap), info.get("treatment", "")))
        matches.sort(key=lambda x: x[1], reverse=True)
        if matches:
            st.warning("Heuristic matches (not a diagnosis): " + ", ".join(m[0] for m in matches[:3]))
        st.markdown(
            chat_complete(
                [
                    {
                        "role": "system",
                        "content": "You are a veterinarian. Give safe triage steps, when to call a vet, and differential considerations.",
                    },
                    {
                        "role": "user",
                        "content": f"Species={animal}, symptoms={symptoms}. Known rule matches={matches[:3]}.",
                    },
                ],
                temperature=0.25,
            )
        )

with tab_c:
    rows = HEALTH_SCHEDULES.get(animal, HEALTH_SCHEDULES.get(animal.split()[0], []))
    if rows:
        for r in rows:
            st.write(f"**{r.get('task')}** — {r.get('frequency')} ({r.get('importance')})")
    else:
        st.info("No bundled schedule for this key — consult national veterinary guidelines.")

with tab_d:
    st.number_input("Eggs / day (layers)", value=0)
    st.number_input("Milk L / day (dairy)", value=0.0)
    st.number_input("ADG g/day (growth lots)", value=0)
    st.caption("Wire these metrics to Mongo `livestock` / `animal_health` collections in your deployment.")
