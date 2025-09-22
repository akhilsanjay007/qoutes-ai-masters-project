import csv
import hashlib
import json
import os
import re
import sys
from typing import List, Optional, Tuple


def normalize_whitespace(text: str) -> str:
    if text is None:
        return ""
    # Collapse all whitespace to single spaces
    return re.sub(r"\s+", " ", text).strip()


def parse_author_and_source(author_raw: str) -> Tuple[str, Optional[str]]:
    if not author_raw:
        return "", None
    author_raw = author_raw.strip()
    # Split once on comma to separate author and optional source/work
    parts = [p.strip() for p in author_raw.split(",", 1)]
    author = parts[0]
    source = parts[1] if len(parts) > 1 and parts[1] else None
    return author, source


def parse_categories(category_raw: str) -> List[str]:
    if not category_raw:
        return []
    # Split on commas, trim, lower, and de-duplicate while preserving order
    seen = set()
    categories: List[str] = []
    for token in category_raw.split(','):
        cleaned = token.strip().lower()
        if not cleaned:
            continue
        if cleaned not in seen:
            seen.add(cleaned)
            categories.append(cleaned)
    return categories


def _normalize_name(s: Optional[str]) -> str:
    if not s:
        return ""
    s = s.casefold()
    s = re.sub(r"[\W_]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


_TRADITIONS = [
    "Christian", "Hindu", "Islamic", "Buddhist", "Taoist",
    "Philosopher", "Literary/Writer", "Celebrity/Other",
]

# Named-author heuristics (lowercased/normalized)
_AUTHORS = {
    "Christian": {
        "jesus christ", "st augustine", "saint augustine", "thomas aquinas",
        "c s lewis", "cs lewis", "g k chesterton", "gk chesterton",
        "martin luther", "martin luther king jr", "mlk", "pope francis",
        "soren kierkegaard",
    },
    "Hindu": {
        "mahatma gandhi", "swami vivekananda", "sri aurobindo",
        "rabindranath tagore", "sri krishna", "krishna",
        "ramakrishna", "adi shankara", "shankaracharya",
    },
    "Islamic": {
        "rumi", "jalaluddin rumi", "jalal al din rumi", "muhammad",
        "prophet muhammad", "al ghazali", "ibn arabi", "omar khayyam",
        "hafiz", "ibn sina", "avicenna",
    },
    "Buddhist": {
        "buddha", "gautama buddha", "siddhartha gautama", "dalai lama",
        "thich nhat hanh", "daisaku ikeda", "shantideva", "bodhidharma",
        "nagarjuna",
    },
    "Taoist": {
        "lao tzu", "lao tse", "laozi", "lao tze", "zhuangzi", "chuang tzu",
    },
    "Philosopher": {
        "plato", "aristotle", "socrates", "rene descartes", "descartes",
        "immanuel kant", "kant", "nietzsche", "friedrich nietzsche",
        "schopenhauer", "spinoza", "hegel", "locke", "hume", "pascal",
        "epictetus", "seneca", "marcus aurelius", "cicero",
        "diogenes", "heraclitus", "sartre", "camus", "wittgenstein",
        "simone de beauvoir", "machiavelli", "la rochefoucauld",
    },
    "Literary/Writer": {
        "william shakespeare", "jane austen", "mark twain", "oscar wilde",
        "charles dickens", "leo tolstoy", "fyodor dostoevsky",
        "jorge luis borges", "pablo neruda", "gabriel garcia marquez",
        "paulo coelho", "john green", "j k rowling", "jk rowling",
        "stephen chbosky", "nicholas sparks", "neil gaiman",
        "elizabeth gilbert", "jodi picoult", "robert frost",
        "ee cummings", "e e cummings", "sylvia plath",
        "maya angelou", "virginia woolf",
    },
    "Celebrity/Other": {
        "marilyn monroe", "bob marley", "albert einstein", "walt disney",
        "oprah winfrey", "steve jobs", "elon musk", "bill gates",
        "confucius",  # not Taoist; general wisdom bucket here
        "anonymous", "unknown",
    },
}

# Source/keyword heuristics (lowercased/normalized)
_SOURCE_KEYWORDS = {
    "Christian": {"holy bible", "bible", "corinthians", "psalm", "proverbs",
                  "new testament", "old testament", "gospel"},
    "Hindu": {"bhagavad gita", "upanishad", "rig veda", "mahabharata", "ramayana"},
    "Islamic": {"quran", "koran", "hadith"},
    "Buddhist": {"dhammapada", "sutra", "sutta", "bodhisattva"},
    "Taoist": {"tao te ching", "dao de jing", "tao", "dao"},
}

_CATEGORY_HINTS = {
    "Philosopher": {"philosophy", "philosopher"},
    "Literary/Writer": {"poetry", "poet", "novel", "literature", "writer"},
    "Christian": {"bible", "christian", "jesus"},
}


def categorize_tradition(author: Optional[str],
                         source: Optional[str],
                         categories: List[str],
                         text: str) -> str:
    a = _normalize_name(author)
    s = _normalize_name(source)
    t = _normalize_name(text)

    # 1) Source / explicit keywords
    for trad, kws in _SOURCE_KEYWORDS.items():
        joined = f"{s} {t}"
        if any(kw in joined for kw in kws):
            return trad

    # 2) Category hints
    catset = set(categories or [])
    for trad, hints in _CATEGORY_HINTS.items():
        if any(h in catset for h in hints):
            return trad

    # 3) Author-based mapping
    for trad, names in _AUTHORS.items():
        for name in names:
            if name and name in a:
                return trad

    # 4) Additional weak signals
    if "lao" in a or "zhuang" in a or "chuang" in a:
        return "Taoist"
    if "buddh" in a:
        return "Buddhist"
    if "quran" in s or "koran" in s:
        return "Islamic"
    if a in {"", "anonymous", "unknown"}:
        return "Celebrity/Other"

    # 5) Default
    return "Celebrity/Other"

def generate_stable_id(text: str, author: str) -> str:
    # Stable id from normalized text + author
    basis = f"{text}\u241f{author}".lower().encode('utf-8')
    return hashlib.sha1(basis).hexdigest()


def transform_row(row: dict) -> Optional[dict]:
    quote_raw = row.get('quote') or row.get('Quote') or row.get('text') or row.get('Text') or ''
    author_raw = row.get('author') or row.get('Author') or ''
    category_raw = row.get('category') or row.get('categories') or row.get('Category') or ''

    text = normalize_whitespace(quote_raw)
    if not text:
        return None

    author, source = parse_author_and_source(author_raw)
    categories = parse_categories(category_raw)

    record_id = generate_stable_id(text, author)
    word_count = len(text.split())
    char_count = len(text)

    record = {
        'id': record_id,
        'text': text,
        'author': author or None,
        'source': source,
        'categories': categories,
        'word_count': word_count,
        'char_count': char_count,
        'tradition': categorize_tradition(author, source, categories, text),
    }
    return record


def _find_csv_in_directory(root_dir: str) -> Optional[str]:
    """Search recursively for a plausible quotes CSV inside a directory.

    Preference order:
    - Exact filename 'quotes.csv' (case-insensitive)
    - Largest .csv file otherwise
    """
    candidates: List[Tuple[str, int]] = []
    quotes_csv: Optional[str] = None
    for base, _dirs, files in os.walk(root_dir):
        for name in files:
            if not name.lower().endswith('.csv'):
                continue
            full = os.path.join(base, name)
            if name.lower() == 'quotes.csv':
                quotes_csv = full
            try:
                size = os.path.getsize(full)
            except OSError:
                size = 0
            candidates.append((full, size))
    if quotes_csv:
        return quotes_csv
    if not candidates:
        return None
    # pick the largest csv
    candidates.sort(key=lambda t: t[1], reverse=True)
    return candidates[0][0]


def _resolve_input_csv(in_arg: Optional[str]) -> str:
    """Resolve input CSV path.

    - If in_arg is a readable file path, return it.
    - Otherwise, try downloading the Kaggle dataset via kagglehub and return the discovered CSV.
    - Raises RuntimeError with a helpful message if nothing can be resolved.
    """
    if in_arg and os.path.isfile(in_arg):
        return in_arg

    # Attempt KaggleHub download
    try:
        import kagglehub  # type: ignore
    except Exception as exc:
        raise RuntimeError(
            "Could not find input CSV and kagglehub is not available. "
            "Install it with: pip install kagglehub"
        ) from exc

    dataset_dir = kagglehub.dataset_download("manann/quotes-500k")
    csv_path = _find_csv_in_directory(dataset_dir)
    if not csv_path:
        raise RuntimeError(
            f"Downloaded dataset to '{dataset_dir}' but no CSV was found."
        )
    return csv_path


def main() -> int:
    in_arg = sys.argv[1] if len(sys.argv) > 1 else None
    # If no explicit CSV given, attempt to auto-resolve using KaggleHub.
    # If that fails but a local default exists, it will be used.
    try:
        in_path = _resolve_input_csv(in_arg)
    except RuntimeError:
        # Fallback to legacy default if present
        legacy_default = os.path.join('data', 'quotes.csv')
        if os.path.isfile(legacy_default):
            in_path = legacy_default
        else:
            raise
    out_path = sys.argv[2] if len(sys.argv) > 2 else os.path.join('data', 'quotes.jsonl')

    # Ensure output directory exists
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    total_rows = 0
    written = 0
    skipped_empty = 0
    deduped = 0
    seen_ids = set()

    with open(in_path, 'r', encoding='utf-8', errors='replace', newline='') as f_in, \
            open(out_path, 'w', encoding='utf-8', newline='') as f_out:
        reader = csv.DictReader(f_in)
        for row in reader:
            total_rows += 1
            record = transform_row(row)
            if record is None:
                skipped_empty += 1
                continue
            rec_id = record['id']
            if rec_id in seen_ids:
                deduped += 1
                continue
            seen_ids.add(rec_id)
            json_line = json.dumps(record, ensure_ascii=False)
            f_out.write(json_line + "\n")
            written += 1

    sys.stderr.write(
        f"Processed: {total_rows}, Written: {written}, Skipped empty: {skipped_empty}, Duplicates: {deduped}\n"
    )
    return 0


if __name__ == '__main__':
    raise SystemExit(main())


