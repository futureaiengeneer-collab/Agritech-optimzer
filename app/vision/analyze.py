"""Heuristic + optional Gemini vision for farm images (extends uploads without removing them)."""
from __future__ import annotations

import io
import os
from typing import Any, Dict, Tuple

from PIL import Image, ImageStat

from app.ai_engine.llm_client import chat_complete


def _basic_stats(img: Image.Image) -> Dict[str, float]:
    img = img.convert("RGB")
    st = ImageStat.Stat(img)
    r, g, b = st.mean[:3]
    extrema = st.extrema
    spread = sum(ex[1] - ex[0] for ex in extrema[:3]) / 3.0
    return {"mean_r": r, "mean_g": g, "mean_b": b, "texture_spread": spread}


def heuristic_farm_score(stats: Dict[str, float]) -> Tuple[str, float]:
    """Very lightweight proxy when no ML weights are bundled."""
    vigor = (stats["mean_g"] * 1.1 + stats["mean_b"] * 0.2) / max(stats["mean_r"], 1)
    stress = stats["texture_spread"]
    score = max(0.0, min(100.0, vigor * 8.0 - stress * 0.15))
    if score > 72:
        label = "Canopy / foliage signal looks strong for visible lighting conditions."
    elif score > 48:
        label = "Mixed signals: check for uneven growth, water stress, or shadowing in the photo."
    else:
        label = "Low greenness or high channel variance — consider closer leaf/soil sampling and lab tests."
    return label, round(score, 1)


def analyze_uploaded_image(file_bytes: bytes, filename: str) -> Dict[str, Any]:
    img = Image.open(io.BytesIO(file_bytes))
    stats = _basic_stats(img)
    heur_label, farm_score = heuristic_farm_score(stats)

    vision_text = ""
    if os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY"):
        try:
            import google.generativeai as genai

            genai.configure(api_key=os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY"))
            model = genai.GenerativeModel(os.getenv("GEMINI_VISION_MODEL", "gemini-2.0-flash"))
            prompt = (
                "You are an agronomist and livestock imaging assistant. Describe visible crop/livestock health, "
                "possible disease or pest signs, and actionable next steps. Be specific; if uncertain, say what to photograph next."
            )
            r = model.generate_content([prompt, img])
            vision_text = (r.text or "").strip()
        except Exception as exc:
            vision_text = f"(Vision model unavailable: {exc})"

    messages = [
        {
            "role": "system",
            "content": "You are an agricultural computer-vision analyst. Combine numeric hints with practical farm advice.",
        },
        {
            "role": "user",
            "content": f"Filename: {filename}. Color stats: {stats}. Heuristic: {heur_label} Farm condition score (0-100): {farm_score}. "
            f"Multimodal model notes: {vision_text or 'none'}. Produce a concise farmer-facing summary with bullet risks and next steps.",
        },
    ]
    narrative = chat_complete(messages, temperature=0.35)

    return {
        "stats": stats,
        "farm_condition_score": farm_score,
        "heuristic_summary": heur_label,
        "multimodal_notes": vision_text,
        "ai_summary": narrative,
    }
