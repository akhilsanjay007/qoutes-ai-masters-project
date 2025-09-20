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
    }
    return record


def main() -> int:
    in_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join('data', 'quotes.csv')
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


