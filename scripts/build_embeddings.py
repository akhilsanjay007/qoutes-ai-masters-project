import json
import argparse
import logging
import os
import re
import sys
import time
from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np
import torch
from math import ceil
from tqdm import tqdm

# Use pysqlite3 if system sqlite3 < 3.35.0 (required by Chroma PersistentClient)
try:
    import sqlite3 as _sqlite3
    _ver_tuple = tuple(int(x) for x in _sqlite3.sqlite_version.split("."))
    if _ver_tuple < (3, 35, 0):
        import pysqlite3 as _pysqlite3  # type: ignore
        sys.modules["sqlite3"] = _pysqlite3
except Exception:
    pass


def clean_text(text: Optional[str]) -> str:
    """Normalize quote text by trimming, removing invalid bytes, and collapsing spaces.

    Case is preserved here (lowercasing is applied to search queries only).
    """
    if text is None:
        return ""
    t = text.strip()
    # Remove non-UTF8/invalid characters
    t = t.encode("utf-8", "ignore").decode("utf-8", "ignore")
    # Collapse whitespace
    t = re.sub(r"\s+", " ", t)
    return t


def _regex_sentence_split(text: str) -> List[str]:
    """Lightweight sentence splitter using regex punctuation boundaries."""
    # Split on . ! ? followed by whitespace or end, preserving punctuation
    parts = re.split(r"(?<=[.!?])\s+", text)
    parts = [p.strip() for p in parts if p and p.strip()]
    return parts if parts else [text]


def chunk_text(text: str, tokenizer, max_tokens: int = 512) -> List[str]:
    """Return [text] if within token limit; otherwise split into sentences.

    - Uses the model tokenizer to estimate token length without warnings.
    - If over limit, returns a list of sentences (not re-packed) for simplicity.
    """
    if not text:
        return []
    if tokenizer is None:
        return [text]
    try:
        out = tokenizer(
            text,
            add_special_tokens=True,
            truncation=True,
            max_length=max_tokens,
            return_overflowing_tokens=True,
        )
        # If nothing was truncated and no overflow produced, it's within limit
        if isinstance(out, dict) and out.get("num_truncated_tokens", 0) == 0 and not out.get("overflowing_tokens"):
            return [text]
    except Exception:
        # If tokenizer isn't available/compatible, fall back to conservative single chunk
        return [text]

    # Fallback: regex-based sentence split (avoids external NLTK data)
    return _regex_sentence_split(text)


def embed_batch(model, texts: List[str], batch_size: int = 128, max_retries: int = 3) -> np.ndarray:
    """Embed a list of texts with retry logic. Returns float32 numpy array.

    Retries transient GPU/CPU errors up to max_retries with exponential backoff.
    """
    last_err: Optional[BaseException] = None
    delay = 1.0
    for attempt in range(1, max_retries + 1):
        try:
            emb = model.encode(
                texts,
                batch_size=batch_size,
                convert_to_numpy=True,
                show_progress_bar=False,
            )
            # Ensure dtype float32 for vector DBs
            if emb.dtype != np.float32:
                emb = emb.astype(np.float32, copy=False)
            return emb
        except Exception as exc:  # noqa: BLE001 - want to catch any encoding failures
            last_err = exc
            logging.warning("embed_batch error on attempt %d/%d: %s", attempt, max_retries, exc)
            # If CUDA OOM, recommend reducing batch size and avoid long retries
            if isinstance(exc, RuntimeError) and "out of memory" in str(exc).lower():
                logging.error("CUDA OOM encountered. Try reducing --batch-size (current=%d)", batch_size)
                raise
            time.sleep(delay)
            delay = min(delay * 2.0, 8.0)
    assert last_err is not None
    raise last_err


def _sanitize_metadata(meta: Dict) -> Dict:
    """Return metadata with only Chroma-allowed scalar types.

    - Drop None values
    - Convert lists/tuples to comma-separated strings
    - Convert other non-scalars to strings
    """
    cleaned: Dict = {}
    for key, value in (meta or {}).items():
        if value is None:
            continue
        if isinstance(value, (str, int, float, bool)):
            cleaned[key] = value
        elif isinstance(value, (list, tuple)):
            items = [str(x) for x in value if x is not None]
            cleaned[key] = ",".join(items)
        else:
            cleaned[key] = str(value)
    return cleaned


