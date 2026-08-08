"""
Real Recommendation & Knowledge Engines using ingested clinical datasets.
"""
import os
from typing import List, Dict, Any, Optional
from motor.motor_asyncio import AsyncIOMotorDatabase
import logging
import re
import json
# from emergentintegrations.llm.chat import LlmChat, UserMessage, TextDelta, StreamDone

logger = logging.getLogger(__name__)


# ============================================================
# KNOWLEDGE ENGINE - Uses real clinical guidelines
# ============================================================

async def get_disease_nutrient_effects(db: AsyncIOMotorDatabase, diseases: List[str]) -> Dict[str, List[str]]:
    """Returns nutrients to increase/decrease for each disease from disease_nutrition dataset"""
    increase, decrease = set(), set()
    for disease in diseases:
        # Case-insensitive partial match
        docs = await db.disease_nutrition.find(
            {"disease_lower": {"$regex": re.escape(disease.lower())}}, {"_id": 0}
        ).to_list(20)
        for doc in docs:
            increase.update(doc.get('increase_nutrients', []))
            decrease.update(doc.get('decrease_nutrients', []))
    return {"increase": list(increase), "decrease": list(decrease)}


async def get_medication_restrictions(db: AsyncIOMotorDatabase, medications: List[str]) -> Dict[str, Any]:
    """Aggregate medication restrictions, interactions and nutrient effects"""
    restricted_nutrients = set()
    interactions = []
    nutrient_effects = []

    for med in medications:
        med_lower = med.lower()
        # Restrictions
        restrictions = await db.medication_restrictions.find(
            {"medication_lower": {"$regex": re.escape(med_lower)}}, {"_id": 0}
        ).to_list(10)
        for r in restrictions:
            restricted_nutrients.update(r.get('restricted_nutrients', []))

        # Food interactions
        food_ints = await db.medication_food_interactions.find(
            {"medication_lower": {"$regex": re.escape(med_lower)}}, {"_id": 0}
        ).to_list(20)
        for fi in food_ints:
            interactions.append({
                "medication": fi.get("Medication"),
                "food_or_nutrient": fi.get("Food_or_Nutrient"),
                "interaction_type": fi.get("Interaction_Type"),
                "severity": fi.get("Severity"),
                "recommendation": fi.get("Clinical_Recommendation")
            })

        # Nutrient effects
        nut_effects = await db.medication_nutrient_effects.find(
            {"medication_lower": {"$regex": re.escape(med_lower)}}, {"_id": 0}
        ).to_list(20)
        for ne in nut_effects:
            nutrient_effects.append({
                "medication": ne.get("Medication"),
                "nutrient": ne.get("Nutrient Affected"),
                "effect": ne.get("Effect Type"),
                "recommendation": ne.get("Clinical Recommendation")
            })

    return {
        "restricted_nutrients": list(restricted_nutrients),
        "food_interactions": interactions,
        "nutrient_effects": nutrient_effects
    }


async def get_clinical_guidelines(db: AsyncIOMotorDatabase, diseases: List[str]) -> List[Dict[str, Any]]:
    """Fetch evidence-based clinical guidelines from medical_knowledge_base"""
    guidelines = []
    for disease in diseases:
        docs = await db.medical_knowledge_base.find(
            {"disease_lower": {"$regex": re.escape(disease.lower())}}, {"_id": 0}
        ).to_list(50)
        guidelines.extend(docs)
    return guidelines


async def run_knowledge_engine(
    db: AsyncIOMotorDatabase,
    patient_data: dict,
    bmi: float,
    llm_key: str
) -> Dict[str, Any]:
    """Temporary Knowledge Engine while migrating away from Emergent SDK."""
    diseases=patient_data.get("diseases",[])
    medications=patient_data.get("medications",[])
    disease_effects=await get_disease_nutrient_effects(db,diseases)
    med_data=await get_medication_restrictions(db,medications)
    guidelines=await get_clinical_guidelines(db,diseases)
    base_cal=25*patient_data.get("weight",70)
    activity={"Sedentary":1.2,"Light":1.375,"Moderate":1.55,"Active":1.725,"Very Active":1.9}
    calories=base_cal*activity.get(patient_data.get("activity_level"),1.55)
    if patient_data.get("health_goal")=="Weight Loss":
        calories-=500
    elif patient_data.get("health_goal")=="Weight Gain":
        calories+=500
    return {
        "daily_calories":round(calories),
        "protein_g":round(patient_data.get("weight",70)*1.2),
        "fiber_g":28,
        "fat_g":round(calories*0.25/9),
        "carbs_g":round(calories*0.5/4),
        "micronutrients":{"iron_mg":18,"calcium_mg":1000,"vitamin_d_mcg":15,"vitamin_b12_mcg":2.4,"sodium_mg":2000,"potassium_mg":3500,"magnesium_mg":400,"zinc_mg":11,"vitamin_c_mg":90},
        "medication_effects":[f"{m}: consult healthcare provider" for m in medications[:3]],
        "restrictions":disease_effects["decrease"][:5],
        "priority_nutrients":disease_effects["increase"][:5],
        "clinical_rationale":"Temporary rule-based recommendation.",
        "_source_data":{"disease_effects":disease_effects,"medication_data":med_data,"guidelines_used":len(guidelines)}
    }

