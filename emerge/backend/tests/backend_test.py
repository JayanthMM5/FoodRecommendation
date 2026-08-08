"""
Backend integration tests for Clinical Nutrition Recommendation System.
Tests real-data flow: data stats, registration, recommendations, tracking, dashboard.
"""
import os
import io
import time
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://nutrition-dna.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"

# Long timeout for LLM-backed calls
LLM_TIMEOUT = 60


# --------- Data stats ---------
class TestDataStats:
    def test_stats_counts(self):
        r = requests.get(f"{API}/data/stats", timeout=15)
        assert r.status_code == 200
        d = r.json()
        assert d["recipes"] == 692
        assert d["disease_nutrition"] == 68
        assert d["medical_knowledge_base"] == 196
        assert d["medication_food_interactions"] == 147
        assert d["medication_nutrient_effects"] == 56
        assert d["medication_restrictions"] == 73


# --------- Admin datasets ---------
class TestAdminDatasets:
    def test_list_datasets(self):
        r = requests.get(f"{API}/admin/datasets", timeout=15)
        assert r.status_code == 200
        d = r.json()
        assert d["count"] >= 8, f"Expected >=8 CSV files, got {d['count']}"
        filenames = [f["filename"] for f in d["files"]]
        # verify key files
        expected_keywords = ["Medical_Nutrition_Knowledge_Base", "Disease_Nutrition", "Medication",
                             "food_id_ingredients", "food_id_nutrients"]
        for kw in expected_keywords:
            assert any(kw in fn for fn in filenames), f"Missing dataset for {kw}"

    def test_upload_multiple(self):
        # small CSV
        csv_content = b"col1,col2\nfoo,1\nbar,2\n"
        files = [("files", ("TEST_upload.csv", io.BytesIO(csv_content), "text/csv"))]
        r = requests.post(f"{API}/admin/upload-multiple", files=files, timeout=15)
        assert r.status_code == 200
        d = r.json()
        assert d["uploaded"] == 1
        assert d["failed"] == 0
        # cleanup
        try:
            os.remove("/app/data/raw/TEST_upload.csv")
        except Exception:
            pass


# --------- Patient registration (needs LLM) ---------
@pytest.fixture(scope="module")
def diabetic_patient_id():
    payload = {
        "name": "TEST_Diabetic Patient",
        "age": 55,
        "gender": "Male",
        "height": 170.0,
        "weight": 82.0,
        "dob": "1970-05-15",
        "phone": "9999999999",
        "email": "TEST_diabetic@example.com",
        "activity_level": "Moderate",
        "smoking": False,
        "alcohol": False,
        "diet_type": "Veg",
        "cuisine_preferences": ["South Indian"],
        "meal_preferences": [],
        "diseases": ["Diabetes Type 2", "Hypertension"],
        "medications": ["Metformin", "Lisinopril"],
        "allergies": [],
        "health_goal": "Weight Loss"
    }
    r = requests.post(f"{API}/patients/register", json=payload, timeout=LLM_TIMEOUT)
    assert r.status_code == 200, f"Registration failed: {r.status_code} {r.text[:300]}"
    d = r.json()
    assert d["success"] is True
    return d


@pytest.fixture(scope="module")
def nonveg_patient_id():
    payload = {
        "name": "TEST_NonVeg Patient",
        "age": 30,
        "gender": "Male",
        "height": 175.0,
        "weight": 70.0,
        "dob": "1995-01-01",
        "phone": "8888888888",
        "email": "TEST_nonveg@example.com",
        "activity_level": "Active",
        "smoking": False,
        "alcohol": False,
        "diet_type": "Non-Vegetarian",
        "cuisine_preferences": [],
        "meal_preferences": [],
        "diseases": [],
        "medications": [],
        "allergies": [],
        "health_goal": "Maintain Weight"
    }
    r = requests.post(f"{API}/patients/register", json=payload, timeout=LLM_TIMEOUT)
    assert r.status_code == 200, f"Non-veg registration failed: {r.text[:300]}"
    return r.json()


