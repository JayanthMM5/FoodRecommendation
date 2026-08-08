"""
Explanation builder — turns a scored recipe + patient clinical context
into a list of human-readable, evidence-backed "recommended because" reasons.
"""
import re
from typing import List, Dict, Any
from motor.motor_asyncio import AsyncIOMotorDatabase


def _nutrient_value(recipe: dict, nutrient_name: str):
    """Look up a nutrient value in the recipe row by fuzzy match on column name."""
    if not nutrient_name:
        return None
    if nutrient_name in recipe:
        return recipe.get(nutrient_name)
    base = re.sub(r'\s*(mg|mcg|g|IU|kcal)$', '', nutrient_name, flags=re.IGNORECASE).strip().lower()
    for key, val in recipe.items():
        if key and base and base in str(key).lower():
            return val
    return None


async def build_explanations(
    db: AsyncIOMotorDatabase,
    recipe: dict,
    patient_diseases: List[str],
    patient_medications: List[str],
) -> List[Dict[str, Any]]:
    """
    Returns a list of explanation objects for a single recipe.
    Each explanation: {icon, text, source, citation, severity}
    """
    explanations: List[Dict[str, Any]] = []

    # ---- 1. Disease-guideline matches ----
    for disease in patient_diseases:
        d_lower = disease.lower()
        # Fetch a handful of guidelines for this disease
        guidelines = await db.medical_knowledge_base.find(
            {"disease_lower": {"$regex": re.escape(d_lower)}}, {"_id": 0}
        ).to_list(20)

        for g in guidelines:
            nutrient = g.get("Nutrient") or ""
            recommendation = g.get("Recommendation") or ""
            intake = g.get("Recommended Daily Intake") or ""
            unit = g.get("Unit") or ""
            source = g.get("Source Organization") or ""
            guideline_name = g.get("Guideline Name") or ""
            year = g.get("Publication Year")

            recipe_val = _nutrient_value(recipe, nutrient)
            if recipe_val is None or not isinstance(recipe_val, (int, float)):
                continue

            # Match direction of the guideline
            rec_low = recommendation.lower() if recommendation else ""
            matches = False
            reason_prefix = ""

            if "decrease" in rec_low or "limit" in rec_low or "reduce" in rec_low:
                # Guideline says to reduce X, food must be low in X
                thresh = _parse_threshold(intake)
                if thresh is not None and recipe_val <= thresh:
                    matches = True
                    reason_prefix = f"Low {nutrient} ({recipe_val}{unit})"
                elif thresh is None and recipe_val < 10:  # heuristic low
                    matches = True
                    reason_prefix = f"Low {nutrient}"
            elif "increase" in rec_low or "consume" in rec_low or "ensure" in rec_low:
                thresh = _parse_threshold(intake)
                if recipe_val > 0:
                    matches = True
                    reason_prefix = f"Contains {nutrient} ({recipe_val}{unit})"

            if matches:
                citation_src = source
                if year:
                    try:
                        citation_src = f"{source} {int(year)}"
                    except (TypeError, ValueError):
                        pass
                explanations.append({
                    "icon": "check",
                    "text": f"{reason_prefix} — good for {disease}",
                    "source": citation_src,
                    "citation": guideline_name,
                    "severity": "info"
                })
                # Only surface the top guideline per disease-nutrient pair
                break

    # ---- 2. Medication compatibility ----
    ingredients_lower = [str(i).lower() for i in recipe.get('ingredients', [])]

    for med in patient_medications:
        med_lower = med.lower()
        interactions = await db.medication_food_interactions.find(
            {"medication_lower": {"$regex": re.escape(med_lower)}}, {"_id": 0}
        ).to_list(20)

        has_conflict = False
        conflict_food = None
        conflict_severity = None
        for inter in interactions:
            food_or_nut = str(inter.get("Food_or_Nutrient") or "").lower()
            if not food_or_nut:
                continue
            # Check if this recipe contains the interacting food/nutrient
            if any(food_or_nut in ing for ing in ingredients_lower):
                has_conflict = True
                conflict_food = inter.get("Food_or_Nutrient")
                conflict_severity = inter.get("Severity")
                break
            # Also check nutrient-based conflicts (e.g., high-sodium recipe vs a med that interacts with sodium)
            nutrient_val = _nutrient_value(recipe, food_or_nut)
            if nutrient_val and isinstance(nutrient_val, (int, float)) and nutrient_val > 50:
                has_conflict = True
                conflict_food = inter.get("Food_or_Nutrient")
                conflict_severity = inter.get("Severity")
                break

        if has_conflict:
            explanations.append({
                "icon": "alert",
                "text": f"May interact with {med}: {conflict_food}",
                "source": "Drug interaction database",
                "citation": "",
                "severity": (conflict_severity or "moderate").lower()
            })
        else:
            explanations.append({
                "icon": "check",
                "text": f"Compatible with {med}",
                "source": "",
                "citation": "",
                "severity": "info"
            })

    # ---- 3. Meal-fit summary ----
    calories = recipe.get('Calories kcal') or 0
    if 200 <= calories <= 500:
        explanations.append({
            "icon": "check",
            "text": f"Balanced portion ({int(calories)} kcal)",
            "source": "",
            "citation": "",
            "severity": "info"
        })

    fiber = recipe.get('Fiber g') or 0
    if fiber >= 5:
        explanations.append({
            "icon": "check",
            "text": f"High fiber ({fiber}g)",
            "source": "",
            "citation": "",
            "severity": "info"
        })

    protein = recipe.get('Protein g') or 0
    if protein >= 15:
        explanations.append({
            "icon": "check",
            "text": f"High protein ({protein}g)",
            "source": "",
            "citation": "",
            "severity": "info"
        })

    # Dedupe by text
    seen = set()
    deduped = []
    for e in explanations:
        if e['text'] in seen:
            continue
        seen.add(e['text'])
        deduped.append(e)

    return deduped[:8]  # cap at 8 lines to keep the card compact


def _parse_threshold(intake_str) -> float:
    """Parse things like '<2300', '25-38', '38', '<15%' to a numeric threshold."""
    if not intake_str:
        return None
    s = str(intake_str).strip()
    m = re.match(r'<\s*(\d+(?:\.\d+)?)', s)
    if m:
        return float(m.group(1))
    m = re.match(r'(\d+(?:\.\d+)?)\s*[-–]\s*(\d+(?:\.\d+)?)', s)
    if m:
        return float(m.group(2))  # upper bound
    m = re.match(r'(\d+(?:\.\d+)?)', s)
    if m:
        return float(m.group(1))
    return None
