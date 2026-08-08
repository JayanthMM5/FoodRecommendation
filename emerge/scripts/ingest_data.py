"""
Data ingestion script for Nutrition DNA.
Loads real datasets into MongoDB with proper schema alignment.
"""
import pandas as pd
import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
import os
from dotenv import load_dotenv
from pathlib import Path
import logging
import re
import sys

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

ROOT_DIR = Path(__file__).parent.parent
load_dotenv(ROOT_DIR / 'backend' / '.env')

# Get MongoDB URL with fallback
MONGO_URL = os.environ.get('MONGO_URL', 'mongodb://localhost:27017')
DB_NAME = os.environ.get('DB_NAME', 'nutrition_dna')

logger.info(f"Using MongoDB URL: {MONGO_URL[:50]}...")

# Try to connect with timeout
try:
    mongo_client = AsyncIOMotorClient(MONGO_URL, serverSelectionTimeoutMS=5000)
    db = mongo_client[DB_NAME]
    logger.info("✅ MongoDB client created")
except Exception as e:
    logger.error(f"❌ Failed to create MongoDB client: {e}")
    logger.info("💡 Make sure MongoDB is running and MONGO_URL is correct")
    sys.exit(1)

DATA_DIR = ROOT_DIR / 'data' / 'raw'


def clean_dict(record):
    """Replace NaN with None and strip non-ASCII control chars for MongoDB compatibility"""
    def _clean(v):
        if isinstance(v, str):
            v = v.replace('\x97', '—').replace('\x96', '–').replace('\x92', "'").replace('\x93', '"').replace('\x94', '"')
            v = re.sub(r'[\x80-\x9F]', '', v)
        return v
    return {k: (None if pd.isna(v) else _clean(v)) for k, v in record.items()}


async def test_connection():
    """Test if MongoDB is reachable"""
    try:
        await mongo_client.admin.command('ping')
        logger.info("✅ MongoDB connection successful!")
        return True
    except Exception as e:
        logger.error(f"❌ MongoDB connection failed: {e}")
        logger.info("💡 Please check:")
        logger.info("   1. MongoDB is running")
        logger.info("   2. MONGO_URL in .env is correct")
        logger.info("   3. Network/firewall allows connection")
        return False


async def load_recipes():
    """Load recipes with full nutrition data - the CORE food catalog"""
    logger.info("Loading recipes with nutrition data...")

    nutrients_file = DATA_DIR / 'food_id_nutrients_data_2_Final.csv'
    ingredients_file = DATA_DIR / 'food_id_ingredients_data_1_Cleaned.csv'

    if not nutrients_file.exists():
        logger.error(f"❌ Missing: {nutrients_file}")
        logger.info("💡 Make sure your CSV files are in: " + str(DATA_DIR))
        return 0

    df_nutrients = pd.read_csv(nutrients_file)
    logger.info(f"Loaded {len(df_nutrients)} recipes with nutrition data")

    # Load ingredients and merge
    ingredients_map = {}
    if ingredients_file.exists():
        df_ingredients = pd.read_csv(ingredients_file)
        for _, row in df_ingredients.iterrows():
            recipe_id = row['Recipe_ID']
            ingredients = str(row['Ingredients']).split(';') if pd.notna(row['Ingredients']) else []
            ingredients_map[recipe_id] = [i.strip() for i in ingredients]
        logger.info(f"Loaded ingredients for {len(ingredients_map)} recipes")

    # Build enriched recipe documents
    recipes = []
    for _, row in df_nutrients.iterrows():
        recipe = clean_dict(row.to_dict())
        recipe_id = recipe.get('Recipe ID')
        recipe['ingredients'] = ingredients_map.get(recipe_id, [])
        recipe['recipe_id'] = recipe_id
        recipe['recipe_name'] = recipe.get('Recipe Name')
        recipe['diet_type'] = recipe.get('Veg NonVeg')
        recipe['meal_type'] = recipe.get('Meal Type')
        recipe['cuisine'] = recipe.get('Cuisine')
        recipes.append(recipe)

    await db.recipes.delete_many({})
    if recipes:
        await db.recipes.insert_many(recipes)
        await db.recipes.create_index("recipe_id")
        await db.recipes.create_index("meal_type")
        await db.recipes.create_index("diet_type")
        logger.info(f"✓ Stored {len(recipes)} recipes with full nutrition + ingredients")
    
    return len(recipes)


async def load_disease_nutrition():
    """Load disease-specific nutrient recommendations"""
    logger.info("Loading disease-nutrition mappings...")

    disease_file = DATA_DIR / 'Disease_Nutrition_Dataset_Mapped.csv'
    if not disease_file.exists():
        logger.warning(f"⚠️ Missing: {disease_file}")
        return 0

    df = pd.read_csv(disease_file)
    docs = []
    for _, row in df.iterrows():
        increase = str(row.get('Increase_Nutrients', '')).split('\n') if pd.notna(row.get('Increase_Nutrients')) else []
        decrease = str(row.get('Decrease_Nutrients', '')).split('\n') if pd.notna(row.get('Decrease_Nutrients')) else []
        docs.append({
            'disease': str(row['Disease']).strip(),
            'disease_lower': str(row['Disease']).strip().lower(),
            'category': row.get('Category'),
            'increase_nutrients': [n.strip() for n in increase if n.strip()],
            'decrease_nutrients': [n.strip() for n in decrease if n.strip()]
        })

    await db.disease_nutrition.delete_many({})
    if docs:
        await db.disease_nutrition.insert_many(docs)
        await db.disease_nutrition.create_index("disease_lower")
        logger.info(f"✓ Stored {len(docs)} disease-nutrition mappings")
    
    return len(docs)