@pytest.fixture(scope="module")
def allergy_patient_id():
    payload = {
        "name": "TEST_Allergy Patient",
        "age": 40,
        "gender": "Female",
        "height": 160.0,
        "weight": 60.0,
        "dob": "1985-06-06",
        "phone": "7777777777",
        "email": "TEST_allergy@example.com",
        "activity_level": "Light",
        "smoking": False,
        "alcohol": False,
        "diet_type": "Veg",
        "cuisine_preferences": [],
        "meal_preferences": [],
        "diseases": [],
        "medications": [],
        "allergies": ["Peanut"],
        "health_goal": "Maintain Weight"
    }
    r = requests.post(f"{API}/patients/register", json=payload, timeout=LLM_TIMEOUT)
    assert r.status_code == 200, f"Allergy patient registration failed: {r.text[:300]}"
    return r.json()


class TestPatientRegistration:
    def test_diabetic_patient_registered(self, diabetic_patient_id):
        d = diabetic_patient_id
        assert d["patient_id"].startswith("P")
        # BMI: 82 / (1.70)^2 = 28.37
        assert abs(d["bmi"] - 28.37) < 0.5
        prof = d["nutrition_profile"]
        assert 1400 <= prof["daily_calories"] <= 2500, f"Unrealistic calories: {prof['daily_calories']}"
        assert prof["protein_g"] > 0
        assert prof["fiber_g"] > 0
        assert d["guidelines_used"] > 0, "No clinical guidelines were used"
        assert len(prof.get("priority_nutrients", [])) > 0, "priority_nutrients empty"
        assert len(prof.get("restrictions", [])) > 0, "restrictions empty"

    def test_get_patient(self, diabetic_patient_id):
        pid = diabetic_patient_id["patient_id"]
        r = requests.get(f"{API}/patients/{pid}", timeout=10)
        assert r.status_code == 200
        assert r.json()["patient_id"] == pid

    def test_get_nutrition_profile(self, diabetic_patient_id):
        pid = diabetic_patient_id["patient_id"]
        r = requests.get(f"{API}/patients/{pid}/nutrition-profile", timeout=10)
        assert r.status_code == 200
        prof = r.json()
        assert prof["patient_id"] == pid


