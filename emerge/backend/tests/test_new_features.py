"""
Round 2 backend tests: Normalization, Explanations, Meal History,
Weight Trend, Compliance. Uses real ingested clinical data + LLM.
"""
import os
import time
import pytest
import requests
from datetime import datetime, timezone

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://nutrition-dna.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"
LLM_TIMEOUT = 60


# ------------------------------------------------------------------
# Shared fixtures
# ------------------------------------------------------------------
@pytest.fixture(scope="module")
def normalized_patient():
    """Register a patient using colloquial disease/med terms.
    Verifies canonical mapping via static aliases."""
    payload = {
        "name": "TEST_NormalizedPatient",
        "age": 52,
        "gender": "Male",
        "height": 172.0,
        "weight": 80.0,
        "dob": "1973-04-10",
        "phone": "9111111111",
        "email": "TEST_normalized@example.com",
        "activity_level": "Moderate",
        "smoking": False,
        "alcohol": False,
        "diet_type": "Veg",
        "cuisine_preferences": ["South Indian"],
        "meal_preferences": [],
        # colloquial/brand
        "diseases": ["Sugar", "BP"],
        "medications": ["Glycomet", "Ecosprin"],
        "allergies": [],
        "health_goal": "Weight Loss",
    }
    r = requests.post(f"{API}/patients/register", json=payload, timeout=LLM_TIMEOUT)
    assert r.status_code == 200, f"Register failed: {r.status_code} {r.text[:400]}"
    return r.json()


@pytest.fixture(scope="module")
def fresh_patient():
    """A fresh patient for weight/compliance/history tests."""
    payload = {
        "name": "TEST_FreshPatient",
        "age": 40,
        "gender": "Male",
        "height": 175.0,
        "weight": 78.0,
        "dob": "1985-01-01",
        "phone": "9333333333",
        "email": "TEST_fresh@example.com",
        "activity_level": "Moderate",
        "smoking": False,
        "alcohol": False,
        "diet_type": "Veg",
        "cuisine_preferences": [],
        "meal_preferences": [],
        "diseases": ["Diabetes Type 2"],
        "medications": ["Metformin"],
        "allergies": [],
        "health_goal": "Maintain Weight",
    }
    r = requests.post(f"{API}/patients/register", json=payload, timeout=LLM_TIMEOUT)
    assert r.status_code == 200
    return r.json()


