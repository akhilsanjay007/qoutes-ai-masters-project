import os
import shutil
import sys
import tempfile
from typing import List, Dict

import numpy as np
import pytest


# Ensure repo root is on sys.path so `scripts` and `app` can be imported
CURRENT_DIR = os.path.dirname(__file__)
REPO_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)


def _make_tmp_chroma_dir() -> str:
    tmp = tempfile.mkdtemp(prefix="chroma_test_")
    return tmp


class TinyEmbedder:
    """Deterministic tiny embedder to avoid heavy model downloads.

    Produces low-dim vectors by hashing tokens; adequate for unit checks.
    """

    def __init__(self, dim: int = 16):
        self.dim = dim

    def _vec(self, token: str) -> np.ndarray:
        h = abs(hash(token))
        rng = np.random.RandomState(h % (2**32))
        v = rng.rand(self.dim).astype(np.float32)
        v /= np.linalg.norm(v) + 1e-12
        return v

    def encode(self, texts: List[str]) -> np.ndarray:
        out = []
        for t in texts:
            tokens = (t or "").lower().split()
            if not tokens:
                out.append(np.zeros(self.dim, dtype=np.float32))
                continue
            v = np.zeros(self.dim, dtype=np.float32)
            for tok in tokens[:32]:
                v += self._vec(tok)
            n = np.linalg.norm(v)
            if n > 0:
                v /= n
            out.append(v)
        return np.vstack(out)


def _build_tiny_collection(persist_dir: str, collection_name: str = "quotes") -> None:
    from scripts.build_embeddings import load_chroma

    docs = [
        "Hope is the thing with feathers that perches in the soul.",
        "To grieve is to love. Where there is deep grief, there was great love.",
        "Courage is grace under pressure.",
        "Forgiveness is the fragrance that the violet sheds on the heel that has crushed it.",
    ]
    metas: List[Dict] = [
        {"author": "Emily Dickinson", "tradition": "Literary", "source": "Poem"},
        {"author": "Unknown", "tradition": "Secular", "source": "Saying"},
        {"author": "Hemingway", "tradition": "Literary", "source": "Quote"},
        {"author": "Mark Twain", "tradition": "Literary", "source": "Quote"},
    ]
    ids = [f"doc-{i}" for i in range(len(docs))]

    emb = TinyEmbedder(dim=16).encode(docs)
    load_chroma(ids, emb, metas, docs, persist_dir=persist_dir, collection_name=collection_name, chunk_size=10)


@pytest.fixture()
def temp_chroma_dir():
    d = _make_tmp_chroma_dir()
    try:
        yield d
    finally:
        shutil.rmtree(d, ignore_errors=True)


@pytest.fixture(autouse=True)
def patch_embeddings(monkeypatch):
    """Patch LlamaIndex embedder and global settings to use TinyEmbedder.

    Prevents network/model downloads and ensures consistent vector dims.
    """
    from app import retriever as retr

    # Resolve BaseEmbedding across versions; fallback class if not present
    BaseEmbedding = None
    try:
        from llama_index.core.embeddings.base import BaseEmbedding as _BE  # type: ignore
        BaseEmbedding = _BE
    except Exception:
        try:
            from llama_index.embeddings.base import BaseEmbedding as _BE  # type: ignore
            BaseEmbedding = _BE
        except Exception:
            class _FallbackBE:  # type: ignore
                def get_query_embedding(self, text: str):
                    raise NotImplementedError

                def get_text_embedding(self, text: str):
                    raise NotImplementedError

            BaseEmbedding = _FallbackBE

    class DummyHF(BaseEmbedding):  # type: ignore
        def __init__(self, model_name: str | None = None):
            self._tiny = TinyEmbedder(dim=16)

        def get_query_embedding(self, text: str):
            return self._tiny.encode([text])[0].tolist()

        def get_text_embedding(self, text: str):
            return self.get_query_embedding(text)

        # Batch helpers to satisfy newer LlamaIndex retriever paths
        def get_query_embedding_batch(self, texts: List[str]):  # type: ignore
            return self._tiny.encode(texts).tolist()

        def get_text_embedding_batch(self, texts: List[str]):  # type: ignore
            return self.get_query_embedding_batch(texts)

        def get_agg_embedding_from_queries(self, texts: List[str]):  # type: ignore
            arr = self._tiny.encode(texts)
            return arr.mean(axis=0).tolist()

    # Patch retriever to use DummyHF instead of HuggingFaceEmbedding
    monkeypatch.setattr(retr, "HuggingFaceEmbedding", DummyHF, raising=True)

    # Also set global default if available
    try:
        from llama_index.core.settings import Settings  # type: ignore
        Settings.embed_model = DummyHF()
    except Exception:
        pass

    # Patch resolve_embed_model to bypass BaseEmbedding isinstance checks
    def _resolve_passthrough(embed_model=None, callback_manager=None):  # type: ignore
        if embed_model in (None, "default"):
            return DummyHF()
        return embed_model

    try:
        import llama_index.core.embeddings.utils as emb_utils  # type: ignore
        monkeypatch.setattr(emb_utils, "resolve_embed_model", _resolve_passthrough, raising=False)
    except Exception:
        pass

    try:
        import llama_index.core.indices.vector_store.base as vs_base  # type: ignore
        monkeypatch.setattr(vs_base, "resolve_embed_model", _resolve_passthrough, raising=False)
    except Exception:
        pass


def test_returns_results_and_metadata(temp_chroma_dir):
    _build_tiny_collection(temp_chroma_dir, collection_name="quotes")

    from app.core.retriever import retrieve_texts

    results = retrieve_texts(
        "hope and love",
        top_k=3,
        persist_dir=temp_chroma_dir,
        collection_name="quotes",
    )

    assert isinstance(results, list) and len(results) > 0
    for r in results:
        assert "text" in r and isinstance(r["text"], str)
        assert "score" in r
        assert "metadata" in r and isinstance(r["metadata"], dict)


def test_keyword_relevance_heuristic(temp_chroma_dir):
    _build_tiny_collection(temp_chroma_dir, collection_name="quotes")

    from app.core.retriever import retrieve_texts

    query = "grief and love"
    results = retrieve_texts(query, top_k=3, persist_dir=temp_chroma_dir, collection_name="quotes")

    keywords = {w for w in query.lower().split() if len(w) > 3}
    any_match = any(any(kw in (r.get("text") or "").lower() for kw in keywords) for r in results)
    assert any_match, "Expected at least one retrieved text to include a query keyword"