# Nutrition DNA - Clinical Nutrition Recommendation System

## Overview
A patient-centered nutrition platform where patients register once, and the system creates a **permanent nutrition profile** based on their medical conditions, medications, BMI, lifestyle, and goals. The system uses AI (Claude Sonnet 4.6) to generate personalized nutrition targets and provides daily meal recommendations.

## MVP Features (Phases 1-6)

### ✅ PHASE 1: Patient Registration
- Multi-step registration form with 5 steps:
  1. Personal Information (name, age, gender, height, weight, DOB, phone, email)
  2. Lifestyle (activity level, smoking, alcohol)
  3. Preferences (diet type, cuisine preferences)
  4. Medical (diseases, medications, allergies)
  5. Goals (weight loss/gain/maintenance)

### ✅ PHASE 2: Patient Nutrition Profile
- **Permanent Profile Storage**: Stores calculated nutrition targets
- Daily calories, protein, fiber, fat, carbs
- Micronutrients (iron, calcium, vitamin D, B12, sodium, potassium)
- Medication effects and dietary restrictions

### ✅ PHASE 3: Knowledge Engine
- Powered by **Claude Sonnet 4.6**
- Analyzes: Disease + Medication + BMI + Lifestyle + Goals
- Generates clinical nutrition targets based on WHO, ADA, ICMR guidelines
- **Runs ONLY when health data changes** (not every meal request)

### ✅ PHASE 4: Daily Recommendation Engine
- Loads stored patient profile (no recalculation)
- Calculates remaining nutrients for the day
- Ranks foods by:
  - Clinical match (disease/medication compatibility)
  - Nutritional fit (remaining daily needs)
  - Preference match (diet type, cuisine)
  - Diversity score
- Returns top 5 recommendations with explanation

### ✅ PHASE 5: Refresh Recommendations
- Same nutrition target
- Excludes previously recommended foods
- Provides variety without recalculating profile

### ✅ PHASE 6: Meal Tracking
- Track breakfast, lunch, dinner consumption
- Real-time progress updates (calories, protein, fiber, fat, carbs)
- Daily consumption reset at midnight
- Visual progress bars for each nutrient

## Tech Stack

### Backend
- **FastAPI** - High-performance Python web framework
- **MongoDB** - Patient data, nutrition profiles, meal history
- **Neo4j** - Food knowledge graph (integrated, ready for data)
- **Claude Sonnet 4.6** - AI Knowledge Engine
- **EmergentIntegrations** - LLM integration library

### Frontend
- **React 19** - Modern UI library
- **Shadcn/UI** - Beautiful, accessible components
- **Tailwind CSS** - Utility-first styling
- **Manrope + Figtree** - Custom typography
- **Lucide Icons** - Clean, modern iconography

### Design System
- **Theme**: Organic & Earthy Medical Dashboard
- **Colors**: 
  - Primary: #3B5A40 (forest green)
  - Secondary: #C07559 (terracotta)
  - Background: #F7F8F6 (warm grey)
- **Layout**: High-density Bento grid for data visualization
- **Components**: Flat surfaces with 1px borders, minimal shadows

## API Endpoints

### Patient Management
```
POST   /api/patients/register          - Register new patient
GET    /api/patients/{id}              - Get patient details
GET    /api/patients/{id}/nutrition-profile - Get nutrition profile
GET    /api/patients/{id}/dashboard    - Get complete dashboard
```

### Recommendations
```
POST   /api/recommendations            - Get meal recommendations
POST   /api/recommendations/refresh    - Refresh recommendations
```

### Meal Tracking
```
POST   /api/meals/track                - Track consumed meal
```

## Database Schema

### MongoDB Collections
1. **patients** - Patient demographics and medical info
2. **nutrition_profiles** - Permanent nutrition targets
3. **meal_history** - All consumed meals
4. **daily_consumption** - Today's nutrient totals
5. **recommendation_history** - Past recommendations

