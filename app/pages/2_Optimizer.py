import io
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

root_path = Path(__file__).parent.parent.parent
if str(root_path) not in sys.path:
    sys.path.append(str(root_path))

from app.ai_engine.llm_client import chat_complete
from app.recommendations.crop_engine import recommend
from app.services import mongo_store
from app.utils.auth import require_auth, session_user_key
from app.vision.analyze import analyze_uploaded_image

require_auth()

st.title("🎯 AgriTech Optimizer")
st.markdown("Crop intelligence, soil reasoning, yield outlook, and farm vision — extended with AI and MongoDB logging.")

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(
    [
        "Crop recommendation",
        "Soil analysis",
        "Yield & fertilizer",
        "Farm vision",
        "Irrigation & weather",
        "Profit & calendar",
    ]
)

with tab1:
    st.subheader("Smart crop recommendation")
    st.caption("Rule-based scoring plus LLM narrative grounded in your NPK and climate inputs.")
    with st.form("crop_form"):
        c1, c2 = st.columns(2)
        with c1:
            n = st.number_input("Nitrogen (N)", min_value=0, max_value=140, value=90)
            p = st.number_input("Phosphorus (P)", min_value=0, max_value=145, value=42)
            k = st.number_input("Potassium (K)", min_value=0, max_value=205, value=43)
            temperature = st.number_input("Temperature (°C)", value=20.8)
        with c2:
            humidity = st.number_input("Humidity (%)", value=82.0)
            ph = st.number_input("pH level", value=6.5)
            rainfall = st.number_input("Rainfall (mm / season)", value=202.9)
        go = st.form_submit_button("Get recommendation", use_container_width=True)

    if go:
        crop, confidence, ranked = recommend(n, p, k, temperature, humidity, ph, rainfall)
        st.success(f"**Top match:** {crop['emoji']} {crop['name']} — confidence index **{confidence:.1f}**")
        st.bar_chart(pd.DataFrame(ranked, columns=["crop", "score"]).set_index("crop"))
        with st.spinner("Generating agronomic reasoning…"):
            ranked_txt = ", ".join(f"{a} ({b:.1f})" for a, b in ranked[:4])
            narrative = chat_complete(
                [
                    {
                        "role": "system",
                        "content": "You are a senior agronomist. Explain soil-crop-climate fit with concrete mechanisms (water holding, nutrient demand, heat risk).",
                    },
                    {
                        "role": "user",
                        "content": (
                            f"N={n}, P={p}, K={k}, pH={ph}, temp={temperature}°C, RH={humidity}%, rainfall={rainfall}mm. "
                            f"Engine ranks: {ranked_txt}. Primary: {crop['name']}. Write 2 short paragraphs for a farmer."
                        ),
                    },
                ],
                temperature=0.4,
            )
        st.markdown(narrative)

with tab2:
    st.subheader("Soil analysis")
    st.file_uploader("Upload soil lab results (CSV or PDF)", type=["csv", "pdf"], key="soil_up")
    notes = st.text_area("Field observations", placeholder="Texture, compaction, rooting depth, salinity signs…")
    if st.button("Analyze soil with AI", type="primary"):
        with st.spinner("Reasoning over your notes…"):
            out = chat_complete(
                [
                    {
                        "role": "system",
                        "content": "You are a soil scientist. Translate farmer notes into CEC/texture implications, likely bottlenecks, and next tests.",
                    },
                    {"role": "user", "content": notes or "No notes provided — give a soil health checklist for mixed farms."},
                ],
                temperature=0.35,
            )
        st.markdown(out)

with tab3:
    st.subheader("Yield outlook & fertilizer optimization")
    crop = st.selectbox("Crop", ["Wheat", "Corn", "Rice", "Soybeans", "Cassava"])
    rain = st.slider("Expected rainfall (mm)", 0, 500, 150)
    fert = st.slider("Fertilizer usage (kg/ha)", 0, 300, 100)
    if st.button("Predict & optimize", type="primary"):
        base_yield = 2.8 + (rain / 500) * 4.0 + (fert / 300) * 2.2 + np.random.uniform(-0.15, 0.15)
        st.metric("Heuristic yield band (t/ha)", f"{base_yield:.2f}", help="Illustrative — calibrate with local trials.")
        adv = chat_complete(
            [
                {
                    "role": "system",
                    "content": "You are a precision-ag advisor. Tie fertilizer splits to growth stages and leaching risk.",
                },
                {
                    "role": "user",
                    "content": f"Crop {crop}, rainfall {rain}mm, NPK application {fert} kg/ha. Give split application and micronutrient watchouts.",
                },
            ],
            temperature=0.35,
        )
        st.markdown(adv)

with tab4:
    st.subheader("Farm vision & plant health")
    st.markdown("Upload a picture of your farm, soil, or a plant leaf to get an instant AI analysis.")
    uploaded_image = st.file_uploader("Upload farm picture (JPG/PNG)", type=["jpg", "png", "jpeg"])
    if uploaded_image is not None:
        st.image(uploaded_image, caption="Uploaded farm image", use_container_width=True)
        if st.button("Analyze image with AI", type="primary"):
            data = uploaded_image.read()
            with st.spinner("Running CV + agronomy model…"):
                result = analyze_uploaded_image(data, uploaded_image.name)
            st.metric("Farm condition score", result["farm_condition_score"])
            st.markdown(result["ai_summary"])
            mongo_store.append_image_analysis(
                session_user_key(),
                {"filename": uploaded_image.name, "score": result["farm_condition_score"], "summary": result["ai_summary"]},
            )

with tab5:
    st.subheader("Irrigation & weather planning")
    et0 = st.number_input("Reference ET₀ (mm/day)", value=4.2)
    rain7 = st.number_input("Expected rain next 7 days (mm total)", value=25.0)
    soil_aw = st.selectbox("Soil available water profile", ["Loamy (balanced)", "Clayey (high AW)", "Sandy (low AW)"])
    if st.button("Irrigation recommendation", type="primary"):
        st.markdown(
            chat_complete(
                [
                    {"role": "system", "content": "You are an irrigation planner. Output a 7-day plan with scheduling logic."},
                    {
                        "role": "user",
                        "content": f"ET0={et0} mm/d, rain7={rain7} mm, soil={soil_aw}. Provide deficit irrigation guidance.",
                    },
                ],
                temperature=0.3,
            )
        )

with tab6:
    st.subheader("Profitability & planting calendar")
    area_ha = st.number_input("Area (ha)", value=10.0)
    price = st.number_input("Expected farm-gate price (USD / ton)", value=220.0)
    cost = st.number_input("Operating cost (USD / ha)", value=480.0)
    if st.button("Simulate margin", type="primary"):
        assumed_yield = 3.4
        revenue = area_ha * assumed_yield * price
        spend = area_ha * cost
        st.metric("Illustrative margin (USD)", f"{revenue - spend:,.0f}")
        st.plotly_chart(
            px.bar(
                pd.DataFrame({"item": ["Revenue", "Costs"], "USD": [revenue, spend]}),
                x="item",
                y="USD",
                color="item",
                template="plotly_dark",
            ),
            use_container_width=True,
        )
        st.markdown(
            chat_complete(
                [
                    {"role": "system", "content": "You are an ag economist. Discuss price risk and timing for sales."},
                    {
                        "role": "user",
                        "content": f"Area {area_ha} ha, price {price}, cost {cost}, illustrative yield {assumed_yield} t/ha. Give risk bullets.",
                    },
                ],
                temperature=0.35,
            )
        )
