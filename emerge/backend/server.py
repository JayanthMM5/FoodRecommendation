from fastapi import FastAPI, APIRouter, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone

# Import routes and modules
try:
    from upload_routes import upload_router
except ImportError:
    from fastapi import APIRouter
    upload_router = APIRouter(prefix="/api/admin")
    print("⚠️ upload_routes not found")

try:
    from engines import run_knowledge_engine, recommend_meals, get_disease_nutrient_effects, get_medication_restrictions
except ImportError:
    print("⚠️ engines not found - some features may not work")
    async def run_knowledge_engine(db, patient, bmi, key):
        return {"daily_calories": 2000, "protein_g": 60, "fiber_g": 25, "fat_g": 60, "carbs_g": 250}
    async def recommend_meals(db, patient_id, meal_type, exclude):
        return {"recommendations": []}

try:
    from normalizer import normalize_medical_terms
except ImportError:
    print("⚠️ normalizer not found")
    async def normalize_medical_terms(db, diseases, medications, key):
        return diseases, medications, {}

try:
    from history import get_meal_history, log_weight, get_weight_trend, get_compliance
except ImportError:
    print("⚠️ history not found")
    async def get_meal_history(db, patient_id, days): return {"timeline": []}
    async def log_weight(db, patient_id, weight): return {"success": True}
    async def get_weight_trend(db, patient_id, days): return {"trend": [], "summary": {}}
    async def get_compliance(db, patient_id, days): return {"compliance_percent": 0, "current_streak_days": 0}

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB Connection
mongo_url = os.environ.get('MONGO_URL', 'mongodb://localhost:27017')
DB_NAME = os.environ.get('DB_NAME', 'nutrition_dna')

try:
    client = AsyncIOMotorClient(mongo_url, serverSelectionTimeoutMS=5000)
    db = client[DB_NAME]
    print(f"✅ MongoDB connected to: {DB_NAME}")
except Exception as e:
    print(f"❌ MongoDB connection failed: {e}")
    client = None
    db = None

# Neo4j is DISABLED (optional)
neo4j_driver = None

app = FastAPI(
    title="Nutrition DNA API",
    debug=True
)
api_router = APIRouter(prefix="/api")


# ============================================================
# Models
# ============================================================
class PatientRegistration(BaseModel):
    name: str
    age: int
    gender: str
    height: float
    weight: float
    dob: str
    phone: str
    email: str
    activity_level: str
    smoking: bool = False
    alcohol: bool = False
    diet_type: str
    cuisine_preferences: List[str] = []
    meal_preferences: List[str] = []
    diseases: List[str] = []
    medications: List[str] = []
    allergies: List[str] = []
    health_goal: str

class MealRecommendationRequest(BaseModel):
    patient_id: str
    meal_type: str
    exclude_foods: List[str] = []

class MealTracking(BaseModel):
    patient_id: str
    meal_type: str
    food_name: str
    calories: float
    protein_g: float
    fiber_g: float
    fat_g: float
    carbs_g: float
    consumed_at: str

class WeightLog(BaseModel):
    patient_id: str
    weight_kg: float


# ============================================================
# Utilities
# ============================================================
def calculate_bmi(height_cm: float, weight_kg: float) -> float:
    return round(weight_kg / ((height_cm / 100) ** 2), 2)

def strip_id(doc):
    if doc and "_id" in doc:
        del doc["_id"]
    return doc


# ============================================================
# API Routes
# ============================================================
@api_router.get("/")
async def root():
    return {"message": "Nutrition DNA API", "neo4j": "disabled"}

