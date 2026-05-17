"""
MongoDB helpers for AgriTech OS (additive collections; safe if DB unavailable).
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.utils.db import db_instance


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _col(name: str):
    c = db_instance.get_collection(name)
    return c


def upsert_user_from_clerk(user: Dict[str, Any]) -> None:
    col = _col("users")
    if col is None:
        return
    clerk_id = user.get("clerk_user_id") or user.get("sub")
    if not clerk_id:
        return
    doc = {
        "clerk_user_id": clerk_id,
        "email": user.get("email"),
        "name": user.get("name"),
        "image_url": user.get("image_url", ""),
        "updated_at": _now_iso(),
        "last_login_at": _now_iso(),
    }
    existing = col.find_one({"clerk_user_id": clerk_id})
    if not existing:
        doc["created_at"] = _now_iso()
    col.update_one({"clerk_user_id": clerk_id}, {"$set": doc}, upsert=True)


def get_ai_memory_doc(user_key: str) -> Optional[Dict[str, Any]]:
    col = _col("ai_memory")
    if col is None:
        return None
    return col.find_one({"user_key": user_key})


def save_ai_memory_doc(user_key: str, profile: Dict[str, Any], messages: List[Dict[str, Any]]) -> None:
    col = _col("ai_memory")
    if col is None:
        return
    col.update_one(
        {"user_key": user_key},
        {
            "$set": {
                "user_key": user_key,
                "profile": profile,
                "messages": messages[-80:],
                "updated_at": _now_iso(),
            },
            "$setOnInsert": {"created_at": _now_iso()},
        },
        upsert=True,
    )


def append_research_session(user_key: str, entry: Dict[str, Any]) -> None:
    col = _col("research_sessions")
    if col is None:
        return
    entry = {**entry, "user_key": user_key, "created_at": _now_iso()}
    col.insert_one(entry)


def append_image_analysis(user_key: str, record: Dict[str, Any]) -> None:
    col = _col("image_analysis")
    if col is None:
        return
    record = {**record, "user_key": user_key, "created_at": _now_iso()}
    col.insert_one(record)


def upsert_farm_stub(user_key: str, farm: Dict[str, Any]) -> None:
    col = _col("farms")
    if col is None:
        return
    farm = {**farm, "user_key": user_key, "updated_at": _now_iso()}
    col.update_one({"user_key": user_key}, {"$set": farm, "$setOnInsert": {"created_at": _now_iso()}}, upsert=True)


def get_farm_profile(user_key: str) -> Dict[str, Any]:
    col = _col("farms")
    if col is None:
        return {}
    doc = col.find_one({"user_key": user_key})
    if not doc:
        return {}
    doc.pop("_id", None)
    return doc


def merge_user_profile(user_key: str, profile_updates: Dict[str, Any]) -> None:
    """Merge keys into ai_memory.profile (creates doc if missing)."""
    col = _col("ai_memory")
    if col is None:
        return
    doc = col.find_one({"user_key": user_key}) or {}
    prof = doc.get("profile") or {}
    prof.update({k: v for k, v in profile_updates.items() if v is not None and str(v).strip() != ""})
    msgs = doc.get("messages") or []
    save_ai_memory_doc(user_key, prof, msgs)


def append_chat_turn(user_key: str, user_text: str, assistant_text: str) -> None:
    doc = get_ai_memory_doc(user_key) or {}
    prof = doc.get("profile") or {}
    msgs = doc.get("messages") or []
    msgs.extend(
        [
            {"role": "user", "content": user_text},
            {"role": "assistant", "content": assistant_text},
        ]
    )
    save_ai_memory_doc(user_key, prof, msgs)
