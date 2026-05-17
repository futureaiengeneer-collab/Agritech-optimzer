import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

root_path = Path(__file__).parent.parent.parent
if str(root_path) not in sys.path:
    sys.path.append(str(root_path))

from app.utils.auth import require_auth

require_auth()

st.title("🗺️ Maps & analytics")
st.caption("Plotly visual intelligence — swap in your GPS polygons and soil grids.")

rng = np.random.default_rng(42)
df = pd.DataFrame(
    {
        "field": [f"Block {i}" for i in range(12)],
        "lat": rng.uniform(6.4, 6.55, 12),
        "lon": rng.uniform(3.2, 3.45, 12),
        "ndvi": rng.uniform(0.35, 0.85, 12),
        "soil_moisture": rng.uniform(22, 55, 12),
    }
)

c1, c2 = st.columns(2)
with c1:
    fig = px.scatter_geo(
        df,
        lat="lat",
        lon="lon",
        color="ndvi",
        size="soil_moisture",
        hover_name="field",
        projection="natural earth",
        scope="africa",
        title="Illustrative farm blocks (replace with your coordinates)",
    )
    st.plotly_chart(fig, use_container_width=True)

with c2:
    heat = px.imshow(
        rng.random((8, 10)),
        labels=dict(x="Soil column", y="Transect", color="Relative yield potential"),
        color_continuous_scale="Viridis",
        title="Heatmap — yield potential proxy",
    )
    st.plotly_chart(heat, use_container_width=True)

st.subheader("Regional benchmark (synthetic)")
st.plotly_chart(
    go.Bar(x=["Maize", "Rice", "Cassava", "Sorghum"], y=[3.1, 4.0, 18.5, 2.4], marker_color="#38bdf8"),
    use_container_width=True,
)
