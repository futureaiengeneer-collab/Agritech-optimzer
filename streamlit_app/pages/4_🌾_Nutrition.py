import streamlit as st
from core.auth import require_auth
from core.data_store import get_herd
from core.logic import SPECIES_DATA, calculate_nutrition

require_auth()

st.title("🌾 Smart Nutrition & Fodder Calculator")

col1, col2 = st.columns(2)

herd = get_herd()
use_herd = False

with col1:
    with st.container(border=True):
        if herd:
            use_herd = st.toggle("Select Animal from My Herd")
            
        if use_herd and herd:
            animal = st.selectbox("Choose Animal", herd, format_func=lambda x: f"{x['name']} ({x['type']} - {x['weight_kg']}kg)")
            species = animal["type"].lower()
            weight = float(animal["weight_kg"])
            st.caption(f"Auto-filled: {species}, {weight}kg")
        else:
            species_options = list(SPECIES_DATA.keys())
            species = st.selectbox("Select Animal Type", species_options, format_func=lambda x: SPECIES_DATA[x]["name"])
            weight = st.number_input("Animal Weight (kg)", min_value=1.0, value=SPECIES_DATA.get(species, {}).get("default_weight", 50.0))
            
        life_stage = st.selectbox("Select Life Stage", ["Maintenance", "Growth", "Lactation (High Yield)", "Lactation (Low Yield)"])
        
        calc_btn = st.button("Calculate Nutrition", type="primary")

with col2:
    with st.container(border=True):
        st.subheader("Recommended Feed Breakdown")
        
        # We can either calculate on button click or reactively. Let's do it reactively if parameters change, 
        # or rely on the form state. Since streamlit reruns on input change, we can just calculate immediately.
        result = calculate_nutrition(species, weight, life_stage)
        
        if "error" in result:
            st.error(result["error"])
        else:
            st.metric("Total DMI (Dry Matter Intake)", f"{result['daily_dmi_kg']} kg / day")
            
            st.write(f"**Roughage ({result['roughage_pct']}%)**: {result['roughage_kg']} kg")
            st.progress(result['roughage_pct'] / 100)
            st.caption("Hay, Grass, Pellets, Silage, Crop residues")
            
            st.write(f"**Concentrate ({result['concentrate_pct']}%)**: {result['concentrate_kg']} kg")
            st.progress(result['concentrate_pct'] / 100)
            st.caption("Grains, Dairy Meal, Protein Cakes, Minerals")
