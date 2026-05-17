import streamlit as st
import plotly.express as px
import pandas as pd
import numpy as np
# Add project root to sys.path
import sys
from pathlib import Path
root_path = Path(__file__).parent.parent.parent
if str(root_path) not in sys.path:
    sys.path.append(str(root_path))

from app.utils.auth import require_auth

require_auth()

st.title("📊 Farm Analytics Dashboard")
st.markdown("Real-time insights and monitoring for your agricultural operations.")

# Mock Data for Charts
dates = pd.date_range(start="2023-01-01", periods=12, freq="ME")
yield_data = pd.DataFrame({
    "Date": dates,
    "Wheat (Tons)": np.random.normal(loc=5.5, scale=0.5, size=12),
    "Corn (Tons)": np.random.normal(loc=8.2, scale=0.8, size=12)
})

weather_data = pd.DataFrame({
    "Date": dates,
    "Rainfall (mm)": np.random.uniform(20, 150, size=12),
    "Avg Temp (°C)": np.random.uniform(15, 35, size=12)
})

# KPI Cards
col1, col2, col3, col4 = st.columns(4)
with col1:
    st.metric("Total Yield Forecast", "14.2k Tons", "+5.2%")
with col2:
    st.metric("Avg Soil Health", "84/100", "+2 pts")
with col3:
    st.metric("Water Usage", "45M Liters", "-12%")
with col4:
    st.metric("Estimated Revenue", "$1.2M", "+8.4%")

st.markdown("---")

# Charts Section
col1, col2 = st.columns(2)

with col1:
    st.subheader("Yield Trends")
    fig_yield = px.line(yield_data, x="Date", y=["Wheat (Tons)", "Corn (Tons)"], 
                        template="plotly_dark", color_discrete_sequence=["#3b82f6", "#10b981"])
    fig_yield.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig_yield, use_container_width=True)

with col2:
    st.subheader("Weather Patterns")
    fig_weather = px.bar(weather_data, x="Date", y="Rainfall (mm)", 
                         template="plotly_dark", color_discrete_sequence=["#6366f1"])
    fig_weather.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig_weather, use_container_width=True)

# Activity Feed
st.subheader("Recent Activities & Alerts")
with st.container():
    st.info("💧 Irrigation system started in Sector A based on soil moisture levels.")
    st.warning("🐛 Pest warning: High probability of Aphids detected in Corn fields due to humidity.")
    st.success("✅ Harvesting completed for Wheat Field 3. Total yield: 120 Tons.")