# ------------------------------------------------------------------
# Normalization tests (Phase 14-16)
# ------------------------------------------------------------------
class TestNormalization:
    def test_static_alias_maps_diseases_and_meds(self, normalized_patient):
        d = normalized_patient
        norm = d.get("normalization")
        assert norm is not None, "No normalization block in registration response"
        assert norm["diseases"] == ["Diabetes Type 2", "Hypertension"], \
            f"Bad canonical diseases: {norm['diseases']}"
        assert norm["medications"] == ["Metformin", "Aspirin"], \
            f"Bad canonical medications: {norm['medications']}"
        changes = norm["changes"]
        # Should reflect all 4 mappings
        assert changes["diseases"].get("Sugar") == "Diabetes Type 2"
        assert changes["diseases"].get("BP") == "Hypertension"
        assert changes["medications"].get("Glycomet") == "Metformin"
        assert changes["medications"].get("Ecosprin") == "Aspirin"

    def test_stored_patient_has_canonical_and_originals(self, normalized_patient):
        pid = normalized_patient["patient_id"]
        r = requests.get(f"{API}/patients/{pid}", timeout=15)
        assert r.status_code == 200
        p = r.json()
        assert p["diseases"] == ["Diabetes Type 2", "Hypertension"]
        assert p["medications"] == ["Metformin", "Aspirin"]
        assert p.get("diseases_original") == ["Sugar", "BP"]
        assert p.get("medications_original") == ["Glycomet", "Ecosprin"]

    def test_already_canonical_pass_through(self):
        """Submitting 'Hypertension' should not appear in changes log."""
        payload = {
            "name": "TEST_Canonical",
            "age": 50,
            "gender": "Female",
            "height": 165.0,
            "weight": 68.0,
            "dob": "1975-03-20",
            "phone": "9222222222",
            "email": "TEST_canon@example.com",
            "activity_level": "Light",
            "smoking": False,
            "alcohol": False,
            "diet_type": "Veg",
            "cuisine_preferences": [],
            "meal_preferences": [],
            "diseases": ["Hypertension"],
            "medications": ["Metformin"],
            "allergies": [],
            "health_goal": "Weight Loss",
        }
        r = requests.post(f"{API}/patients/register", json=payload, timeout=LLM_TIMEOUT)
        assert r.status_code == 200, r.text[:300]
        d = r.json()
        norm = d["normalization"]
        assert norm["diseases"] == ["Hypertension"]
        assert norm["medications"] == ["Metformin"]
        # No changes recorded
        assert "Hypertension" not in norm["changes"].get("diseases", {})
        assert "Metformin" not in norm["changes"].get("medications", {})

    def test_unknown_term_passes_through_unchanged(self):
        payload = {
            "name": "TEST_Unknown",
            "age": 33,
            "gender": "Male",
            "height": 178.0,
            "weight": 74.0,
            "dob": "1992-07-07",
            "phone": "9444444444",
            "email": "TEST_unknown@example.com",
            "activity_level": "Active",
            "smoking": False,
            "alcohol": False,
            "diet_type": "Veg",
            "cuisine_preferences": [],
            "meal_preferences": [],
            "diseases": ["XYZUnknownDisease"],
            "medications": [],
            "allergies": [],
            "health_goal": "Maintain Weight",
        }
        r = requests.post(f"{API}/patients/register", json=payload, timeout=LLM_TIMEOUT)
        assert r.status_code == 200, r.text[:300]
        d = r.json()
        # Endpoint must not fail, disease returned as-is (LLM might normalize to closest, but
        # since our contract says unknown → unchanged, verify original preserved)
        pid = d["patient_id"]
        pg = requests.get(f"{API}/patients/{pid}", timeout=15).json()
        assert pg.get("diseases_original") == ["XYZUnknownDisease"]
        # Canonical should include exactly one entry (either unchanged, or LLM-mapped canonical)
        assert len(pg["diseases"]) == 1


# ------------------------------------------------------------------
# Explanation tests (Phase 9)
# ------------------------------------------------------------------
class TestExplanations:
    def test_recommendations_include_explanations_array(self, normalized_patient):
        pid = normalized_patient["patient_id"]
        r = requests.post(
            f"{API}/recommendations",
            json={"patient_id": pid, "meal_type": "Breakfast", "exclude_foods": []},
            timeout=45,
        )
        assert r.status_code == 200, r.text[:300]
        recs = r.json()["recommendations"]
        assert len(recs) > 0
        for rec in recs:
            assert "explanations" in rec, f"No explanations in {rec['food_name']}"
            assert isinstance(rec["explanations"], list)
            assert len(rec["explanations"]) > 0, f"Empty explanations for {rec['food_name']}"
            for exp in rec["explanations"]:
                for k in ("icon", "text", "source", "citation", "severity"):
                    assert k in exp, f"Missing key '{k}' in explanation: {exp}"
                # No NaN/undefined leaks
                assert isinstance(exp["text"], str) and exp["text"].strip(), \
                    f"Empty text in explanation: {exp}"

    def test_disease_guideline_present_for_diabetic_patient(self, normalized_patient):
        pid = normalized_patient["patient_id"]
        r = requests.post(
            f"{API}/recommendations",
            json={"patient_id": pid, "meal_type": "Lunch", "exclude_foods": []},
            timeout=45,
        )
        assert r.status_code == 200
        recs = r.json()["recommendations"]
        # At least one rec should have a disease-guideline line mentioning
        # 'Diabetes Type 2' or 'Hypertension'
        combined_texts = [exp["text"] for rec in recs for exp in rec.get("explanations", [])]
        assert any(
            "Diabetes Type 2" in t or "Hypertension" in t for t in combined_texts
        ), f"No disease-guideline reason found. Texts: {combined_texts[:20]}"

    def test_medication_compatibility_lines_present(self, normalized_patient):
        pid = normalized_patient["patient_id"]
        r = requests.post(
            f"{API}/recommendations",
            json={"patient_id": pid, "meal_type": "Breakfast", "exclude_foods": []},
            timeout=45,
        )
        assert r.status_code == 200
        recs = r.json()["recommendations"]
        combined_texts = [exp["text"] for rec in recs for exp in rec.get("explanations", [])]
        # Expect both Metformin & Aspirin compatibility lines somewhere
        assert any("Metformin" in t for t in combined_texts), \
            f"No Metformin compatibility line. Sample: {combined_texts[:15]}"
        assert any("Aspirin" in t for t in combined_texts), \
            f"No Aspirin compatibility line. Sample: {combined_texts[:15]}"

    def test_no_control_characters_in_citations(self, normalized_patient):
        pid = normalized_patient["patient_id"]
        r = requests.post(
            f"{API}/recommendations",
            json={"patient_id": pid, "meal_type": "Lunch", "exclude_foods": []},
            timeout=45,
        )
        assert r.status_code == 200
        recs = r.json()["recommendations"]
        bad_chars = ("\x97", "\x92", "\x93", "\x94")
        for rec in recs:
            for exp in rec.get("explanations", []):
                for k in ("text", "source", "citation"):
                    v = exp.get(k) or ""
                    for c in bad_chars:
                        assert c not in v, f"Found control char {c!r} in {k}: {v!r}"


