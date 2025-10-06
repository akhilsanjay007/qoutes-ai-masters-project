import json
import os
import random
from typing import Any, Dict, Generator, Iterable, List, Optional, Tuple

from fastapi import Body, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from app.config import SETTINGS
from app.orchestrator import Orchestrator


def _normalize_str(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    lowered = value.strip().lower()
    return lowered if lowered else None


def _categories_to_list(raw_categories: Any) -> List[str]:
    if raw_categories is None:
        return []
    if isinstance(raw_categories, list):
        return [c.strip() for c in raw_categories if isinstance(c, str) and c.strip()]
    if isinstance(raw_categories, str):
        # Common delimiters observed in public datasets
        parts: List[str] = []
        for delim in ["|", ",", ";"]:
            if delim in raw_categories:
                parts = [p.strip() for p in raw_categories.split(delim)]
                break
        if not parts:
            parts = [raw_categories.strip()]
        return [p for p in parts if p]
    return []


def _record_matches(
    rec: Dict[str, Any],
    *,
    tradition: Optional[str],
    category: Optional[str],
    author: Optional[str],
) -> bool:
    if tradition:
        rec_trad = _normalize_str(rec.get("tradition"))
        if rec_trad != _normalize_str(tradition):
            return False

    if category:
        wanted = _normalize_str(category)
        cats = [c.strip().lower() for c in _categories_to_list(rec.get("categories"))]
        if wanted not in cats:
            return False

    if author:
        rec_author = _normalize_str(rec.get("author"))
        if rec_author != _normalize_str(author):
            return False

    return True


def _iter_jsonl(path: str) -> Generator[Dict[str, Any], None, None]:
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                # Skip malformed lines
                continue


def _reservoir_sample(
    iterable: Iterable[Dict[str, Any]],
    *,
    k: int,
    predicate,
) -> List[Dict[str, Any]]:
    sample: List[Dict[str, Any]] = []
    m = 0
    for item in iterable:
        if not predicate(item):
            continue
        m += 1
        if len(sample) < k:
            sample.append(item)
        else:
            j = random.randint(0, m - 1)
            if j < k:
                sample[j] = item
    return sample


def _paginate_filtered(
    iterable: Iterable[Dict[str, Any]],
    *,
    page: int,
    page_size: int,
    predicate,
) -> Tuple[List[Dict[str, Any]], int]:
    assert page >= 1 and page_size >= 1
    start_index = (page - 1) * page_size
    end_index = start_index + page_size
    results: List[Dict[str, Any]] = []
    total_matching = 0
    for rec in iterable:
        if not predicate(rec):
            continue
        if total_matching >= start_index and total_matching < end_index:
            results.append(rec)
        total_matching += 1
    return results, total_matching


app = FastAPI(title="Quotes API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.post("/api/rag")
def rag_answer(
    payload: Dict[str, Any] = Body(..., example={"query": "How to cope with grief?", "top_k": 3}),
) -> Dict[str, Any]:
    query = (payload or {}).get("query")
    if not isinstance(query, str) or not query.strip():
        raise HTTPException(status_code=400, detail="Missing 'query' in request body")

    top_k_override = (payload or {}).get("top_k")
    try:
        orch = Orchestrator(top_k=int(top_k_override)) if top_k_override else Orchestrator()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Orchestrator init failed: {exc}")

    try:
        result = orch.answer(query)
        return result
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"RAG pipeline error: {exc}")


@app.get("/api/quotes/random")
def random_quotes(
    count: int = Query(10, ge=1, le=50),
    tradition: Optional[str] = Query(None, description="Exact match, case-insensitive"),
    category: Optional[str] = Query(None, description="Exact match against categories"),
) -> Dict[str, Any]:
    data_path = str(SETTINGS.paths.quotes_dataset)
    if not os.path.exists(data_path):
        raise HTTPException(status_code=500, detail=f"Quotes dataset not found at {data_path}")

    predicate = lambda rec: _record_matches(rec, tradition=tradition, category=category, author=None)
    sample = _reservoir_sample(_iter_jsonl(data_path), k=count, predicate=predicate)

    return {"count": len(sample), "items": sample}


@app.get("/api/quotes")
def list_quotes(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    tradition: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    author: Optional[str] = Query(None),
) -> Dict[str, Any]:
    data_path = str(SETTINGS.paths.quotes_dataset)
    if not os.path.exists(data_path):
        raise HTTPException(status_code=500, detail=f"Quotes dataset not found at {data_path}")

    predicate = lambda rec: _record_matches(
        rec, tradition=tradition, category=category, author=author
    )

    items, total = _paginate_filtered(_iter_jsonl(data_path), page=page, page_size=page_size, predicate=predicate)
    has_next = page * page_size < total
    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "has_next": has_next,
        "items": items,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.api:app", host="127.0.0.1", port=8000, reload=True)


