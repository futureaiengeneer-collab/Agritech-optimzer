"""Build personalized context blocks for LLM prompts from Mongo + session."""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List

from app.services import mongo_store

MEMORY_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "data", "ai_memory.json")


def _file_memory(user_key: str) -> List[Dict[str, Any]]:
    if not os.path.exists(MEMORY_FILE):
        return []
    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get(user_key, [])[-12:]
    except Exception:
        return []


def build_memory_context_block(user_key: str) -> str:
    parts: List[str] = []
    doc = mongo_store.get_ai_memory_doc(user_key)
    if doc and doc.get("profile"):
        p = doc["profile"]
        lines = [
            f"- Display name: {p.get('display_name', 'unknown')}",
            f"- Farm type: {p.get('farm_type', 'unknown')}",
            f"- Soil: {p.get('soil_type', 'unknown')}",
            f"- Crops: {p.get('crops', 'unknown')}",
            f"- Livestock: {p.get('livestock', 'unknown')}",
            f"- Region / climate notes: {p.get('region', 'unknown')}",
        ]
        parts.append("User farm profile (from memory DB):\n" + "\n".join(lines))
    msgs = (doc or {}).get("messages") or _file_memory(user_key)
    if msgs:
        tail = msgs[-6:]
        conv = []
        for m in tail:
            role = m.get("role", "")
            content = (m.get("content") or "")[:400]
            conv.append(f"{role}: {content}")
        parts.append("Recent conversation snippets:\n" + "\n".join(conv))
    if not parts:
        return ""
    return "\n\n".join(parts) + "\n\nUse the above when relevant. Do not invent field data the user never provided."
