"""Diagnostic endpoints to check file system access and volume mounts."""
from pathlib import Path
from fastapi import APIRouter
from typing import Dict, Any
import os

router = APIRouter()


@router.get("/diagnostics/filesystem")
async def check_filesystem() -> Dict[str, Any]:
    """Check file system access and volume mounts."""
    results = {
        "mount_points": {},
        "environment_variables": {},
        "file_checks": {},
    }
    
    # Check mount points
    mount_points = ["/mnt/data", "/mnt/chroma", "/app/data", "/app/chroma"]
    for mount in mount_points:
        path = Path(mount)
        results["mount_points"][mount] = {
            "exists": path.exists(),
            "is_dir": path.is_dir() if path.exists() else None,
            "is_file": path.is_file() if path.exists() else None,
            "readable": os.access(mount, os.R_OK) if path.exists() else None,
            "writable": os.access(mount, os.W_OK) if path.exists() else None,
        }
        if path.exists() and path.is_dir():
            try:
                files = list(path.iterdir())
                results["mount_points"][mount]["contents"] = [str(f.name) for f in files[:10]]
            except Exception as e:
                results["mount_points"][mount]["error"] = str(e)
    
    # Check environment variables
    env_vars = ["QUOTES_DATA_PATH", "CHROMA_DB_DIR", "PORT"]
    for var in env_vars:
        results["environment_variables"][var] = os.getenv(var)
    
    # Check specific file paths
    quotes_path = os.getenv("QUOTES_DATA_PATH", "/mnt/data/quotes.jsonl")
    chroma_dir = os.getenv("CHROMA_DB_DIR", "/mnt/chroma/quotes")
    
    quotes_file = Path(quotes_path)
    chroma_path = Path(chroma_dir)
    
    results["file_checks"]["quotes.jsonl"] = {
        "path": str(quotes_file),
        "exists": quotes_file.exists(),
        "is_file": quotes_file.is_file() if quotes_file.exists() else None,
        "readable": os.access(quotes_path, os.R_OK) if quotes_file.exists() else None,
        "size": quotes_file.stat().st_size if quotes_file.exists() else None,
    }
    
    results["file_checks"]["chroma_db"] = {
        "path": str(chroma_path),
        "exists": chroma_path.exists(),
        "is_dir": chroma_path.is_dir() if chroma_path.exists() else None,
        "readable": os.access(chroma_dir, os.R_OK) if chroma_path.exists() else None,
    }
    
    if chroma_path.exists() and chroma_path.is_dir():
        try:
            files = list(chroma_path.iterdir())
            results["file_checks"]["chroma_db"]["contents"] = [str(f.name) for f in files[:10]]
        except Exception as e:
            results["file_checks"]["chroma_db"]["error"] = str(e)
    
    # Check parent directories
    quotes_parent = quotes_file.parent
    results["file_checks"]["quotes_parent"] = {
        "path": str(quotes_parent),
        "exists": quotes_parent.exists(),
        "is_dir": quotes_parent.is_dir() if quotes_parent.exists() else None,
        "contents": [str(f.name) for f in quotes_parent.iterdir()] if quotes_parent.exists() and quotes_parent.is_dir() else None,
    }
    
    return results