# --------- Recommendations ---------
class TestRecommendations:
    def test_breakfast_recommendations_real_data(self, diabetic_patient_id):
        pid = diabetic_patient_id["patient_id"]
        r = requests.post(f"{API}/recommendations",
                          json={"patient_id": pid, "meal_type": "Breakfast", "exclude_foods": []},
                          timeout=30)
        assert r.status_code == 200, r.text[:300]
        d = r.json()
        assert d["total_candidates"] > 50, f"Only {d['total_candidates']} candidates"
        assert len(d["recommendations"]) > 0
        recs = d["recommendations"]
        # No mock food names
        mock_names = ["Oats with Berries", "Grilled Chicken Salad", "Quinoa Buddha Bowl", "Idli with Sambar"]
        for rec in recs:
            assert rec["food_name"] not in mock_names, f"Mock data found: {rec['food_name']}"
            assert rec.get("recipe_id", "").startswith("R"), f"recipe_id doesn't start with R: {rec.get('recipe_id')}"
            assert "ingredients" in rec
            assert isinstance(rec["ingredients"], list)
            assert "cuisine" in rec
            assert "score" in rec
            assert "clinical_match" in rec
            # meal type case-insensitive
            assert rec["meal_type"].lower() == "breakfast"

    def test_vegetarian_filter(self, diabetic_patient_id):
        pid = diabetic_patient_id["patient_id"]
        r = requests.post(f"{API}/recommendations",
                          json={"patient_id": pid, "meal_type": "Lunch", "exclude_foods": []},
                          timeout=30)
        assert r.status_code == 200
        for rec in r.json()["recommendations"]:
            assert rec["diet_type"] == "Veg", f"NonVeg leaked to Veg patient: {rec['food_name']}"

    def test_nonveg_filter(self, nonveg_patient_id):
        pid = nonveg_patient_id["patient_id"]
        r = requests.post(f"{API}/recommendations",
                          json={"patient_id": pid, "meal_type": "Lunch", "exclude_foods": []},
                          timeout=30)
        assert r.status_code == 200
        d = r.json()
        diet_types = {rec["diet_type"] for rec in d["recommendations"]}
        # Should allow both, but recommendations may show either
        assert diet_types.issubset({"Veg", "NonVeg"})

    def test_meal_type_filter_lunch(self, diabetic_patient_id):
        pid = diabetic_patient_id["patient_id"]
        r = requests.post(f"{API}/recommendations",
                          json={"patient_id": pid, "meal_type": "Lunch", "exclude_foods": []},
                          timeout=30)
        assert r.status_code == 200
        for rec in r.json()["recommendations"]:
            assert rec["meal_type"].lower() == "lunch"

    def test_allergy_filter(self, allergy_patient_id):
        pid = allergy_patient_id["patient_id"]
        r = requests.post(f"{API}/recommendations",
                          json={"patient_id": pid, "meal_type": "Breakfast", "exclude_foods": []},
                          timeout=30)
        assert r.status_code == 200
        for rec in r.json()["recommendations"]:
            ingredients_lower = [str(i).lower() for i in rec.get("ingredients", [])]
            assert not any("peanut" in ing for ing in ingredients_lower), \
                f"Peanut allergen in {rec['food_name']}: {rec['ingredients']}"

    def test_refresh_returns_different(self, diabetic_patient_id):
        pid = diabetic_patient_id["patient_id"]
        r1 = requests.post(f"{API}/recommendations",
                           json={"patient_id": pid, "meal_type": "Dinner", "exclude_foods": []},
                           timeout=30)
        first_names = [x["food_name"] for x in r1.json()["recommendations"]]

        r2 = requests.post(f"{API}/recommendations/refresh",
                           json={"patient_id": pid, "meal_type": "Dinner", "exclude_foods": first_names},
                           timeout=30)
        assert r2.status_code == 200
        second_names = [x["food_name"] for x in r2.json()["recommendations"]]
        # They should be different
        overlap = set(first_names) & set(second_names)
        assert len(overlap) == 0, f"Refresh returned same items: {overlap}"

    def test_cuisine_preference_bonus(self, diabetic_patient_id):
        # Diabetic patient has South Indian preference. Verify at least 1 South Indian dish appears in top 5
        pid = diabetic_patient_id["patient_id"]
        r = requests.post(f"{API}/recommendations",
                          json={"patient_id": pid, "meal_type": "Breakfast", "exclude_foods": []},
                          timeout=30)
        assert r.status_code == 200
        recs = r.json()["recommendations"]
        # Verify score reflects cuisine bonus (South Indian cuisine should rank higher on avg)
        south_indian_in_top = any("south indian" in (rec.get("cuisine") or "").lower() for rec in recs)
        assert south_indian_in_top, f"No South Indian in top 5: {[(r['food_name'], r.get('cuisine')) for r in recs]}"


# --------- Meal tracking + dashboard ---------
class TestMealTrackingAndDashboard:
    def test_track_meal_and_dashboard_updates(self, diabetic_patient_id):
        pid = diabetic_patient_id["patient_id"]
        # Get dashboard BEFORE tracking
        r_before = requests.get(f"{API}/patients/{pid}/dashboard", timeout=15)
        assert r_before.status_code == 200
        before = r_before.json()
        before_remaining_cal = before["today"]["remaining"]["calories"]
        before_meals = before["today"]["meals_completed"]

        # Track meal
        meal = {
            "patient_id": pid,
            "meal_type": "Breakfast",
            "food_name": "TEST Meal",
            "calories": 300.0,
            "protein_g": 15.0,
            "fiber_g": 5.0,
            "fat_g": 8.0,
            "carbs_g": 40.0,
            "consumed_at": "2026-01-15T08:00:00Z"
        }
        r = requests.post(f"{API}/meals/track", json=meal, timeout=15)
        assert r.status_code == 200
        assert r.json()["success"] is True

        # Dashboard AFTER
        r_after = requests.get(f"{API}/patients/{pid}/dashboard", timeout=15)
        assert r_after.status_code == 200
        after = r_after.json()
        assert after["today"]["meals_completed"] == before_meals + 1
        assert after["today"]["remaining"]["calories"] == before_remaining_cal - 300
        assert after["today"]["consumed"]["protein_g"] >= 15
        # Structure checks
        assert "patient" in after
        assert "nutrition_profile" in after