# ------------------------------------------------------------------
# Meal History (Phase 10)
# ------------------------------------------------------------------
class TestMealHistory:
    def test_track_then_history_timeline_has_meal_today(self, fresh_patient):
        pid = fresh_patient["patient_id"]
        meal = {
            "patient_id": pid,
            "meal_type": "Breakfast",
            "food_name": "TEST_HistMeal",
            "calories": 250.0,
            "protein_g": 12.0,
            "fiber_g": 4.0,
            "fat_g": 6.0,
            "carbs_g": 35.0,
            "consumed_at": datetime.now(timezone.utc).isoformat(),
        }
        rt = requests.post(f"{API}/meals/track", json=meal, timeout=15)
        assert rt.status_code == 200

        r = requests.get(f"{API}/patients/{pid}/meal-history?days=7", timeout=15)
        assert r.status_code == 200
        d = r.json()
        timeline = d["timeline"]
        assert len(timeline) == 7, f"Expected 7 date entries, got {len(timeline)}"
        # Oldest-first
        dates = [t["date"] for t in timeline]
        assert dates == sorted(dates), f"Timeline not oldest-first: {dates}"
        today = datetime.now(timezone.utc).date().isoformat()
        today_entry = next(t for t in timeline if t["date"] == today)
        assert any(m["food_name"] == "TEST_HistMeal" for m in today_entry["meals"]), \
            f"Tracked meal not present in today's entry: {today_entry}"


# ------------------------------------------------------------------
# Weight logging + trend
# ------------------------------------------------------------------
class TestWeightLog:
    def test_log_weight_updates_patient_and_bmi(self, fresh_patient):
        pid = fresh_patient["patient_id"]
        r = requests.post(
            f"{API}/patients/weight",
            json={"patient_id": pid, "weight_kg": 78.5},
            timeout=15,
        )
        assert r.status_code == 200, r.text[:300]
        assert r.json()["success"] is True

        # Verify patient doc updated
        p = requests.get(f"{API}/patients/{pid}", timeout=15).json()
        assert p["weight"] == 78.5
        expected_bmi = round(78.5 / ((175.0 / 100) ** 2), 2)
        assert p["bmi"] == expected_bmi, f"BMI not recalculated: {p['bmi']} vs {expected_bmi}"

    def test_same_day_upsert_no_duplicate(self, fresh_patient):
        pid = fresh_patient["patient_id"]
        # Second log same day
        r = requests.post(
            f"{API}/patients/weight",
            json={"patient_id": pid, "weight_kg": 79.0},
            timeout=15,
        )
        assert r.status_code == 200

        # weight-trend must not have duplicate today
        r2 = requests.get(f"{API}/patients/{pid}/weight-trend?days=30", timeout=15)
        assert r2.status_code == 200
        trend = r2.json()["trend"]
        today = datetime.now(timezone.utc).date().isoformat()
        todays_entries = [t for t in trend if t["date"] == today]
        assert len(todays_entries) == 1, f"Duplicate today entries: {todays_entries}"
        # And it should reflect the latest 79.0
        assert todays_entries[0]["weight_kg"] == 79.0