def load_chroma(
    ids: List[str],
    embeddings: np.ndarray,
    metadatas: List[Dict],
    documents: List[str],
    persist_dir: str = os.path.join("chroma", "quotes"),
    collection_name: str = "quotes",
    *,
    chunk_size: Optional[int] = None,
):
    """Load vectors into a Chroma persistent collection.

    Chroma supports metadata filtering by default; store 'tradition' and 'source'.
    """
    import chromadb

    os.makedirs(persist_dir, exist_ok=True)
    client = chromadb.PersistentClient(path=persist_dir)
    collection = client.get_or_create_collection(name=collection_name)

    # Upsert in manageable chunks to limit memory (tunable via CLI/env)
    CHUNK = (
        int(chunk_size)
        if isinstance(chunk_size, int) and chunk_size > 0
        else int(os.getenv("CHROMA_UPSERT_CHUNK", "10000"))
    )
    total = len(ids)
    # Choose add() when collection is empty for a slight speedup
    is_empty = False
    try:
        is_empty = collection.count() == 0
    except Exception:
        pass

    for start in tqdm(range(0, total, CHUNK), total=(total + CHUNK - 1) // CHUNK, desc="Loading to Chroma", unit="chunk"):
        end = min(start + CHUNK, total)
        chunk_ids = ids[start:end]
        chunk_emb = embeddings[start:end].tolist()
        chunk_meta = metadatas[start:end]
        chunk_docs = documents[start:end]

        # Retry upserts to tolerate transient backend issues
        last_err: Optional[BaseException] = None
        t0 = time.time()
        for attempt in range(1, 4):
            try:
                if is_empty:
                    collection.add(
                        ids=chunk_ids,
                        embeddings=chunk_emb,
                        metadatas=chunk_meta,
                        documents=chunk_docs,
                    )
                else:
                    collection.upsert(
                        ids=chunk_ids,
                        embeddings=chunk_emb,
                        metadatas=chunk_meta,
                        documents=chunk_docs,
                    )
                break
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                logging.warning(
                    "Chroma %s failed for %d-%d on attempt %d/3: %s",
                    "add" if is_empty else "upsert",
                    start,
                    end - 1,
                    attempt,
                    exc,
                )
                time.sleep(min(2 ** attempt, 8))
        dt = time.time() - t0
        if last_err is not None and attempt == 3:
            raise last_err
        logging.info(
            "Chroma %s %d-%d in %.2fs",
            "added" if is_empty else "upserted",
            start,
            end - 1,
            dt,
        )
    return client, collection


def get_chroma_collection(
    persist_dir: str = os.path.join("chroma", "quotes"),
    collection_name: str = "quotes",
):
    import chromadb

    os.makedirs(persist_dir, exist_ok=True)
    client = chromadb.PersistentClient(path=persist_dir)
    collection = client.get_or_create_collection(name=collection_name)
    return client, collection


def fetch_existing_ids(collection, page_size: int = 50000) -> set:
    existing: set = set()
    offset = 0
    while True:
        res = collection.get(limit=page_size, offset=offset, include=["metadatas"])  # minimal payload
        ids = res.get("ids", [])
        if not ids:
            break
        existing.update(ids)
        offset += len(ids)
    return existing


def _iter_jsonl(path: str) -> Iterable[Dict]:
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def _load_records(jsonl_path: str) -> List[Dict]:
    """Load minimal fields and apply cleaning; keep original quote separately."""
    records: List[Dict] = []
    for rec in _iter_jsonl(jsonl_path):
        quote_raw = rec.get("text") or rec.get("quote") or ""
        quote = clean_text(quote_raw)
        if not quote:
            continue
        records.append(
            {
                "id": rec.get("id") or "",
                "quote": quote,  # cleaned text
                "quote_original": quote_raw.strip() if isinstance(quote_raw, str) else quote,
                "author": rec.get("author"),
                "source": rec.get("source"),
                "themes": rec.get("categories") or rec.get("themes") or [],
                "tradition": rec.get("tradition"),
            }
        )
    return records


def evaluate_recall(collection, model, tokenizer) -> None:
    """Run tiny benchmark queries to verify recall quality."""
    queries = [
        "What does the Bible say about hope?",
        "What do Stoics say about grief?",
        "I feel like I'm stuck",
    ]

    for q in queries:
        q_proc = clean_text(q).lower()  # lowercase only for search
        q_emb = model.encode([q_proc], convert_to_numpy=True, show_progress_bar=False)
        if q_emb.dtype != np.float32:
            q_emb = q_emb.astype(np.float32, copy=False)
        res = collection.query(query_embeddings=q_emb.tolist(), n_results=3)
        ids = res.get("ids", [[]])[0]
        docs = res.get("documents", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        print(f"\nQuery: {q}")
        for i, (rid, doc, meta) in enumerate(zip(ids, docs, metas), start=1):
            src = (meta or {}).get("source")
            trad = (meta or {}).get("tradition")
            auth = (meta or {}).get("author")
            print(f"  {i}. [{trad}] {auth} — {doc[:160]}" + ("..." if len(doc) > 160 else ""))


def answer_query(collection, model, prompt: str, n_results: int = 5, where: Optional[Dict] = None) -> Dict:
    """Retrieve top results for a natural-language prompt.

    Lowercases only the query for semantic match; returns retrieved set.
    """
    q_proc = clean_text(prompt).lower()
    q_emb = model.encode([q_proc], convert_to_numpy=True, show_progress_bar=False)
    if q_emb.dtype != np.float32:
        q_emb = q_emb.astype(np.float32, copy=False)
    result = collection.query(query_embeddings=q_emb.tolist(), n_results=n_results, where=where or {})
    return result


def _maybe_generate_dataset(default_out: str) -> Optional[str]:
    """If the target JSONL doesn't exist, try to generate via prepare script."""
    if os.path.isfile(default_out):
        return default_out
    # Try to import and run the prepare script
    try:
        sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
        from scripts import prepare_quotes_dataset as prep  # type: ignore
        argv_backup = list(sys.argv)
        try:
            sys.argv = [sys.argv[0], default_out]
            prep.main()
        finally:
            sys.argv = argv_backup
        return default_out if os.path.isfile(default_out) else None
    except Exception:
        return None


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    # CLI
    parser = argparse.ArgumentParser(description="Build embeddings and load into Chroma")
    parser.add_argument("jsonl_path", nargs="?", default=os.path.join("data", "quotes.jsonl"))
    parser.add_argument("persist_dir", nargs="?", default=os.path.join("chroma", "quotes"))
    parser.add_argument("--batch-size", dest="batch_size", type=int, default=int(os.getenv("EMB_BATCH_SIZE", "128")))
    parser.add_argument("--max-retries", dest="max_retries", type=int, default=int(os.getenv("EMB_MAX_RETRIES", "3")))
    parser.add_argument("--resume", dest="resume", action="store_true", default=True, help="Skip IDs already present in Chroma")
    parser.add_argument("--no-resume", dest="resume", action="store_false", help="Disable resume and re-embed all")
    args = parser.parse_args()

    jsonl_path = args.jsonl_path
    persist_dir = args.persist_dir
    cli_batch_size = int(args.batch_size)
    cli_max_retries = int(args.max_retries)

    if not os.path.isfile(jsonl_path):
        logging.info("quotes.jsonl not found at %s; attempting to generate.", jsonl_path)
        gen = _maybe_generate_dataset(jsonl_path)
        if not gen:
            logging.error("Unable to locate or generate quotes dataset. Provide path to JSONL.")
            return 2

    # Load model
    from sentence_transformers import SentenceTransformer
    model_name = "sentence-transformers/all-mpnet-base-v2"
    # Device selection
    device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cuda":
        gpu_name = torch.cuda.get_device_name(0)
        total_mem_gb = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
        logging.info("Using GPU: %s (%.2f GB)", gpu_name, total_mem_gb)
    else:
        logging.info("Using CPU (no CUDA detected)")

    logging.info("Loading embedding model: %s on %s", model_name, device)
    model = SentenceTransformer(model_name, device=device)
    tokenizer = getattr(model, "tokenizer", None)

    # Suppress HF tokenizer sequence-length warnings
    try:
        from transformers.utils import logging as hf_logging  # type: ignore
        hf_logging.set_verbosity_error()
    except Exception:
        pass

    # Align chunking with the model/tokenizer limits to avoid warnings
    tok_limit = min(
        512,
        getattr(model, "max_seq_length", 512),
        getattr(tokenizer, "model_max_length", 512) if tokenizer else 512,
    )

    # Load records
    logging.info("Loading records from %s", jsonl_path)
    records = _load_records(jsonl_path)
    num_quotes = len(records)
    logging.info("Loaded %d quotes", num_quotes)

    # Build chunks and parallel arrays for embedding
    ids: List[str] = []
    documents: List[str] = []
    metadatas: List[Dict] = []

    start_prep = time.time()
    for r in records:
        base_id = r["id"] or os.urandom(8).hex()
        quote = r["quote"]
        pieces = chunk_text(quote, tokenizer, max_tokens=tok_limit)
        if not pieces:
            continue
        if len(pieces) == 1:
            ids.append(base_id)
            documents.append(pieces[0])
            metadatas.append(
                _sanitize_metadata(
                    {
                        "author": r.get("author"),
                        "source": r.get("source"),
                        "themes": r.get("themes") or [],
                        "tradition": r.get("tradition"),
                        "original": r.get("quote_original"),
                    }
                )
            )
        else:
            for i, piece in enumerate(pieces, start=1):
                ids.append(f"{base_id}-p{i}")
                documents.append(piece)
                metadatas.append(
                    _sanitize_metadata(
                        {
                            "author": r.get("author"),
                            "source": r.get("source"),
                            "themes": r.get("themes") or [],
                            "tradition": r.get("tradition"),
                            "original": r.get("quote_original"),
                            "parent_id": base_id,
                            "part_index": i,
                        }
                    )
                )
    prep_secs = time.time() - start_prep
    logging.info("Prepared %d vectors from %d quotes in %.2fs", len(ids), num_quotes, prep_secs)

    # Optionally resume by skipping IDs already present
    skipped_due_to_resume = 0
    if getattr(args, "resume", True):
        logging.info("Resume enabled: scanning existing IDs in Chroma...")
        _c_client, _c_coll = get_chroma_collection(persist_dir=persist_dir)
        existing_ids = fetch_existing_ids(_c_coll)
        if existing_ids:
            keep_idx = []
            for idx, _id in enumerate(ids):
                if _id not in existing_ids:
                    keep_idx.append(idx)
            skipped_due_to_resume = len(ids) - len(keep_idx)
            if skipped_due_to_resume > 0:
                ids = [ids[i] for i in keep_idx]
                documents = [documents[i] for i in keep_idx]
                metadatas = [metadatas[i] for i in keep_idx]
                logging.info("Resume: skipping %d existing vectors; %d to embed", skipped_due_to_resume, len(ids))

    # Embed in batches (configurable via CLI/env)
    BATCH = cli_batch_size
    MAX_RETRIES = cli_max_retries
    embeddings_list: List[np.ndarray] = []
    batch_times: List[float] = []
    total_batches = ceil(len(documents) / max(BATCH, 1)) if documents else 0
    for i in tqdm(range(0, len(documents), BATCH), total=total_batches, desc="Embedding", unit="batch"):
        batch_docs = documents[i : i + BATCH]
        t0 = time.time()
        emb = embed_batch(model, batch_docs, batch_size=BATCH, max_retries=MAX_RETRIES)
        dt = time.time() - t0
        embeddings_list.append(emb)
        batch_times.append(dt)
        logging.info("Embedded batch %d-%d (size %d) in %.2fs", i, i + len(batch_docs) - 1, len(batch_docs), dt)
        if device == "cuda":
            allocated_gb = torch.cuda.memory_allocated(0) / (1024 ** 3)
            reserved_gb = torch.cuda.memory_reserved(0) / (1024 ** 3)
            logging.info("GPU mem: allocated=%.2f GB, reserved=%.2f GB", allocated_gb, reserved_gb)

    if not embeddings_list:
        logging.error("No embeddings produced.")
        return 3

    embeddings = np.vstack(embeddings_list)
    if embeddings.shape[1] != 768:
        logging.warning("Embedding dimension is %d, expected 768", embeddings.shape[1])

    # Load into Chroma
    logging.info("Loading %d vectors into Chroma at %s", len(ids), persist_dir)
    # Smaller chunk size can avoid long pauses on some backends; override via env CHROMA_UPSERT_CHUNK
    client, collection = load_chroma(
        ids,
        embeddings,
        metadatas,
        documents,
        persist_dir=persist_dir,
        chunk_size=int(os.getenv("CHROMA_UPSERT_CHUNK", "5000")),
    )
    count = collection.count()

    # Evaluation queries (includes a stuck prompt)
    evaluate_recall(collection, model, tokenizer)
    stuck = "I feel like I'm stuck"
    res = answer_query(collection, model, stuck, n_results=3)
    ids = res.get("ids", [[]])[0]
    docs = res.get("documents", [[]])[0]
    metas = res.get("metadatas", [[]])[0]
    print(f"\nAnswer candidates for: {stuck}")
    for i, (rid, doc, meta) in enumerate(zip(ids, docs, metas), start=1):
        src = (meta or {}).get("source")
        trad = (meta or {}).get("tradition")
        auth = (meta or {}).get("author")
        print(f"  {i}. [{trad}] {auth} — {doc[:160]}" + ("..." if len(doc) > 160 else ""))

    # Summary stats
    avg_batch_time = (sum(batch_times) / len(batch_times)) if batch_times else 0.0
    print("\n==== Pipeline Summary ====")
    print(f"Quotes processed: {num_quotes}")
    print(f"Vectors inserted: {count}")
    print(f"Avg embed time per batch (n={len(batch_times)}): {avg_batch_time:.2f}s")
    print(f"Embed batch size: {BATCH}; max retries: {MAX_RETRIES}")
    print(f"Chroma persist dir: {os.path.abspath(persist_dir)}")
    if skipped_due_to_resume:
        print(f"Skipped (already existed): {skipped_due_to_resume}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())