@api_router.post("/patients/register")
async def register_patient(patient: PatientRegistration):
    if db is None:
        raise HTTPException(status_code=503, detail="Database not available")
    
    try:
        bmi = calculate_bmi(patient.height, patient.weight)
        patient_id = f"P{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')[:16]}"

        # Normalize medical terms
        llm_key = os.environ.get("EMERGENT_LLM_KEY", "")
        try:
            canonical_diseases, canonical_medications, norm_log = await normalize_medical_terms(
                db, patient.diseases, patient.medications, llm_key
            )
        except Exception as e:
            print(f"⚠️ Normalization failed: {e}")
            canonical_diseases = patient.diseases
            canonical_medications = patient.medications
            norm_log = {}

        patient_doc = patient.model_dump()
        patient_doc["patient_id"] = patient_id
        patient_doc["bmi"] = bmi
        patient_doc["created_at"] = datetime.now(timezone.utc).isoformat()
        patient_doc["diseases_original"] = patient.diseases
        patient_doc["medications_original"] = patient.medications
        patient_doc["diseases"] = canonical_diseases
        patient_doc["medications"] = canonical_medications
        patient_doc["normalization_log"] = norm_log

        await db.patients.insert_one(patient_doc.copy())

        # Knowledge Engine
        try:
            ke_input = patient.model_dump()
            ke_input["diseases"] = canonical_diseases
            ke_input["medications"] = canonical_medications
            nutrition_data = await run_knowledge_engine(db, ke_input, bmi, llm_key)
        except Exception as e:
            print(f"⚠️ Knowledge engine failed: {e}")
            nutrition_data = {
                "daily_calories": 2000,
                "protein_g": 60,
                "fiber_g": 25,
                "fat_g": 60,
                "carbs_g": 250,
                "micronutrients": {},
                "medication_effects": [],
                "restrictions": [],
                "priority_nutrients": [],
                "clinical_rationale": "",
            }

        profile = {
            "patient_id": patient_id,
            "bmi": bmi,
            "daily_calories": nutrition_data.get("daily_calories", 2000),
            "protein_g": nutrition_data.get("protein_g", 50),
            "fiber_g": nutrition_data.get("fiber_g", 25),
            "fat_g": nutrition_data.get("fat_g", 65),
            "carbs_g": nutrition_data.get("carbs_g", 275),
            "micronutrients": nutrition_data.get("micronutrients", {}),
            "medication_effects": nutrition_data.get("medication_effects", []),
            "restrictions": nutrition_data.get("restrictions", []),
            "priority_nutrients": nutrition_data.get("priority_nutrients", []),
            "clinical_rationale": nutrition_data.get("clinical_rationale", ""),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "last_updated": datetime.now(timezone.utc).isoformat(),
        }

        await db.nutrition_profiles.insert_one(profile.copy())

        # Seed weight log
        await db.weight_log.update_one(
            {"patient_id": patient_id, "date": datetime.now(timezone.utc).date().isoformat()},
            {"$set": {
                "patient_id": patient_id,
                "weight_kg": patient.weight,
                "date": datetime.now(timezone.utc).date().isoformat(),
                "logged_at": datetime.now(timezone.utc).isoformat(),
            }},
            upsert=True,
        )

        return {
            "success": True,
            "patient_id": patient_id,
            "bmi": bmi,
            "nutrition_profile": strip_id(profile),
            "clinical_rationale": nutrition_data.get("clinical_rationale", ""),
            "guidelines_used": nutrition_data.get("_source_data", {}).get("guidelines_used", 0),
            "normalization": {
                "diseases": canonical_diseases,
                "medications": canonical_medications,
                "changes": norm_log,
            },
        }

    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/patients/{patient_id}")
async def get_patient(patient_id: str):
    if db is None:
        raise HTTPException(status_code=503, detail="Database not available")
    p = await db.patients.find_one({"patient_id": patient_id}, {"_id": 0})
    if not p:
        raise HTTPException(status_code=404, detail="Patient not found")
    return p

@api_router.get("/patients/{patient_id}/nutrition-profile")
async def get_nutrition_profile(patient_id: str):
    if db is None:
        raise HTTPException(status_code=503, detail="Database not available")
    profile = await db.nutrition_profiles.find_one({"patient_id": patient_id}, {"_id": 0})
    if not profile:
        raise HTTPException(status_code=404, detail="Nutrition profile not found")
    return profile

@api_router.post("/recommendations")
async def get_recommendations(req: MealRecommendationRequest):
    if db is None:
        raise HTTPException(status_code=503, detail="Database not available")
    result = await recommend_meals(db, req.patient_id, req.meal_type, req.exclude_foods)
    if result.get("error"):
        raise HTTPException(status_code=404, detail=result["error"])
    return result

@api_router.post("/recommendations/refresh")
async def refresh_recommendations(req: MealRecommendationRequest):
    today = datetime.now(timezone.utc).date().isoformat()
    prior = await db.recommendation_history.find(
        {"patient_id": req.patient_id, "meal_type": req.meal_type, "date": today}, {"_id": 0}
    ).to_list(100)
    exclude = list(set(req.exclude_foods + [p.get("food_name") for p in prior if p.get("food_name")]))
    result = await recommend_meals(db, req.patient_id, req.meal_type, exclude)
    if result.get("error"):
        raise HTTPException(status_code=404, detail=result["error"])
    for rec in result.get("recommendations", []):
        await db.recommendation_history.insert_one({
            "patient_id": req.patient_id,
            "meal_type": req.meal_type,
            "food_name": rec["food_name"],
            "date": today,
            "shown_at": datetime.now(timezone.utc).isoformat()
        })
    return result

