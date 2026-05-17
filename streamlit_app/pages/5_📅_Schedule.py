import streamlit as st
import pandas as pd
from core.auth import require_auth
from core.logic import HEALTH_SCHEDULES, SPECIES_DATA

require_auth()

st.title("📅 Essential Health & Maintenance Schedule")
st.write("Follow this general guide to keep your diverse livestock healthy.")

tabs = st.tabs([SPECIES_DATA.get(k, {}).get("name", k.capitalize()) for k in HEALTH_SCHEDULES.keys()])

for idx, species_key in enumerate(HEALTH_SCHEDULES.keys()):
    with tabs[idx]:
        schedule = HEALTH_SCHEDULES[species_key]
        
        df = pd.DataFrame(schedule)
        
        # Color coding function for importance
        def color_importance(val):
            color = ''
            if val == 'Critical': color = 'color: #ef4444; font-weight: bold;' # red
            elif val == 'High': color = 'color: #f97316; font-weight: bold;' # orange
            elif val == 'Essential': color = 'color: #eab308; font-weight: bold;' # yellow
            elif val == 'Medium': color = 'color: #22c55e; font-weight: bold;' # green
            return color
            
        st.dataframe(
            df.style.map(color_importance, subset=['importance']),
            use_container_width=True,
            hide_index=True
        )

st.warning("⚠️ Disclaimer: This AI tool is for informational purposes only. Always consult a certified veterinarian for definitive medical advice.")
