from collections import defaultdict
from typing import Any, Dict, Optional

from cachetools import TTLCache
from fastapi import APIRouter, HTTPException, Query, Response

from app.config import SETTINGS
from app.models.schemas import (
    QuoteListResponse,
    RandomQuotesResponse,
    TraditionsResponse,
    CategoriesResponse,
    AuthorsResponse,
)
from app.services.dataset import get_dataset
from app.services.quotes_utils import (
    categories_to_list,
    etag_for_payload,
    normalize_str,
    paginate_filtered,
    record_matches,
    record_contains_query,
    reservoir_sample,
    compute_category_counts,
    compute_author_counts,
)


router = APIRouter()


_cache_traditions = TTLCache(maxsize=1, ttl=3600)
_cache_random = TTLCache(maxsize=256, ttl=30)
_cache_list = TTLCache(maxsize=256, ttl=30)
_cache_categories = TTLCache(maxsize=256, ttl=300)
_cache_authors = TTLCache(maxsize=256, ttl=300)

# Cached counts keyed by dataset identity (we reuse get_dataset memory, but we
# also store computed maps to avoid recomputation on every request)
_counts_cache: Dict[str, Any] = {}


@router.get("/traditions", response_model=TraditionsResponse)
async def list_traditions(response: Response) -> Dict[str, Any]:
    data = get_dataset()
    if not data:
        raise HTTPException(status_code=500, detail=f"Quotes dataset not found at {SETTINGS.paths.quotes_dataset}")

    cached = _cache_traditions.get("traditions")
    if cached is not None:
        response.headers["Cache-Control"] = "public, max-age=3600"
        response.headers["ETag"] = etag_for_payload(cached)
        return {"items": cached}

    uniques: Dict[str, str] = {}
    for rec in data:
        raw = rec.get("tradition")
        if not isinstance(raw, str):
            continue
        norm = normalize_str(raw)
        if not norm:
            continue
        if norm not in uniques:
            uniques[norm] = raw.strip()

    items = sorted(uniques.values(), key=lambda s: s.lower())
    _cache_traditions["traditions"] = items
    response.headers["Cache-Control"] = "public, max-age=3600"
    response.headers["ETag"] = etag_for_payload(items)
    return {"items": items}


@router.get("/quotes/random", response_model=RandomQuotesResponse)
async def random_quotes(
    response: Response,
    count: int = Query(10, ge=1, le=50),
    tradition: Optional[str] = Query(None, description="Exact match, case-insensitive"),
    category: Optional[str] = Query(None, description="Exact match against categories"),
) -> Dict[str, Any]:
    data = get_dataset()
    if not data:
        raise HTTPException(status_code=500, detail=f"Quotes dataset not found at {SETTINGS.paths.quotes_dataset}")

    key = f"{count}:{normalize_str(tradition)}:{normalize_str(category)}"
    cached = _cache_random.get(key)
    if cached is not None:
        response.headers["Cache-Control"] = "public, max-age=30"
        response.headers["ETag"] = etag_for_payload(cached)
        return cached

    predicate = lambda rec: record_matches(rec, tradition=tradition, category=category, author=None)
    sample = reservoir_sample(data, k=count, predicate=predicate)
    result = {"count": len(sample), "items": sample}
    _cache_random[key] = result
    response.headers["Cache-Control"] = "public, max-age=30"
    response.headers["ETag"] = etag_for_payload(result)
    return result


@router.get("/categories", response_model=CategoriesResponse)
async def list_categories(
    response: Response,
    q: Optional[str] = Query(None, description="Substring search, case-insensitive"),
    tradition: Optional[str] = Query(None, description="Limit categories to a tradition"),
    min_count: int = Query(5, ge=1, le=1000),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0, le=5000),
):
    data = get_dataset()
    if not data:
        raise HTTPException(status_code=500, detail=f"Quotes dataset not found at {SETTINGS.paths.quotes_dataset}")

    q_norm = normalize_str(q) or None
    trad_norm = normalize_str(tradition) or None
    cache_key = f"{q_norm}:{trad_norm}:{min_count}:{limit}:{offset}"

    cached = _cache_categories.get(cache_key)
    if cached is not None:
        response.headers["Cache-Control"] = "public, max-age=300"
        response.headers["ETag"] = etag_for_payload(cached)
        return cached

    # Build or reuse counts for this dataset resident in memory
    # We use the id() of the data list as a simple identity; get_dataset returns
    # a new list when the file changes (mtime-based invalidation)
    dataset_id = str(id(data))
    counts_entry = _counts_cache.get(dataset_id)
    if counts_entry is None:
        global_counts, per_trad_counts = compute_category_counts(data)
        counts_entry = {"global": global_counts, "per_trad": per_trad_counts}
        _counts_cache.clear()  # Invalidate old datasets
        _counts_cache[dataset_id] = counts_entry

    global_counts = counts_entry["global"]
    per_trad_counts = counts_entry["per_trad"]

    # Pick the source map
    source_map: Dict[str, int]
    if trad_norm and trad_norm in per_trad_counts:
        source_map = per_trad_counts[trad_norm]
    elif trad_norm:
        source_map = {}
    else:
        source_map = global_counts

    # Apply filters
    items = []
    for name, count in source_map.items():
        if count < min_count:
            continue
        if q_norm and q_norm not in name:
            continue
        items.append({"name": name, "count": count})

    # Sort by popular first, then name asc
    items.sort(key=lambda it: (-it["count"], it["name"]))

    total = len(items)
    sliced = items[offset : offset + limit]
    result = {"total": total, "items": sliced}
    _cache_categories[cache_key] = result
    response.headers["Cache-Control"] = "public, max-age=300"
    response.headers["ETag"] = etag_for_payload(result)
    return result


