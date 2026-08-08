from fastapi import APIRouter, UploadFile, File, HTTPException
from typing import List
import pandas as pd
import io
import os
from pathlib import Path

upload_router = APIRouter(prefix="/api/admin")

DATA_DIR = Path("/app/data/raw")
DATA_DIR.mkdir(parents=True, exist_ok=True)

@upload_router.post("/upload-dataset")
async def upload_dataset(file: UploadFile = File(...)):
    """Upload a CSV dataset file"""
    
    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="Only CSV files are allowed")
    
    # Save file
    file_path = DATA_DIR / file.filename
    
    contents = await file.read()
    
    # Validate it's a valid CSV
    try:
        df = pd.read_csv(io.BytesIO(contents))
        rows = len(df)
        cols = len(df.columns)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid CSV file: {str(e)}")
    
    # Save to disk
    with open(file_path, 'wb') as f:
        f.write(contents)
    
    return {
        "success": True,
        "filename": file.filename,
        "rows": rows,
        "columns": cols,
        "column_names": list(df.columns),
        "message": f"File saved to {file_path}. Run ingestion script to load into database."
    }

@upload_router.post("/upload-multiple")
async def upload_multiple_datasets(files: List[UploadFile] = File(...)):
    """Upload multiple CSV files at once"""
    
    results = []
    
    for file in files:
        if not file.filename.endswith('.csv'):
            results.append({
                "filename": file.filename,
                "success": False,
                "error": "Only CSV files allowed"
            })
            continue
        
        try:
            contents = await file.read()
            df = pd.read_csv(io.BytesIO(contents))
            
            file_path = DATA_DIR / file.filename
            with open(file_path, 'wb') as f:
                f.write(contents)
            
            results.append({
                "filename": file.filename,
                "success": True,
                "rows": len(df),
                "columns": len(df.columns)
            })
        except Exception as e:
            results.append({
                "filename": file.filename,
                "success": False,
                "error": str(e)
            })
    
    return {
        "uploaded": len([r for r in results if r["success"]]),
        "failed": len([r for r in results if not r["success"]]),
        "details": results,
        "message": "Files uploaded. Run 'python /app/scripts/ingest_data.py' to load into database."
    }

@upload_router.get("/datasets")
async def list_datasets():
    """List all uploaded datasets"""
    
    files = []
    for file_path in DATA_DIR.glob("*.csv"):
        try:
            df = pd.read_csv(file_path)
            files.append({
                "filename": file_path.name,
                "size_kb": file_path.stat().st_size / 1024,
                "rows": len(df),
                "columns": len(df.columns),
                "column_names": list(df.columns)[:10]  # First 10 columns
            })
        except Exception:
            files.append({
                "filename": file_path.name,
                "size_kb": file_path.stat().st_size / 1024,
                "error": "Could not read file"
            })
    
    return {
        "count": len(files),
        "files": files
    }