async def load_medical_knowledge():
    """Load evidence-based clinical guidelines"""
    logger.info("Loading medical knowledge base...")

    kb_file = DATA_DIR / 'Medical_Nutrition_Knowledge_Base.csv'
    if not kb_file.exists():
        logger.warning(f"⚠️ Missing: {kb_file}")
        return 0

    df = pd.read_csv(kb_file)
    docs = []
    for _, row in df.iterrows():
        doc = clean_dict(row.to_dict())
        doc['disease_lower'] = str(row.get('Disease', '')).strip().lower()
        doc['nutrient_lower'] = str(row.get('Nutrient', '')).strip().lower()
        docs.append(doc)

    await db.medical_knowledge_base.delete_many({})
    if docs:
        await db.medical_knowledge_base.insert_many(docs)
        await db.medical_knowledge_base.create_index("disease_lower")
        logger.info(f"✓ Stored {len(docs)} clinical guidelines")
    
    return len(docs)


async def load_medication_data():
    """Load medication interactions, effects, and restrictions"""
    logger.info("Loading medication data...")

    total_docs = 0

    # Food interactions
    med_food_file = DATA_DIR / 'Cleaned_Medication_Food_Interactions (3).csv'
    if med_food_file.exists():
        df = pd.read_csv(med_food_file)
        docs = []
        for _, row in df.iterrows():
            doc = clean_dict(row.to_dict())
            doc['medication_lower'] = str(row.get('Medication', '')).strip().lower()
            docs.append(doc)
        await db.medication_food_interactions.delete_many({})
        if docs:
            await db.medication_food_interactions.insert_many(docs)
            await db.medication_food_interactions.create_index("medication_lower")
            logger.info(f"✓ Stored {len(docs)} medication-food interactions")
            total_docs += len(docs)

    # Nutrient effects
    med_nutrient_file = DATA_DIR / 'Medication_Nutrient_Effects_Mapped.csv'
    if med_nutrient_file.exists():
        df = pd.read_csv(med_nutrient_file)
        docs = []
        for _, row in df.iterrows():
            doc = clean_dict(row.to_dict())
            doc['medication_lower'] = str(row.get('Medication', '')).strip().lower()
            docs.append(doc)
        await db.medication_nutrient_effects.delete_many({})
        if docs:
            await db.medication_nutrient_effects.insert_many(docs)
            await db.medication_nutrient_effects.create_index("medication_lower")
            logger.info(f"✓ Stored {len(docs)} medication-nutrient effects")
            total_docs += len(docs)

    # Restrictions
    med_restrict_file = DATA_DIR / 'Medication_Restrictions_Mapped.csv'
    if med_restrict_file.exists():
        df = pd.read_csv(med_restrict_file)
        docs = []
        for _, row in df.iterrows():
            restricted = str(row.get('Restricted_Nutrients', '')).split(';') if pd.notna(row.get('Restricted_Nutrients')) else []
            docs.append({
                'medication': str(row['Medication']).strip(),
                'medication_lower': str(row['Medication']).strip().lower(),
                'restricted_nutrients': [n.strip() for n in restricted if n.strip()]
            })
        await db.medication_restrictions.delete_many({})
        if docs:
            await db.medication_restrictions.insert_many(docs)
            await db.medication_restrictions.create_index("medication_lower")
            logger.info(f"✓ Stored {len(docs)} medication restrictions")
            total_docs += len(docs)

    return total_docs


async def main():
    logger.info("=" * 60)
    logger.info("Starting Nutrition DNA data ingestion...")
    logger.info("=" * 60)

    # First test connection
    if not await test_connection():
        logger.error("❌ Cannot proceed without MongoDB connection")
        return

    try:
        recipes_count = await load_recipes()
        disease_count = await load_disease_nutrition()
        medical_count = await load_medical_knowledge()
        medication_count = await load_medication_data()

        logger.info("\n" + "=" * 60)
        logger.info("✓ DATA INGESTION COMPLETE")
        logger.info("=" * 60)

        summary = [
            ("recipes", recipes_count),
            ("disease_nutrition", disease_count),
            ("medical_knowledge_base", medical_count),
            ("medication_food_interactions", await db.medication_food_interactions.count_documents({}) if 'medication_food_interactions' in await db.list_collection_names() else 0),
            ("medication_nutrient_effects", await db.medication_nutrient_effects.count_documents({}) if 'medication_nutrient_effects' in await db.list_collection_names() else 0),
            ("medication_restrictions", await db.medication_restrictions.count_documents({}) if 'medication_restrictions' in await db.list_collection_names() else 0),
        ]

        logger.info("\nCollection Summary:")
        for name, count in summary:
            logger.info(f"  {name}: {count} documents")

    except Exception as e:
        logger.exception(f"❌ Error: {e}")
        raise
    finally:
        mongo_client.close()


if __name__ == "__main__":
    asyncio.run(main())