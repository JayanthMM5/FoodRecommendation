# Nutrition DNA — PRD

## Original Problem Statement
Build a Clinical Nutrition Recommendation System where every patient has a permanent nutrition profile. Patient registers once → system understands them → daily recommendations use stored profile without recomputing medical knowledge. Knowledge Engine only re-runs when diseases, medications, weight, age, or pregnancy status changes. Uses Food Knowledge Graph, Vector DB for guidelines, and multi-factor food ranking. Phases 1–20 defined by user; user chose to start with Phases 1–6 MVP, Patient role only, Claude Sonnet 4.6, and Neo4j.

## User Personas (implemented)
- **Patient** — registers, views dashboard, gets meal recommendations, tracks meals

## User Personas (deferred to later phases)
- **Doctor** — Phase 12
- **Hospital Admin** — Phase 13

## Core Requirements (static)
- One-time registration with permanent nutrition profile
- BMI auto-calculation
- AI Knowledge Engine that runs ONLY when clinical state changes
- Daily meal recommendations from stored profile
- Meal tracking with real-time nutrient progress
- Refresh recommendations without re-running Knowledge Engine

## Architecture Decisions
- Backend: FastAPI + Motor (async MongoDB)
- Frontend: React 19 + Shadcn/UI + Tailwind + Manrope/Figtree fonts
- LLM: Claude Sonnet 4.6 via EmergentIntegrations
- Recipe store: MongoDB (Neo4j was requested; user's Neo4j is a local instance not reachable from cloud, so MongoDB is the source of truth for recipes; Neo4j driver is initialized but unused)
- Design system: Organic & Earthy Medical Dashboard (primary #3B5A40, secondary #C07559)

## What's Been Implemented

### 2026-02-22 — Iteration 1: MVP Phases 1–6
- Multi-step patient registration (5 steps: Demographics, Lifestyle, Preferences, Medical, Goals)
- BMI auto-calculation
- Knowledge Engine using Claude Sonnet 4.6
- Permanent Nutrition Profile stored in MongoDB
- Daily meal recommendations (initial: mock data)
- Recommendation refresh (excludes prior)
- Meal tracking + daily consumption aggregation
- Patient dashboard with progress cards + meal cards
- Toaster notifications

### 2026-02-22 — Iteration 2: Real Clinical Data Integration
- Added `/admin/upload` page for CSV uploads
- Ingested 8 CSVs (1,232 documents total):
  - 692 recipes with 30+ nutrient columns + ingredients
  - 68 disease-nutrition mappings
  - 196 evidence-based clinical guidelines (ADA, WHO, AHA, KDIGO)
  - 147 medication-food interactions
  - 56 medication-nutrient effects
  - 73 medication restrictions
- Rewrote `/app/backend/engines.py` with:
  - `run_knowledge_engine()` — feeds real guidelines + disease effects + medication data into Claude prompt
  - `recommend_meals()` — queries real recipes, filters by diet/meal-type/allergies, ranks with multi-factor score (clinical 50% + nutrition 20% + preference 15% + availability 15%)
- Frontend dashboard now displays real recipes with cuisine badges + ingredient lists + warnings
- Fixed the missing-file bug: Medical_Nutrition_Knowledge_Base.csv (UTF-8 encoding issue) — downloaded, converted, ingested
- Verified by testing_agent: 14/14 backend tests pass, all frontend flows pass, zero critical/minor bugs

### 2026-02-22 — Iteration 3: Explanations + Normalization + History (Phases 9, 10-11, 14-16)
- **Explanation UI (Phase 9)**: New `/app/backend/explanation.py` `build_explanations()` — attaches evidence-backed reasons to each recommendation with source citations (ADA, AHA/ACC, WHO, etc.). Rendered on the dashboard via `RecommendationExplanation.jsx` with a "Recommended because" panel.
- **Medical Term Normalization (Phases 14-16)**: New `/app/backend/normalizer.py` with static alias table + LLM fallback. Maps "Sugar" → "Diabetes Type 2", "Glycomet" → "Metformin", "BP" → "Hypertension", "Ecosprin" → "Aspirin", etc. Runs at registration; stores both original and canonical forms.
- **Meal History + Weight + Compliance (Phases 10-11)**: New `/app/backend/history.py` with 4 endpoints (`/meal-history`, `/weight`, `/weight-trend`, `/compliance`). Frontend components: `MealHistoryTimeline.jsx` (7-day timeline), `WeightTrendCard.jsx` (Recharts line chart + Log Weight dialog), `ComplianceCard.jsx` (7-day compliance % + streak).
- Fixed non-ASCII citation encoding artifacts (`\x97`, `\x92`) permanently in ingest_data.py.
- Fixed BMI badge contrast on dashboard header.
- Verified by testing_agent (iteration_2.json): 28/28 tests pass (14 new + 14 regression), 0 critical bugs.

## Backlog

### P0 (blocking real usage)
- None currently

### P1 (high value, planned soon)
- **Phase 7**: Move recipes to a Neo4j Food Knowledge Graph (Food→Ingredient→Nutrient→Cuisine→MealType→DietType), so multi-hop queries like "recipes containing X but not containing Y with high protein" are natural. Requires cloud Neo4j (Aura) since user's local Neo4j is unreachable.
- **Phase 8**: Better food ranking — currently uses substring matching on nutrient columns; switch to strict column map + normalize nutrition scores per meal type.
- **Phase 9**: Recommendation explanation UI — surface the guidelines and the source citations (already in `medical_knowledge_base`) when a food is recommended.
- **Phase 10**: Full history dashboard — accepted vs rejected, compliance, weight trend.
- **Phase 14–16**: Disease + medication normalization via vector search (Glycomet → Metformin, Sugar → Diabetes Type 2). Currently uses substring `$regex` matching.

### P2 (nice to have)
- **Phase 12**: Doctor dashboard + Approve/Reject/Modify recommendations
- **Phase 13**: Hospital admin (foods, guidelines, disease/medication DB CRUD)
- **Phase 17**: Conflict resolution engine (CKD + Hypertension + Anemia — iron up vs potassium down)
- **Phase 18**: Preference learning (patient rejected Oats 5 times → deprioritize)
- **Phase 19**: Notifications (breakfast reminder, meds reminder, water)
- Client-side required-field validation on registration form
- Cache Knowledge Engine result per (diseases, medications, activity, goal, gender, bmi_bucket) — saves LLM tokens
- Upload size limit on `/api/admin/upload-multiple` (currently unlimited)
- Migrate FastAPI startup/shutdown events → lifespan context

## Next Tasks (recommended order)
1. Wire cloud Neo4j (Aura) and migrate recipes → Phase 7
2. Recommendation explanation UI with real guideline citations → Phase 9
3. Full meal history + weight trend on dashboard → Phase 10–11
4. Disease/medication normalization (vector search) → Phase 14–16
