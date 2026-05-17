import sys
import os

# Add the parent directory to sys.path to import from api
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from api.index import (
    SPECIES_DATA,
    DISEASES,
    HEALTH_SCHEDULES,
    ollama_chat,
    ollama_available,
    web_search,
    synthesize_with_sources,
    fallback_general_answer,
    fallback_research_answer,
    load_ai_memory,
    save_ai_memory,
    retrieve_relevant_memory,
    generate_farm_report_pptx,
    generate_farm_report_pdf,
    generate_farm_report_text,
    send_report_via_email,
    DATA_DIR,
    OLLAMA_MODEL,
    OLLAMA_DIAGNOSIS_MODEL,
)

def calculate_nutrition(species: str, weight_kg: float, life_stage: str) -> dict:
    species_key = species.lower()
    if species_key not in SPECIES_DATA:
        return {"error": f"Species '{species}' not found"}
    info = SPECIES_DATA[species_key]
    multiplier = info["dmi_multiplier"]
    stage = life_stage.lower()
    if stage == "growth":
        multiplier *= 1.2
    elif stage == "lactation (high yield)":
        multiplier *= 1.4
    elif stage == "lactation (low yield)":
        multiplier *= 1.15
    dmi = weight_kg * multiplier
    roughage_ratio = 0.7 if stage == "maintenance" else 0.6 if stage == "growth" else 0.5
    concentrate_ratio = 1.0 - roughage_ratio
    return {
        "species": info["name"],
        "weight_kg": weight_kg,
        "life_stage": life_stage,
        "daily_dmi_kg": round(dmi, 2),
        "roughage_pct": round(roughage_ratio * 100, 1),
        "roughage_kg": round(dmi * roughage_ratio, 2),
        "concentrate_pct": round(concentrate_ratio * 100, 1),
        "concentrate_kg": round(dmi * concentrate_ratio, 2),
    }

def diagnose_symptoms(symptoms: list, species: str = None) -> dict:
    symptoms_lower = [s.lower() for s in symptoms]
    matches = []
    for code, info in DISEASES.items():
        matching = [s for s in info["symptoms"] if s in symptoms_lower]
        if matching:
            pct = (len(matching) / len(info["symptoms"])) * 100
            matches.append({
                "disease_name": info["name"],
                "match_percentage": round(pct, 1),
                "severity": info["severity"],
                "treatment": info["treatment"],
                "matching_symptoms": matching,
            })
    matches.sort(key=lambda x: x["match_percentage"], reverse=True)
    return {"potential_diseases": matches[:3]}