# ============================================================
# RECOMMENDATION ENGINE - Uses real recipe data
# ============================================================

def normalize_diet_type(patient_diet: str) -> List[str]:
    """Map patient diet preference to allowed dataset diet types"""
    if not patient_diet:
        return ["Veg", "NonVeg"]
    d = patient_diet.lower()
    if 'non' in d or 'omni' in d or 'pesc' in d:
        return ["Veg", "NonVeg"]
    return ["Veg"]  # Vegetarian/Vegan


def score_recipe(
    recipe: dict,
    remaining: Dict[str, float],
    increase_nutrients: List[str],
    decrease_nutrients: List[str],
    restricted_nutrients: List[str],
    allergies: List[str],
    cuisine_prefs: List[str]
) -> tuple:
    """
    Multi-factor scoring:
    - Clinical Match (50%): favors 'increase' nutrients, penalizes 'decrease' & 'restricted'
    - Nutrition Fit (20%): matches remaining daily needs
    - Preference Match (15%): cuisine preference bonus
    - Diversity Placeholder (10%): handled by exclude_foods
    - Availability (5%): assumed always available
    """
    reasons = []
    penalty_reasons = []

    # -------- Allergy filter (hard filter) --------
    ingredients_lower = [str(i).lower() for i in recipe.get('ingredients', [])]
    for allergen in allergies:
        if any(allergen.lower() in ing for ing in ingredients_lower):
            return -1000, [f"Contains allergen: {allergen}"], []  # exclude

    # -------- Clinical Match (50 pts max) --------
    clinical = 0
    max_clinical = 50

    def nutrient_col(nutrient_name):
        """Map nutrient name like 'Protein g' to recipe column"""
        # Try exact match first
        if nutrient_name in recipe:
            return recipe.get(nutrient_name)
        # Try without unit
        base = re.sub(r'\s*(mg|mcg|g|IU|kcal)$', '', nutrient_name, flags=re.IGNORECASE).strip()
        for key in recipe.keys():
            if key and base.lower() in str(key).lower():
                return recipe.get(key)
        return None

    # Reward foods rich in "increase" nutrients
    inc_matches = 0
    for nut in increase_nutrients:
        val = nutrient_col(nut)
        if val is not None and isinstance(val, (int, float)) and val > 0:
            inc_matches += 1
            if inc_matches <= 3:  # Only cite top 3 matches
                reasons.append(f"Rich in {nut}")
    clinical += min(inc_matches * 5, 30)

    # Penalize foods high in "decrease" nutrients
    dec_penalties = 0
    for nut in decrease_nutrients:
        val = nutrient_col(nut)
        if val is not None and isinstance(val, (int, float)) and val > 0:
            # Only penalize if high relative to recipe
            base = re.sub(r'\s*(mg|mcg|g|IU|kcal)$', '', nut, flags=re.IGNORECASE).strip().lower()
            if 'sugar' in base and val > 15:
                dec_penalties += 1
                penalty_reasons.append(f"High {nut}")
            elif 'sodium' in base and val > 500:
                dec_penalties += 1
                penalty_reasons.append(f"High {nut}")
            elif 'fat' in base and val > 20:
                dec_penalties += 1
                penalty_reasons.append(f"High {nut}")
    clinical -= min(dec_penalties * 8, 20)

    # Penalize restricted nutrients (from medications)
    for nut in restricted_nutrients:
        val = nutrient_col(nut)
        if val is not None and isinstance(val, (int, float)) and val > 5:
            clinical -= 5
            penalty_reasons.append(f"Contains restricted: {nut}")

    clinical = max(0, min(clinical, max_clinical))

    # -------- Nutrition Fit (20 pts max) --------
    fit = 0
    calories = recipe.get('Calories kcal') or 0
    if remaining.get('calories', 0) > 0:
        target_calories = remaining['calories'] / max(1, remaining.get('meals_remaining', 3))
        if calories > 0 and 0.5 <= (calories / target_calories) <= 1.5:
            fit += 10
    protein = recipe.get('Protein g') or 0
    if remaining.get('protein_g', 0) > 0 and protein > 5:
        fit += 5
    fiber = recipe.get('Fiber g') or 0
    if remaining.get('fiber_g', 0) > 0 and fiber > 2:
        fit += 5

    # -------- Preference Match (15 pts max) --------
    pref = 0
    cuisine = recipe.get('Cuisine') or ''
    if cuisine_prefs and any(cp.lower() in cuisine.lower() or cuisine.lower() in cp.lower() for cp in cuisine_prefs):
        pref += 10
        reasons.append(f"Matches your {cuisine} cuisine preference")
    if cuisine:
        pref += 5  # Any cuisine info earns some points

    # -------- Availability + Diversity (15 pts base) --------
    availability = 15

    total = clinical + fit + pref + availability
    return round(total, 2), reasons[:5], penalty_reasons[:3]


