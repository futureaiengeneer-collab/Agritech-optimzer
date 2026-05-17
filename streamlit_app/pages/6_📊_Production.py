import streamlit as st
import pandas as pd
import plotly.express as px
from core.auth import require_auth
from core.data_store import get_herd, get_production_records, add_production_record

require_auth()

st.title("📊 Production & Productivity Tracking")
st.write("Monitor milk, egg, meat, and weight gain production metrics.")

herd = get_herd()

if not herd:
    st.warning("You need to add animals to your herd before recording production.")
else:
    c1, c2, c3 = st.columns(3)
    
    with c1:
        with st.container(border=True):
            st.subheader("🥛 Milk")
            val = st.number_input("Liters per day", min_value=0.0, step=0.1, key="milk_val")
            animal = st.selectbox("Animal", herd, format_func=lambda x: x["name"], key="milk_animal")
            if st.button("Record Milk", type="primary", use_container_width=True):
                add_production_record(animal["id"], animal["name"], "milk", val, "L/day")
                st.success("Recorded!")
                
    with c2:
        with st.container(border=True):
            st.subheader("🥚 Eggs")
            val = st.number_input("Eggs per day", min_value=0, step=1, key="egg_val")
            animal = st.selectbox("Animal", herd, format_func=lambda x: x["name"], key="egg_animal")
            if st.button("Record Eggs", type="primary", use_container_width=True):
                add_production_record(animal["id"], animal["name"], "eggs", float(val), "eggs/day")
                st.success("Recorded!")
                
    with c3:
        with st.container(border=True):
            st.subheader("⚖️ Weight")
            val = st.number_input("Weight Gain (kg)", min_value=0.0, step=0.5, key="weight_val")
            animal = st.selectbox("Animal", herd, format_func=lambda x: x["name"], key="weight_animal")
            if st.button("Record Weight", type="primary", use_container_width=True):
                add_production_record(animal["id"], animal["name"], "weight", val, "kg")
                st.success("Recorded!")

st.divider()

st.subheader("📈 Production Summary")
records = get_production_records()

if not records:
    st.info("Add production records to see summary statistics.")
else:
    df = pd.DataFrame(records)
    df["recorded_at"] = pd.to_datetime(df["recorded_at"])
    
    # Show dataframe
    st.dataframe(df[["recorded_at", "animal_name", "type", "value", "unit"]].sort_values("recorded_at", ascending=False), use_container_width=True, hide_index=True)
    
    # Plot charts
    tabs = st.tabs(["Milk", "Eggs", "Weight"])
    
    with tabs[0]:
        milk_df = df[df["type"] == "milk"]
        if not milk_df.empty:
            fig = px.bar(milk_df, x="recorded_at", y="value", color="animal_name", title="Milk Production Over Time")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.write("No milk records yet.")
            
    with tabs[1]:
        egg_df = df[df["type"] == "eggs"]
        if not egg_df.empty:
            fig = px.bar(egg_df, x="recorded_at", y="value", color="animal_name", title="Egg Production Over Time")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.write("No egg records yet.")
            
    with tabs[2]:
        weight_df = df[df["type"] == "weight"]
        if not weight_df.empty:
            fig = px.line(weight_df, x="recorded_at", y="value", color="animal_name", markers=True, title="Weight Gain Over Time")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.write("No weight records yet.")
