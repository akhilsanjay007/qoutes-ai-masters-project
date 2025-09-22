import json
import logging
import os
import re
import sys
import time
from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np


def clean_text(text: Optional[str]) -> str:
    """Normalize quote text: strip, remove non-UTF8, collapse spaces.

    Keeps case; lowercasing is applied only to search queries.
    """
    if text is None:
        return ""
    t = text.strip()
    # Remove non-UTF8/invalid characters
    t = t.encode("utf-8", "ignore").decode("utf-8", "ignore")
    # Collapse whitespace
    t = re.sub(r"\s+", " ", t)
    return t


def _ensure_nltk_sentence_tokenizer() -> None:
    try:
        import nltk  # noqa: F401
        from nltk.tokenize import sent_tokenize  # noqa: F401
    except Exception:
        import nltk  # type: ignore
        nltk.download("punkt", quiet=True)
        # Newer NLTK sometimes needs this table package
        try:
            nltk.download("punkt_tab", quiet=True)  # type: ignore
        except Exception:
            pass


def chunk_text(text: str, tokenizer, max_tokens: int = 512) -> List[str]:
    """Return [text] if within token limit, else sentence-split into chunks.

    - Uses the model's tokenizer to estimate token length.
    - If over limit, returns list of sentences (not re-packed) to keep it simple.
    """
    if not text:
        return []
    try:
        token_ids = tokenizer.encode(text, add_special_tokens=True, truncation=False)
        if len(token_ids) <= max_tokens:
            return [text]
    except Exception:
        # If tokenizer isn't available, fall back to conservative single chunk
        return [text]

    _ensure_nltk_sentence_tokenizer()
    from nltk.tokenize import sent_tokenize

    sentences = [s.strip() for s in sent_tokenize(text) if s and s.strip()]
    return sentences if sentences else [text]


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
            time.sleep(delay)
            delay = min(delay * 2.0, 8.0)
    assert last_err is not None
    raise last_err


def load_chroma(
    ids: List[str],
    embeddings: np.ndarray,
    metadatas: List[Dict],
    documents: List[str],
    persist_dir: str = os.path.join("chroma", "quotes"),
    collection_name: str = "quotes",
):
    """Load vectors into a Chroma persistent collection.

    Chroma supports metadata filtering by default; store 'tradition' and 'source'.
    """
    import chromadb

    os.makedirs(persist_dir, exist_ok=True)
    client = chromadb.PersistentClient(path=persist_dir)
    collection = client.get_or_create_collection(name=collection_name)

    # Upsert in manageable chunks to limit memory
    CHUNK = 2000
    total = len(ids)
    for start in range(0, total, CHUNK):
        end = min(start + CHUNK, total)
        collection.upsert(
            ids=ids[start:end],
            embeddings=embeddings[start:end].tolist(),
            metadatas=metadatas[start:end],
            documents=documents[start:end],
        )
    return client, collection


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

    # Inputs
    jsonl_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join("data", "quotes.jsonl")
    persist_dir = sys.argv[2] if len(sys.argv) > 2 else os.path.join("chroma", "quotes")

    if not os.path.isfile(jsonl_path):
        logging.info("quotes.jsonl not found at %s; attempting to generate.", jsonl_path)
        gen = _maybe_generate_dataset(jsonl_path)
        if not gen:
            logging.error("Unable to locate or generate quotes dataset. Provide path to JSONL.")
            return 2

    # Load model
    from sentence_transformers import SentenceTransformer
    model_name = "sentence-transformers/all-mpnet-base-v2"
    logging.info("Loading embedding model: %s", model_name)
    model = SentenceTransformer(model_name)
    tokenizer = getattr(model, "tokenizer", None)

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
        pieces = chunk_text(quote, tokenizer, max_tokens=512)
        if not pieces:
            continue
        if len(pieces) == 1:
            ids.append(base_id)
            documents.append(pieces[0])
            metadatas.append(
                {
                    "author": r.get("author"),
                    "source": r.get("source"),
                    "themes": r.get("themes") or [],
                    "tradition": r.get("tradition"),
                    "original": r.get("quote_original"),
                }
            )
        else:
            for i, piece in enumerate(pieces, start=1):
                ids.append(f"{base_id}-p{i}")
                documents.append(piece)
                metadatas.append(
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
    prep_secs = time.time() - start_prep
    logging.info("Prepared %d vectors from %d quotes in %.2fs", len(ids), num_quotes, prep_secs)

    # Embed in batches
    BATCH = 128
    embeddings_list: List[np.ndarray] = []
    batch_times: List[float] = []
    for i in range(0, len(documents), BATCH):
        batch_docs = documents[i : i + BATCH]
        t0 = time.time()
        emb = embed_batch(model, batch_docs, batch_size=BATCH, max_retries=3)
        dt = time.time() - t0
        embeddings_list.append(emb)
        batch_times.append(dt)
        logging.info("Embedded batch %d-%d (size %d) in %.2fs", i, i + len(batch_docs) - 1, len(batch_docs), dt)

    if not embeddings_list:
        logging.error("No embeddings produced.")
        return 3

    embeddings = np.vstack(embeddings_list)
    if embeddings.shape[1] != 768:
        logging.warning("Embedding dimension is %d, expected 768", embeddings.shape[1])

    # Load into Chroma
    logging.info("Loading %d vectors into Chroma at %s", len(ids), persist_dir)
    client, collection = load_chroma(ids, embeddings, metadatas, documents, persist_dir=persist_dir)
    count = collection.count()

    # Evaluation queries
    evaluate_recall(collection, model, tokenizer)

    # Summary stats
    avg_batch_time = (sum(batch_times) / len(batch_times)) if batch_times else 0.0
    print("\n==== Pipeline Summary ====")
    print(f"Quotes processed: {num_quotes}")
    print(f"Vectors inserted: {count}")
    print(f"Avg embed time per batch (n={len(batch_times)}): {avg_batch_time:.2f}s")
    print(f"Chroma persist dir: {os.path.abspath(persist_dir)}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())