async def recommend_meals(
    db: AsyncIOMotorDatabase,
    patient_id: str,
    meal_type: str,
    exclude_food_names: List[str] = None,
    limit: int = 5
) -> Dict[str, Any]:
    """
    PHASE 4: Daily Recommendation Engine
    Uses real recipe data + patient's stored nutrition profile.
    """
    exclude_food_names = exclude_food_names or []

    patient = await db.patients.find_one({"patient_id": patient_id}, {"_id": 0})
    if not patient:
        return {"error": "Patient not found", "recommendations": []}

    profile = await db.nutrition_profiles.find_one({"patient_id": patient_id}, {"_id": 0})
    if not profile:
        return {"error": "Nutrition profile not found", "recommendations": []}

    from datetime import datetime, timezone
    today = datetime.now(timezone.utc).date().isoformat()

    consumed_docs = await db.meal_history.find(
        {"patient_id": patient_id, "date": today}, {"_id": 0}
    ).to_list(100)

    consumed = {
        "calories": sum(m.get("calories", 0) for m in consumed_docs),
        "protein_g": sum(m.get("protein_g", 0) for m in consumed_docs),
        "fiber_g": sum(m.get("fiber_g", 0) for m in consumed_docs),
        "fat_g": sum(m.get("fat_g", 0) for m in consumed_docs),
        "carbs_g": sum(m.get("carbs_g", 0) for m in consumed_docs),
    }
    remaining = {
        "calories": max(0, profile.get('daily_calories', 2000) - consumed['calories']),
        "protein_g": max(0, profile.get('protein_g', 50) - consumed['protein_g']),
        "fiber_g": max(0, profile.get('fiber_g', 25) - consumed['fiber_g']),
        "fat_g": max(0, profile.get('fat_g', 65) - consumed['fat_g']),
        "carbs_g": max(0, profile.get('carbs_g', 275) - consumed['carbs_g']),
        "meals_remaining": max(1, 3 - len(consumed_docs))
    }

    # Query real recipes
    allowed_diet = normalize_diet_type(patient.get('diet_type'))
    query = {
        "meal_type": {"$regex": f"^{re.escape(meal_type)}$", "$options": "i"},
        "diet_type": {"$in": allowed_diet},
        "recipe_name": {"$nin": exclude_food_names}
    }
    candidates = await db.recipes.find(query, {"_id": 0}).to_list(500)

    # Get patient's clinical context
    disease_effects = await get_disease_nutrient_effects(db, patient.get('diseases', []))
    med_data = await get_medication_restrictions(db, patient.get('medications', []))

    # Score each candidate
    scored = []
    for recipe in candidates:
        score, reasons, penalties = score_recipe(
            recipe,
            remaining,
            disease_effects['increase'],
            disease_effects['decrease'],
            med_data['restricted_nutrients'],
            patient.get('allergies', []),
            patient.get('cuisine_preferences', [])
        )
        if score <= 0:
            continue
        scored.append({
            "recipe_id": recipe.get('recipe_id'),
            "food_name": recipe.get('recipe_name'),
            "cuisine": recipe.get('cuisine'),
            "meal_type": recipe.get('meal_type'),
            "diet_type": recipe.get('diet_type'),
            "serving_size_g": recipe.get('Serving Size g'),
            "calories": recipe.get('Calories kcal') or 0,
            "protein_g": recipe.get('Protein g') or 0,
            "carbs_g": recipe.get('Carbohydrates g') or 0,
            "fat_g": recipe.get('Fat g') or 0,
            "fiber_g": recipe.get('Fiber g') or 0,
            "sugar_g": recipe.get('Sugar g') or 0,
            "sodium_mg": recipe.get('Sodium mg') or 0,
            "ingredients": recipe.get('ingredients', []),
            "clinical_match": reasons,
            "warnings": penalties,
            "score": score,
            "remaining_nutrients": remaining,
            "_raw_recipe": recipe  # kept only for explanation building
        })

    scored.sort(key=lambda x: x['score'], reverse=True)
    top = scored[:limit]

    # Build detailed explanations for the top N (heavier query, only for top results)
    from explanation import build_explanations
    for item in top:
        item["explanations"] = await build_explanations(
            db, item.pop("_raw_recipe"),
            patient.get('diseases', []),
            patient.get('medications', [])
        )

    return {
        "patient_id": patient_id,
        "meal_type": meal_type,
        "recommendations": top,
        "total_candidates": len(candidates),
        "clinical_context": {
            "increase_nutrients": disease_effects['increase'][:8],
            "decrease_nutrients": disease_effects['decrease'][:8],
            "medication_restrictions": med_data['restricted_nutrients'][:8]
        }
    }
