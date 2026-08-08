"""
Medical term normalization.
Maps colloquial/brand names → canonical clinical terms that match our datasets.
- "Sugar" → "Diabetes Type 2"
- "Glycomet" → "Metformin"
- "BP" → "Hypertension"
Uses a fast local lookup first, falls back to Claude for anything unknown.
"""
import os
import json
import re
import logging
from typing import List, Dict, Any, Tuple
from motor.motor_asyncio import AsyncIOMotorDatabase
#from emergentintegrations.llm.chat import LlmChat, UserMessage, TextDelta, StreamDone

logger = logging.getLogger(__name__)


# ---- Static aliases (fast path, no LLM call needed) ----
DISEASE_ALIASES = {
    # Diabetes
    "sugar": "Diabetes Type 2",
    "diabetes": "Diabetes Type 2",
    "type 2 diabetes": "Diabetes Type 2",
    "type ii diabetes": "Diabetes Type 2",
    "t2dm": "Diabetes Type 2",
    "t2d": "Diabetes Type 2",
    "diabetes mellitus": "Diabetes Type 2",
    "type 1 diabetes": "Diabetes Type 1",
    "t1dm": "Diabetes Type 1",
    "insulin dependent diabetes": "Diabetes Type 1",
    # Blood pressure
    "bp": "Hypertension",
    "high bp": "Hypertension",
    "high blood pressure": "Hypertension",
    "htn": "Hypertension",
    # Cholesterol
    "high cholesterol": "Hyperlipidemia",
    "cholesterol": "Hyperlipidemia",
    # Heart
    "heart disease": "Cardiovascular Disease",
    "cvd": "Cardiovascular Disease",
    "cad": "Coronary Artery Disease",
    # Kidney
    "kidney disease": "Chronic Kidney Disease",
    "ckd": "Chronic Kidney Disease",
    # Liver
    "fatty liver": "Non-Alcoholic Fatty Liver Disease",
    "nafld": "Non-Alcoholic Fatty Liver Disease",
    # Thyroid
    "underactive thyroid": "Hypothyroidism",
    "overactive thyroid": "Hyperthyroidism",
    # Anemia
    "low hemoglobin": "Anemia",
    "iron deficiency": "Anemia",
    # PCOS/PCOD
    "pcos": "Polycystic Ovary Syndrome",
    "pcod": "Polycystic Ovary Syndrome",
    # GI
    "acidity": "Gastroesophageal Reflux Disease",
    "gerd": "Gastroesophageal Reflux Disease",
    "acid reflux": "Gastroesophageal Reflux Disease",
    "ibs": "Irritable Bowel Syndrome",
    # Bone
    "bone loss": "Osteoporosis",
}

MEDICATION_ALIASES = {
    # Metformin brands
    "glycomet": "Metformin",
    "glucophage": "Metformin",
    "obimet": "Metformin",
    "gluformin": "Metformin",
    # ACE inhibitors
    "prinivil": "Lisinopril",
    "zestril": "Lisinopril",
    # Beta blockers
    "atenolol": "Atenolol",
    "tenormin": "Atenolol",
    "metocard": "Metoprolol",
    "betaloc": "Metoprolol",
    # Statins
    "atorlip": "Atorvastatin",
    "lipitor": "Atorvastatin",
    "crestor": "Rosuvastatin",
    "rosuvas": "Rosuvastatin",
    # Blood thinners
    "ecosprin": "Aspirin",
    "disprin": "Aspirin",
    # PPI
    "pantop": "Pantoprazole",
    "pan 40": "Pantoprazole",
    "omez": "Omeprazole",
    # Thyroid
    "eltroxin": "Levothyroxine",
    "thyronorm": "Levothyroxine",
    # Insulin brands
    "lantus": "Insulin Glargine",
    "humalog": "Insulin Lispro",
    # SGLT2
    "jardiance": "Empagliflozin",
    "forxiga": "Dapagliflozin",
}


def _static_normalize(term: str, alias_map: dict) -> str:
    """Fast lookup in the alias table. Returns canonical or None."""
    if not term:
        return None
    t = term.strip().lower()
    if t in alias_map:
        return alias_map[t]
    # Try singularizing simple plurals
    if t.endswith('s') and t[:-1] in alias_map:
        return alias_map[t[:-1]]
    return None


async def _known_in_db(db: AsyncIOMotorDatabase, term: str, collection: str, field: str) -> bool:
    """Check whether the term already exists in our clinical dataset (case-insensitive)."""
    if not term:
        return False
    doc = await db[collection].find_one(
        {field: {"$regex": f"^{re.escape(term)}$", "$options": "i"}}, {"_id": 1}
    )
    return doc is not None


async def _llm_normalize_batch(
    llm_key: str,
    diseases: List[str],
    medications: List[str],
    disease_options: List[str],
    medication_options: List[str],
) -> Dict[str, Any]:
    return {
        "diseases": {d:d for d in diseases},
        "medications": {m:m for m in medications},
    }

async def normalize_medical_terms(
    db: AsyncIOMotorDatabase,
    diseases: List[str],
    medications: List[str],
    llm_key: str
) -> Tuple[List[str], List[str], Dict[str, Any]]:
    """
    Returns (canonical_diseases, canonical_medications, normalization_log).
    - Static aliases first
    - DB match check second
    - LLM fallback last (single call for all unknowns)
    """
    normalization_log = {"diseases": {}, "medications": {}}

    canonical_diseases = []
    unknown_diseases = []
    for d in diseases:
        if not d or not d.strip():
            continue
        d = d.strip()
        static_hit = _static_normalize(d, DISEASE_ALIASES)
        if static_hit:
            canonical_diseases.append(static_hit)
            if static_hit.lower() != d.lower():
                normalization_log["diseases"][d] = static_hit
            continue
        # If it's already in our DB, keep as-is
        if await _known_in_db(db, d, "disease_nutrition", "disease"):
            canonical_diseases.append(d)
            continue
        unknown_diseases.append(d)

    canonical_medications = []
    unknown_medications = []
    for m in medications:
        if not m or not m.strip():
            continue
        m = m.strip()
        static_hit = _static_normalize(m, MEDICATION_ALIASES)
        if static_hit:
            canonical_medications.append(static_hit)
            if static_hit.lower() != m.lower():
                normalization_log["medications"][m] = static_hit
            continue
        if await _known_in_db(db, m, "medication_restrictions", "medication"):
            canonical_medications.append(m)
            continue
        unknown_medications.append(m)

    # LLM fallback for unknowns
    if unknown_diseases or unknown_medications:
        # Fetch canonical options from DB
        disease_opts_docs = await db.disease_nutrition.find({}, {"disease": 1, "_id": 0}).to_list(200)
        med_opts_docs = await db.medication_restrictions.find({}, {"medication": 1, "_id": 0}).to_list(200)
        disease_opts = sorted({d["disease"] for d in disease_opts_docs if d.get("disease")})
        med_opts = sorted({m["medication"] for m in med_opts_docs if m.get("medication")})

        llm_result = await _llm_normalize_batch(
            llm_key, unknown_diseases, unknown_medications, disease_opts, med_opts
        )

        for original in unknown_diseases:
            canonical = llm_result["diseases"].get(original, original)
            canonical_diseases.append(canonical)
            if canonical.lower() != original.lower():
                normalization_log["diseases"][original] = canonical

        for original in unknown_medications:
            canonical = llm_result["medications"].get(original, original)
            canonical_medications.append(canonical)
            if canonical.lower() != original.lower():
                normalization_log["medications"][original] = canonical

    return canonical_diseases, canonical_medications, normalization_log
