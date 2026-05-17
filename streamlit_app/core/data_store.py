import json
import os
from datetime import datetime
from core.logic import DATA_DIR

import streamlit as st

def _get_path(base_name):
    # Prefix the filename with the username to isolate data per user
    username = st.session_state.get("username", "guest")
    if not username:
        username = "guest"
    return os.path.join(DATA_DIR, f"{username}_{base_name}")

def _load(path, default):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError:
            pass
    return default

def _save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)

# ── HERD ──────────────────────────────────────────────────────────
def get_herd() -> list:
    return _load(_get_path("herd.json"), [])

def add_animal(name: str, species: str, weight_kg: float) -> dict:
    herd = get_herd()
    animal = {
        "id": f"animal_{int(datetime.now().timestamp()*1000)}",
        "name": name, "type": species, "weight_kg": weight_kg,
        "status": "Healthy", "added_at": datetime.now().isoformat(),
        "milk_production": 0, "egg_production": 0, "weight_gain": 0,
    }
    herd.append(animal)
    _save(_get_path("herd.json"), herd)
    return animal

def update_animal(animal_id: str, **kwargs):
    herd = get_herd()
    for a in herd:
        if a["id"] == animal_id:
            a.update(kwargs)
    _save(_get_path("herd.json"), herd)

def delete_animal(animal_id: str):
    herd = [a for a in get_herd() if a["id"] != animal_id]
    _save(_get_path("herd.json"), herd)

# ── INVENTORY ─────────────────────────────────────────────────────
DEFAULT_INVENTORY = {"hay_kg": 500, "silage_kg": 200, "vaccines_doses": 10}

def get_inventory() -> dict:
    return _load(_get_path("inventory.json"), DEFAULT_INVENTORY.copy())

def update_inventory(**kwargs):
    inv = get_inventory()
    inv.update(kwargs)
    _save(_get_path("inventory.json"), inv)

def deduct_feed(amount_kg: float) -> bool:
    inv = get_inventory()
    if inv["hay_kg"] < amount_kg:
        return False
    inv["hay_kg"] -= amount_kg
    _save(_get_path("inventory.json"), inv)
    return True

# ── FINANCE ───────────────────────────────────────────────────────
def get_transactions() -> list:
    return _load(_get_path("finance.json"), [])

def add_transaction(type_: str, category: str, amount: float, description: str):
    txns = get_transactions()
    txns.append({
        "id": f"txn_{int(datetime.now().timestamp()*1000)}",
        "type": type_, "category": category,
        "amount": amount, "description": description,
        "date": datetime.now().isoformat(),
    })
    _save(_get_path("finance.json"), txns)

# ── PRODUCTION ────────────────────────────────────────────────────
def get_production_records() -> list:
    return _load(_get_path("production.json"), [])

def add_production_record(animal_id: str, animal_name: str, type_: str, value: float, unit: str):
    records = get_production_records()
    records.append({
        "id": f"prod_{int(datetime.now().timestamp()*1000)}",
        "animal_id": animal_id, "animal_name": animal_name,
        "type": type_, "value": value, "unit": unit,
        "recorded_at": datetime.now().isoformat(),
    })
    _save(_get_path("production.json"), records)