@router.get("/authors", response_model=AuthorsResponse)
async def list_authors(
    response: Response,
    q: Optional[str] = Query(None, description="Substring search, case-insensitive"),
    tradition: Optional[str] = Query(None, description="Scope by tradition"),
    category: Optional[str] = Query(None, description="Scope by category"),
    min_count: int = Query(2, ge=1, le=1000),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0, le=5000),
):
    data = get_dataset()
    if not data:
        raise HTTPException(status_code=500, detail=f"Quotes dataset not found at {SETTINGS.paths.quotes_dataset}")

    q_norm = normalize_str(q) or None
    trad_norm = normalize_str(tradition) or None
    cat_norm = normalize_str(category) or None

    cache_key = f"{q_norm}:{trad_norm}:{cat_norm}:{min_count}:{limit}:{offset}"
    cached = _cache_authors.get(cache_key)
    if cached is not None:
        response.headers["Cache-Control"] = "public, max-age=300"
        response.headers["ETag"] = etag_for_payload(cached)
        return cached

    dataset_id = str(id(data))
    counts_entry = _counts_cache.get(("authors", dataset_id))
    if counts_entry is None:
        global_counts, per_trad_counts = compute_author_counts(data)
        counts_entry = {"global": global_counts, "per_trad": per_trad_counts}
        # Do not clear category cache used by categories endpoint; use namespaced key
        _counts_cache[("authors", dataset_id)] = counts_entry

    global_counts = counts_entry["global"]
    per_trad_counts = counts_entry["per_trad"]

    # If category-scoped request, compute on demand and memoize briefly by dataset
    if cat_norm:
        cat_key = ("authors_cat", dataset_id, trad_norm, cat_norm)
        cat_counts = _counts_cache.get(cat_key)
        if cat_counts is None:
            # Stream once and count matching authors under the category (and tradition if provided)
            tmp: Dict[str, int] = defaultdict(int)
            for rec in data:
                if trad_norm and normalize_str(rec.get("tradition")) != trad_norm:
                    continue
                cats = [c.strip().lower() for c in categories_to_list(rec.get("categories"))]
                if cat_norm not in cats:
                    continue
                a = normalize_str(rec.get("author"))
                if not a:
                    continue
                tmp[a] += 1
            cat_counts = dict(tmp)
            _counts_cache[cat_key] = cat_counts
        source_map: Dict[str, int] = cat_counts
    else:
        if trad_norm and trad_norm in per_trad_counts:
            source_map = per_trad_counts[trad_norm]
        elif trad_norm:
            source_map = {}
        else:
            source_map = global_counts

    # Filter and rank
    def rank_key(name: str, count: int) -> tuple:
        # Prefix > word-substring > substring, then count desc, then name asc
        if q_norm:
            if name.startswith(q_norm):
                tier = 0
            elif any(w.startswith(q_norm) for w in name.split(" ")):
                tier = 1
            elif q_norm in name:
                tier = 2
            else:
                tier = 3
        else:
            tier = 1
        return (tier, -count, name)

    items = []
    for name, count in source_map.items():
        if count < min_count:
            continue
        if q_norm and q_norm not in name and not any(w.startswith(q_norm) for w in name.split(" ")) and not name.startswith(q_norm):
            continue
        items.append({"name": name, "count": count})

    items.sort(key=lambda it: rank_key(it["name"], it["count"]))

    total = len(items)
    sliced = items[offset : offset + limit]
    result = {"total": total, "items": sliced}
    _cache_authors[cache_key] = result
    response.headers["Cache-Control"] = "public, max-age=300"
    response.headers["ETag"] = etag_for_payload(result)
    return result

@router.get("/quotes", response_model=QuoteListResponse)
async def list_quotes(
    response: Response,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    tradition: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    author: Optional[str] = Query(None),
    q: Optional[str] = Query(None, description="Substring search across text, author, categories, source"),
) -> Dict[str, Any]:
    data = get_dataset()
    if not data:
        raise HTTPException(status_code=500, detail=f"Quotes dataset not found at {SETTINGS.paths.quotes_dataset}")

    key = f"{page}:{page_size}:{normalize_str(tradition)}:{normalize_str(category)}:{normalize_str(author)}:{normalize_str(q)}"
    cached = _cache_list.get(key)
    if cached is not None:
        response.headers["Cache-Control"] = "public, max-age=30"
        response.headers["ETag"] = etag_for_payload(cached)
        return cached

    predicate = lambda rec: record_matches(rec, tradition=tradition, category=category, author=author) and record_contains_query(rec, q)
    items, total = paginate_filtered(data, page=page, page_size=page_size, predicate=predicate)
    has_next = page * page_size < total
    result = {
        "page": page,
        "page_size": page_size,
        "total": total,
        "has_next": has_next,
        "items": items,
    }
    _cache_list[key] = result
    response.headers["Cache-Control"] = "public, max-age=30"
    response.headers["ETag"] = etag_for_payload(result)
    return result


