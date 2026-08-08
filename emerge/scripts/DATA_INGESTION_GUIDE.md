# Data Ingestion Guide

## Overview
This script ingests your datasets into MongoDB and Neo4j for the Nutrition DNA system.

## Prerequisites

1. **Place CSV files in `/app/data/raw/`**:
   - `food_id_ingredients_data_1_Cleaned.csv`
   - `food_id_nutrients_data_2_Final.csv`
   - `Disease_Nutrition_Dataset_Mapped.csv`
   - `Disease_Nutrition_Dataset_Cleaned.csv`
   - `Cleaned_Medication_Food_Interactions (3).csv`
   - `Medication_Nutrient_Effects_Mapped.csv`
   - `Medication_Restrictions_Mapped.csv`
   - `Medical_Nutrition_Knowledge_Base.csv`

2. **Ensure databases are running**:
   ```bash
   # MongoDB should be running (already configured)
   # Neo4j should be configured in backend/.env
   ```

## Running the Ingestion

### Option 1: Direct Python execution
```bash
cd /app
python scripts/ingest_data.py
```

### Option 2: Via backend virtual environment
```bash
cd /app
source /root/.venv/bin/activate
python scripts/ingest_data.py
```

## What Gets Loaded

### MongoDB Collections
1. **food_ingredients** - Food-to-ingredient mappings
2. **food_nutrients** - Food-to-nutrient mappings with amounts
3. **disease_nutrition** - Disease-specific dietary recommendations
4. **disease_nutrition_clean** - Cleaned disease nutrition data
5. **medication_food_interactions** - Medication-food interaction warnings
6. **medication_nutrient_effects** - How medications affect nutrient absorption
7. **medication_restrictions** - Dietary restrictions per medication
8. **medical_knowledge_base** - General medical nutrition knowledge

### Neo4j Graph
- **Nodes**: Food, Ingredient, Nutrient
- **Relationships**: 
  - `(Food)-[:CONTAINS]->(Ingredient)`
  - `(Food)-[:HAS_NUTRIENT {amount, unit}]->(Nutrient)`

## Verification

After ingestion, verify data:

### MongoDB
```bash
mongosh
use nutrition_dna
db.food_ingredients.countDocuments()
db.food_nutrients.countDocuments()
```

### Neo4j
```cypher
MATCH (f:Food) RETURN count(f)
MATCH (i:Ingredient) RETURN count(i)
MATCH (n:Nutrient) RETURN count(n)
```

## After Ingestion

Once data is loaded, the system will:
1. Use real food data for recommendations (instead of mock data)
2. Apply actual disease-nutrition mappings
3. Check medication interactions
4. Calculate precise nutrient values

## Troubleshooting

### CSV Column Name Mismatches
The script handles common variations:
- `food_id` / `Food_ID`
- `food_name` / `Food_Name`
- `ingredient` / `Ingredient`

If your CSVs have different column names, update the script's column mappings.

### Neo4j Connection Issues
Ensure Neo4j credentials in `backend/.env` are correct:
```bash
NEO4J_URI=neo4j+s://your-instance.databases.neo4j.io
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your-password
```

### MongoDB Connection Issues
Check MongoDB is running:
```bash
sudo systemctl status mongod
```
