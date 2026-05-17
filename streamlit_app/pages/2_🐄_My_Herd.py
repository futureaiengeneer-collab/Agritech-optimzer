import streamlit as st
from core.auth import require_auth
from core.data_store import get_herd, add_animal, update_animal, delete_animal
from core.logic import SPECIES_DATA

require_auth()

st.title("🐄 My Digital Herd")

with st.expander("➕ Add New Animal"):
    with st.form("add_animal_form"):
        name = st.text_input("Name/ID", placeholder="e.g., Bessie")
        species = st.selectbox("Species", list(SPECIES_DATA.keys()), format_func=lambda x: SPECIES_DATA[x]["name"])
        weight = st.number_input("Weight (kg)", min_value=1.0, value=50.0)
        
        if st.form_submit_button("Save to Herd"):
            add_animal(name, species, weight)
            st.success(f"Added {name} to your herd!")
            st.rerun()

herd = get_herd()

if not herd:
    st.info("Your herd is currently empty. Add an animal to get started!")
else:
    # Render herd in a grid
    cols = st.columns(3)
    for i, animal in enumerate(herd):
        col = cols[i % 3]
        with col:
            with st.container(border=True):
                st.subheader(animal["name"])
                species_name = SPECIES_DATA.get(animal["type"].lower(), {}).get("name", animal["type"])
                st.caption(f"Species: {species_name}")
                st.write(f"**Weight:** {animal['weight_kg']} kg")
                
                status = st.selectbox(
                    "Status", 
                    ["Healthy", "Sick", "Quarantine"], 
                    index=["Healthy", "Sick", "Quarantine"].index(animal["status"]) if animal["status"] in ["Healthy", "Sick", "Quarantine"] else 0,
                    key=f"status_{animal['id']}"
                )
                if status != animal["status"]:
                    update_animal(animal["id"], status=status)
                    st.rerun()
                
                if st.button("🗑️ Delete", key=f"del_{animal['id']}", type="secondary"):
                    delete_animal(animal["id"])
                    st.rerun()
