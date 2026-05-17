"""Rule-based crop scoring + confidence (no external dataset required)."""
from __future__ import annotations

from typing import Dict, List, Tuple


CROPS: List[Dict] = [
    {"name": "Rice", "emoji": "🌾", "rain_min": 180, "humidity_min": 65, "ph": (5.5, 7.5), "temp": (22, 34)},
    {"name": "Maize (Corn)", "emoji": "🌽", "rain_min": 80, "humidity_min": 45, "ph": (5.8, 7.2), "temp": (18, 32)},
    {"name": "Cassava", "emoji": "🍠", "rain_min": 100, "humidity_min": 55, "ph": (5.0, 7.0), "temp": (22, 35)},
    {"name": "Sorghum", "emoji": "🌾", "rain_min": 50, "humidity_min": 35, "ph": (5.5, 8.0), "temp": (20, 38)},
    {"name": "Soybeans", "emoji": "🫘", "rain_min": 90, "humidity_min": 50, "ph": (6.0, 7.0), "temp": (20, 30)},
    {"name": "Wheat", "emoji": "🌾", "rain_min": 60, "humidity_min": 40, "ph": (6.0, 7.5), "temp": (12, 25)},
]


def score_crop(row: Dict, n: float, p: float, k: float, temperature: float, humidity: float, ph: float, rainfall: float) -> float:
    s = 0.0
    if rainfall >= row["rain_min"]:
        s += min(35, 15 + (rainfall - row["rain_min"]) * 0.08)
    else:
        s += max(0, 10 - (row["rain_min"] - rainfall) * 0.05)
    if humidity >= row["humidity_min"]:
        s += min(25, 10 + (humidity - row["humidity_min"]) * 0.2)
    else:
        s += max(0, 8 - (row["humidity_min"] - humidity) * 0.15)
    lo, hi = row["ph"]
    if lo <= ph <= hi:
        s += 20
    else:
        s += max(0, 12 - abs(ph - (lo + hi) / 2))
    t_lo, t_hi = row["temp"]
    if t_lo <= temperature <= t_hi:
        s += 15
    else:
        s += max(0, 8 - min(abs(temperature - t_lo), abs(temperature - t_hi)) * 0.5)
    # crude NPK balance: cereals like moderate N
    npk_index = (n + p + k) / 3.0
    s += min(15, npk_index * 0.08)
    return s


def recommend(n: float, p: float, k: float, temperature: float, humidity: float, ph: float, rainfall: float) -> Tuple[Dict, float, List[Tuple[str, float]]]:
    ranked = []
    for row in CROPS:
        ranked.append((row["name"], score_crop(row, n, p, k, temperature, humidity, ph, rainfall)))
    ranked.sort(key=lambda x: x[1], reverse=True)
    best_name, best_score = ranked[0]
    crop = next(c for c in CROPS if c["name"] == best_name)
    confidence = max(0.0, min(99.9, best_score * 0.85))
    return crop, confidence, ranked