class TestWeightTrend:
    def test_summary_fields_present(self, fresh_patient):
        pid = fresh_patient["patient_id"]
        r = requests.get(f"{API}/patients/{pid}/weight-trend?days=30", timeout=15)
        assert r.status_code == 200
        s = r.json()["summary"]
        for k in ("current", "starting", "change", "min", "max", "logs_count"):
            assert k in s, f"Missing summary key: {k}"
        assert isinstance(s["logs_count"], int)

    def test_never_logged_seeds_from_registration_weight(self):
        """A brand-new patient that has never logged weight explicitly should
        still return 1 entry seeded from registration."""
        payload = {
            "name": "TEST_NoWeightLog",
            "age": 30,
            "gender": "Male",
            "height": 170.0,
            "weight": 72.0,
            "dob": "1995-02-02",
            "phone": "9555555555",
            "email": "TEST_noweight@example.com",
            "activity_level": "Light",
            "smoking": False,
            "alcohol": False,
            "diet_type": "Veg",
            "cuisine_preferences": [],
            "meal_preferences": [],
            "diseases": [],
            "medications": [],
            "allergies": [],
            "health_goal": "Maintain Weight",
        }
        r = requests.post(f"{API}/patients/register", json=payload, timeout=LLM_TIMEOUT)
        assert r.status_code == 200
        pid = r.json()["patient_id"]
        # Note: register already seeds an initial weight_log entry, so at least 1 log exists
        rt = requests.get(f"{API}/patients/{pid}/weight-trend?days=30", timeout=15)
        assert rt.status_code == 200
        trend = rt.json()["trend"]
        assert len(trend) >= 1
        assert trend[0]["weight_kg"] == 72.0


# ------------------------------------------------------------------
# Compliance
# ------------------------------------------------------------------
class TestCompliance:
    def test_compliance_reflects_2_meals_today(self):
        """Fresh patient + 2 meals today → 1/7 days compliant → ~14.3%, streak 1."""
        payload = {
            "name": "TEST_Compliance",
            "age": 45,
            "gender": "Female",
            "height": 160.0,
            "weight": 62.0,
            "dob": "1980-06-15",
            "phone": "9666666666",
            "email": "TEST_compliance@example.com",
            "activity_level": "Light",
            "smoking": False,
            "alcohol": False,
            "diet_type": "Veg",
            "cuisine_preferences": [],
            "meal_preferences": [],
            "diseases": [],
            "medications": [],
            "allergies": [],
            "health_goal": "Maintain Weight",
        }
        r = requests.post(f"{API}/patients/register", json=payload, timeout=LLM_TIMEOUT)
        assert r.status_code == 200
        pid = r.json()["patient_id"]

        # Track 2 meals today
        for i in range(2):
            meal = {
                "patient_id": pid,
                "meal_type": ["Breakfast", "Lunch"][i],
                "food_name": f"TEST_Comp_{i}",
                "calories": 200.0,
                "protein_g": 8.0,
                "fiber_g": 3.0,
                "fat_g": 5.0,
                "carbs_g": 25.0,
                "consumed_at": datetime.now(timezone.utc).isoformat(),
            }
            rt = requests.post(f"{API}/meals/track", json=meal, timeout=15)
            assert rt.status_code == 200

        rc = requests.get(f"{API}/patients/{pid}/compliance?days=7", timeout=15)
        assert rc.status_code == 200
        c = rc.json()
        assert 0 <= c["compliance_percent"] <= 100
        assert isinstance(c["current_streak_days"], int)
        # 1/7 = 14.3%
        assert abs(c["compliance_percent"] - 14.3) < 0.5, \
            f"Expected ~14.3%, got {c['compliance_percent']}"
        assert c["current_streak_days"] == 1