### Neo4j Graph (Ready for Data)
- **Nodes**: Foods, Ingredients, Nutrients, Recipes, Cuisines, MealTypes
- **Relationships**: USES, HAS_NUTRIENT, HAS_CUISINE, FOR_MEAL_TYPE
- Currently using mock data; ready for real food database

## Key Innovations

1. **One-Time Profile Generation**: Knowledge Engine runs ONCE at registration, not every meal
2. **Permanent Nutrition DNA**: Patient profile becomes their "nutrition fingerprint"
3. **Smart Recommendations**: Based on stored profile + remaining daily nutrients
4. **Clinical Intelligence**: AI explains WHY each food is recommended
5. **Efficient Refresh**: New recommendations without re-analyzing health data

## Environment Variables

### Backend (.env)
```bash
MONGO_URL=mongodb://localhost:27017
DB_NAME=nutrition_dna
EMERGENT_LLM_KEY=sk-emergent-xxxxx
NEO4J_URI=neo4j+s://your-neo4j-instance.io
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your-password
NEO4J_DATABASE=neo4j
CORS_ORIGINS=*
```

### Frontend (.env)
```bash
REACT_APP_BACKEND_URL=https://your-app.preview.emergentagent.com
```

## Running Locally

### Backend
```bash
cd /app/backend
pip install -r requirements.txt
sudo supervisorctl restart backend
```

### Frontend
```bash
cd /app/frontend
yarn install
sudo supervisorctl restart frontend
```

## Testing

### Register Patient
```bash
curl -X POST https://your-app.preview.emergentagent.com/api/patients/register \
  -H "Content-Type: application/json" \
  -d '{
    "name": "John Doe",
    "age": 35,
    "gender": "Male",
    "height": 175,
    "weight": 80,
    "dob": "1989-05-15",
    "phone": "+1234567890",
    "email": "john@example.com",
    "activity_level": "Moderate",
    "smoking": false,
    "alcohol": false,
    "diet_type": "Vegetarian",
    "cuisine_preferences": ["Indian", "Mediterranean"],
    "meal_preferences": [],
    "diseases": ["Type 2 Diabetes"],
    "medications": ["Metformin"],
    "allergies": [],
    "health_goal": "Weight Loss"
  }'
```

### Get Recommendations
```bash
curl -X POST https://your-app.preview.emergentagent.com/api/recommendations \
  -H "Content-Type: application/json" \
  -d '{
    "patient_id": "P20260722081345",
    "meal_type": "Breakfast",
    "exclude_foods": []
  }'
```

## Next Steps (Phases 7-20)

### Data Enhancement
- [ ] Upload food/nutrition datasets
- [ ] Populate Neo4j with real food knowledge graph
- [ ] Add disease guidelines database
- [ ] Add medication database

### Phase 7: Food Knowledge Graph
- [ ] Implement comprehensive food relationships in Neo4j
- [ ] Add ingredients, cooking methods, allergens
- [ ] Build food category hierarchy

### Phase 8: Advanced Ranking
- [ ] Implement multi-factor scoring algorithm
- [ ] Add history-based diversity penalty
- [ ] Integrate availability tracking

### Phase 9: Explanation Engine
- [ ] Generate detailed recommendation rationales
- [ ] Show medication compatibility
- [ ] Explain clinical benefits

### Phase 10-11: History & Dashboards
- [ ] Comprehensive meal history with compliance tracking
- [ ] Doctor dashboard for patient management
- [ ] Weight trend analysis

### Phase 12-14: AI Knowledge Layer
- [ ] Disease normalization with vector search
- [ ] Medication normalization
- [ ] Conflict resolution engine for multiple conditions

### Phase 15-20: Advanced Features
- [ ] Preference learning from rejections
- [ ] Notifications and reminders
- [ ] Multi-role support (Patient, Doctor, Admin)
- [ ] Hospital admin panel

## Contributing
This is an MVP. To extend:
1. Add real food data to Neo4j
2. Implement advanced ranking algorithms
3. Build doctor and admin interfaces
4. Add vector database for guideline search

## License
MIT
