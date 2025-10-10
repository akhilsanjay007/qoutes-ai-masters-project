import random
import time
from hashlib import sha1
from typing import Any, Dict, Generator, Iterable, List, Optional, Tuple
from collections import defaultdict


def normalize_str(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    lowered = value.strip().lower()
    return lowered if lowered else None


def categories_to_list(raw_categories: Any) -> List[str]:
    if raw_categories is None:
        return []
    if isinstance(raw_categories, list):
        return [c.strip() for c in raw_categories if isinstance(c, str) and c.strip()]
    if isinstance(raw_categories, str):
        parts: List[str] = []
        for delim in ["|", ",", ";"]:
            if delim in raw_categories:
                parts = [p.strip() for p in raw_categories.split(delim)]
                break
        if not parts:
            parts = [raw_categories.strip()]
        return [p for p in parts if p]
    return []


def record_matches(
    rec: Dict[str, Any], *, tradition: Optional[str], category: Optional[str], author: Optional[str]
) -> bool:
    if tradition:
        rec_trad = normalize_str(rec.get("tradition"))
        if rec_trad != normalize_str(tradition):
            return False

    if category:
        wanted = normalize_str(category)
        cats = [c.strip().lower() for c in categories_to_list(rec.get("categories"))]
        if wanted not in cats:
            return False

    if author:
        rec_author = normalize_str(rec.get("author"))
        if rec_author != normalize_str(author):
            return False

    return True


def reservoir_sample(
    iterable: Iterable[Dict[str, Any]], *, k: int, predicate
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


def paginate_filtered(
    iterable: Iterable[Dict[str, Any]], *, page: int, page_size: int, predicate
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


def etag_for_payload(obj: Any) -> str:
    try:
        raw = repr(obj).encode("utf-8", errors="ignore")
    except Exception:
        raw = str(obj).encode("utf-8", errors="ignore")
    h = sha1(raw).hexdigest()
    return f'W/"{h}"'



def compute_category_counts(
    iterable: Iterable[Dict[str, Any]],
) -> Tuple[Dict[str, int], Dict[str, Dict[str, int]]]:
    """Compute category frequencies globally and per tradition.

    - Categories are normalized to lowercase tokens via categories_to_list
    - Traditions are normalized via normalize_str
    - Each record contributes at most 1 count per category (deduped per record)
    """
    global_counts: Dict[str, int] = defaultdict(int)
    per_tradition: Dict[str, Dict[str, int]] = {}

    for rec in iterable:
        cats = categories_to_list(rec.get("categories"))
        if cats:
            tokens = {c.strip().lower() for c in cats if isinstance(c, str) and c.strip()}
        else:
            tokens = set()

        trad_norm = normalize_str(rec.get("tradition"))

        if not tokens:
            continue

        for token in tokens:
            global_counts[token] += 1
            if trad_norm:
                bucket = per_tradition.get(trad_norm)
                if bucket is None:
                    bucket = defaultdict(int)
                    per_tradition[trad_norm] = bucket  # type: ignore[assignment]
                bucket[token] += 1  # type: ignore[index]

    # Convert defaultdicts to plain dicts
    global_counts_plain: Dict[str, int] = dict(global_counts)
    per_trad_plain: Dict[str, Dict[str, int]] = {
        k: dict(v) for k, v in per_tradition.items()
    }
    return global_counts_plain, per_trad_plain


def compute_author_counts(
    iterable: Iterable[Dict[str, Any]],
) -> Tuple[Dict[str, int], Dict[str, Dict[str, int]]]:
    """Compute author frequencies globally and per tradition.

    - Author names are normalized via normalize_str for bucketing
    - We keep the display name as the original best-effort string by majority vote could be added later; for now return normalized keys
    """
    global_counts: Dict[str, int] = defaultdict(int)
    per_tradition: Dict[str, Dict[str, int]] = {}

    for rec in iterable:
        raw_author = rec.get("author")
        norm_author = normalize_str(raw_author)
        if not norm_author:
            continue
        trad_norm = normalize_str(rec.get("tradition"))

        global_counts[norm_author] += 1
        if trad_norm:
            bucket = per_tradition.get(trad_norm)
            if bucket is None:
                bucket = defaultdict(int)
                per_tradition[trad_norm] = bucket  # type: ignore[assignment]
            bucket[norm_author] += 1  # type: ignore[index]

    global_counts_plain: Dict[str, int] = dict(global_counts)
    per_trad_plain: Dict[str, Dict[str, int]] = {k: dict(v) for k, v in per_tradition.items()}
    return global_counts_plain, per_trad_plain



def record_contains_query(rec: Dict[str, Any], q: Optional[str]) -> bool:
    """Return True if the record contains the query substring across text/author/source/categories.

    Matching is case-insensitive and uses simple substring semantics. If q is falsy or
    normalizes to an empty string, the record is considered a match.
    """
    if not q:
        return True
    q_normalized = normalize_str(q)
    if not q_normalized:
        return True

    text_field = normalize_str(rec.get("text")) or ""
    author_field = normalize_str(rec.get("author")) or ""
    source_field = normalize_str(rec.get("source")) or ""
    categories_joined = " ".join(
        [c.strip().lower() for c in categories_to_list(rec.get("categories"))]
    )

    haystack = " ".join([text_field, author_field, source_field, categories_joined])
    return q_normalized in haystack