@api_router.post("/meals/track")
async def track_meal(meal: MealTracking):
    today = datetime.now(timezone.utc).date().isoformat()
    meal_doc = meal.model_dump()
    meal_doc["date"] = today
    meal_doc["consumed_at"] = datetime.now(timezone.utc).isoformat()
    await db.meal_history.insert_one(meal_doc.copy())

    daily = await db.daily_consumption.find_one(
        {"patient_id": meal.patient_id, "date": today}, {"_id": 0}
    )
    if daily:
        await db.daily_consumption.update_one(
            {"patient_id": meal.patient_id, "date": today},
            {"$inc": {
                "calories": meal.calories, "protein_g": meal.protein_g,
                "fiber_g": meal.fiber_g, "fat_g": meal.fat_g, "carbs_g": meal.carbs_g
            }}
        )
    else:
        await db.daily_consumption.insert_one({
            "patient_id": meal.patient_id, "date": today,
            "calories": meal.calories, "protein_g": meal.protein_g,
            "fiber_g": meal.fiber_g, "fat_g": meal.fat_g, "carbs_g": meal.carbs_g
        })

    return {"success": True, "message": "Meal tracked successfully"}

@api_router.get("/patients/{patient_id}/dashboard")
async def get_dashboard(patient_id: str):
    if db is None:
        raise HTTPException(status_code=503, detail="Database not available")
    
    patient = await db.patients.find_one({"patient_id": patient_id}, {"_id": 0})
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")

    profile = await db.nutrition_profiles.find_one({"patient_id": patient_id}, {"_id": 0})
    if not profile:
        raise HTTPException(status_code=404, detail="Nutrition profile not found")

    today = datetime.now(timezone.utc).date().isoformat()
    daily = await db.daily_consumption.find_one(
        {"patient_id": patient_id, "date": today}, {"_id": 0}
    ) or {"calories": 0, "protein_g": 0, "fiber_g": 0, "fat_g": 0, "carbs_g": 0}

    meals_today = await db.meal_history.find(
        {"patient_id": patient_id, "date": today}, {"_id": 0}
    ).to_list(100)

    return {
        "patient": patient,
        "nutrition_profile": profile,
        "today": {
            "date": today,
            "consumed": {
                "calories": daily.get("calories", 0),
                "protein_g": daily.get("protein_g", 0),
                "fiber_g": daily.get("fiber_g", 0),
                "fat_g": daily.get("fat_g", 0),
                "carbs_g": daily.get("carbs_g", 0),
            },
            "remaining": {
                "calories": profile["daily_calories"] - daily.get("calories", 0),
                "protein_g": profile["protein_g"] - daily.get("protein_g", 0),
                "fiber_g": profile["fiber_g"] - daily.get("fiber_g", 0),
                "fat_g": profile["fat_g"] - daily.get("fat_g", 0),
                "carbs_g": profile["carbs_g"] - daily.get("carbs_g", 0),
            },
            "meals_completed": len(meals_today),
            "meals": meals_today
        }
    }

@api_router.get("/data/stats")
async def get_data_stats():
    if db is None:
        return {"error": "Database not available"}
    return {
        "recipes": await db.recipes.count_documents({}),
        "disease_nutrition": await db.disease_nutrition.count_documents({}),
        "medical_knowledge_base": await db.medical_knowledge_base.count_documents({}),
        "medication_food_interactions": await db.medication_food_interactions.count_documents({}),
        "medication_nutrient_effects": await db.medication_nutrient_effects.count_documents({}),
        "medication_restrictions": await db.medication_restrictions.count_documents({}),
    }


# ============================================================
# History / Weight / Compliance
# ============================================================
@api_router.get("/patients/{patient_id}/meal-history")
async def meal_history_route(patient_id: str, days: int = 7):
    return await get_meal_history(db, patient_id, days)

@api_router.post("/patients/weight")
async def log_weight_route(entry: WeightLog):
    result = await log_weight(db, entry.patient_id, entry.weight_kg)
    return result

@api_router.get("/patients/{patient_id}/weight-trend")
async def weight_trend_route(patient_id: str, days: int = 30):
    return await get_weight_trend(db, patient_id, days)

@api_router.get("/patients/{patient_id}/compliance")
async def compliance_route(patient_id: str, days: int = 7):
    return await get_compliance(db, patient_id, days)


# ============================================================
# App Setup
# ============================================================
app.include_router(api_router)
app.include_router(upload_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


@app.on_event("startup")
async def startup_event():
    global neo4j_driver
    # Neo4j is DISABLED - optional component
    neo4j_driver = None
    logger.info("ℹ️ Neo4j is disabled (optional component)")
    if db is not None:
        logger.info("✅ MongoDB connection active")
        # Test connection
        try:
            await db.command("ping")
            logger.info("✅ MongoDB ping successful")
        except Exception as e:
            logger.error(f"❌ MongoDB ping failed: {e}")
    logger.info("✅ Application startup complete!")


@app.on_event("shutdown")
async def shutdown_db_client():
    if client:
        client.close()
    logger.info("🔴 Application shutdown complete")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "server:app",
        host="0.0.0.0",
        port=8001,
        reload=True,
    )