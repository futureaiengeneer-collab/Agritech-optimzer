import streamlit as st
import datetime
from core.auth import require_auth
from core.data_store import get_herd, get_inventory

require_auth()

st.title("🏠 Dashboard")

hour = datetime.datetime.now().hour
greeting = "Morning" if hour < 12 else "Afternoon" if hour < 18 else "Evening"
st.subheader(f"Good {greeting}, {st.session_state.display_name}!")

herd = get_herd()
inv = get_inventory()

c1, c2, c3 = st.columns(3)
c1.metric("🐄 Total Animals", len(herd))
c2.metric("🌿 Supplies (kg)", inv["hay_kg"] + inv["silage_kg"])
c3.metric("💉 Vaccine Doses", inv["vaccines_doses"])

st.divider()

col1, col2 = st.columns([2, 1])

with col1:
    st.subheader("📋 Today's Checklist")
    
    if "checklist" not in st.session_state:
        st.session_state.checklist = [
            {"task": "Check water levels in the north pasture", "done": False},
            {"task": "Administer FMD vaccine to new calves", "done": False},
            {"task": "Review monthly fodder inventory", "done": False}
        ]
    
    for i, item in enumerate(st.session_state.checklist):
        st.session_state.checklist[i]["done"] = st.checkbox(item["task"], value=item["done"], key=f"chk_{i}")

with col2:
    st.info("💡 **Farming Tip**\n\nRotating your grazing pastures every 3 days can improve soil health and reduce parasite loads in your livestock.")
    
    st.subheader("📷 Farm Photo")
    photo = st.file_uploader("Upload a photo of your farm", type=["jpg", "png", "jpeg"])
    if photo:
        st.image(photo, use_column_width=True)
