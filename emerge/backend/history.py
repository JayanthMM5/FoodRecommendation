"""
Meal history, weight logging, and compliance calculations.
"""
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any
from motor.motor_asyncio import AsyncIOMotorDatabase


async def get_meal_history(db: AsyncIOMotorDatabase, patient_id: str, days: int = 7) -> Dict[str, Any]:
    """Return meal history for the last `days` days, grouped by date."""
    end = datetime.now(timezone.utc).date()
    start = end - timedelta(days=days - 1)
    start_iso = start.isoformat()

    meals = await db.meal_history.find(
        {"patient_id": patient_id, "date": {"$gte": start_iso}}, {"_id": 0}
    ).sort("consumed_at", -1).to_list(500)

    # Group by date
    by_date: Dict[str, List[dict]] = {}
    for d in range(days):
        day = (start + timedelta(days=d)).isoformat()
        by_date[day] = []
    for m in meals:
        d = m.get("date")
        if d in by_date:
            by_date[d].append(m)

    # Daily totals per day
    timeline = []
    for day in sorted(by_date.keys()):
        day_meals = by_date[day]
        totals = {
            "calories": sum(m.get("calories", 0) for m in day_meals),
            "protein_g": sum(m.get("protein_g", 0) for m in day_meals),
            "fiber_g": sum(m.get("fiber_g", 0) for m in day_meals),
            "fat_g": sum(m.get("fat_g", 0) for m in day_meals),
            "carbs_g": sum(m.get("carbs_g", 0) for m in day_meals),
        }
        timeline.append({
            "date": day,
            "meals": day_meals,
            "meals_count": len(day_meals),
            "totals": totals,
        })

    return {
        "patient_id": patient_id,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "days": days,
        "timeline": timeline,
        "total_meals": len(meals),
    }


async def log_weight(db: AsyncIOMotorDatabase, patient_id: str, weight_kg: float) -> Dict[str, Any]:
    """Log a weight entry. Also updates the patient's current weight + BMI."""
    now = datetime.now(timezone.utc)
    today = now.date().isoformat()

    entry = {
        "patient_id": patient_id,
        "weight_kg": weight_kg,
        "date": today,
        "logged_at": now.isoformat(),
    }

    # Upsert per-day (last log of the day wins)
    await db.weight_log.update_one(
        {"patient_id": patient_id, "date": today},
        {"$set": entry},
        upsert=True,
    )

    # Update patient's current weight + BMI
    patient = await db.patients.find_one({"patient_id": patient_id}, {"_id": 0})
    if patient:
        height = patient.get("height")
        new_bmi = round(weight_kg / ((height / 100) ** 2), 2) if height else None
        await db.patients.update_one(
            {"patient_id": patient_id},
            {"$set": {"weight": weight_kg, "bmi": new_bmi}},
        )
        return {"success": True, "weight_kg": weight_kg, "bmi": new_bmi}
    return {"success": True, "weight_kg": weight_kg}


async def get_weight_trend(db: AsyncIOMotorDatabase, patient_id: str, days: int = 30) -> Dict[str, Any]:
    """Return weight log entries for the past `days` days + summary stats."""
    end = datetime.now(timezone.utc).date()
    start = end - timedelta(days=days - 1)
    start_iso = start.isoformat()

    logs = await db.weight_log.find(
        {"patient_id": patient_id, "date": {"$gte": start_iso}}, {"_id": 0}
    ).sort("date", 1).to_list(500)

    # If no logs yet, seed from the patient's registration weight
    if not logs:
        patient = await db.patients.find_one({"patient_id": patient_id}, {"_id": 0})
        if patient and patient.get("weight"):
            logs = [{
                "patient_id": patient_id,
                "weight_kg": patient["weight"],
                "date": patient.get("created_at", end.isoformat())[:10],
                "logged_at": patient.get("created_at", datetime.now(timezone.utc).isoformat()),
            }]

    trend = []
    for log in logs:
        trend.append({
            "date": log.get("date"),
            "weight_kg": log.get("weight_kg"),
        })

    # Summary
    weights = [t["weight_kg"] for t in trend if t.get("weight_kg") is not None]
    summary = {
        "current": weights[-1] if weights else None,
        "starting": weights[0] if weights else None,
        "change": round(weights[-1] - weights[0], 2) if len(weights) >= 2 else 0,
        "min": min(weights) if weights else None,
        "max": max(weights) if weights else None,
        "logs_count": len(weights),
    }

    return {
        "patient_id": patient_id,
        "days": days,
        "trend": trend,
        "summary": summary,
    }


async def get_compliance(db: AsyncIOMotorDatabase, patient_id: str, days: int = 7) -> Dict[str, Any]:
    """
    Compliance % = days with ≥ 2 meals logged / total days.
    Also returns streak (consecutive days with ≥ 2 meals ending today).
    """
    end = datetime.now(timezone.utc).date()
    start = end - timedelta(days=days - 1)
    start_iso = start.isoformat()

    meals = await db.meal_history.find(
        {"patient_id": patient_id, "date": {"$gte": start_iso}}, {"_id": 0}
    ).to_list(500)

    # Count meals per date
    per_day: Dict[str, int] = {}
    for m in meals:
        d = m.get("date")
        if d:
            per_day[d] = per_day.get(d, 0) + 1

    # Compliance days
    compliant_days = sum(1 for d in per_day.values() if d >= 2)

    # Streak (consecutive days ending today)
    streak = 0
    cursor = end
    while True:
        d_iso = cursor.isoformat()
        if per_day.get(d_iso, 0) >= 2:
            streak += 1
            cursor -= timedelta(days=1)
        else:
            break

    return {
        "patient_id": patient_id,
        "window_days": days,
        "compliant_days": compliant_days,
        "compliance_percent": round((compliant_days / days) * 100, 1) if days else 0,
        "current_streak_days": streak,
        "meals_per_day": per_day,
    }
