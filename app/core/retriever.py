import os
from typing import List, Dict

from app.config import SETTINGS

from llama_index.core import VectorStoreIndex, StorageContext, QueryBundle
from llama_index.core.schema import NodeWithScore
from llama_index.vector_stores.chroma import ChromaVectorStore
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from threading import Lock


_singleton_lock = Lock()
_pools: dict[tuple[str, str], dict] = {}


def _init_entry(persist_dir: str, collection_name: str, top_k: int) -> dict:
    import chromadb

    client = chromadb.PersistentClient(path=persist_dir)
    collection = client.get_or_create_collection(name=collection_name)
    vector_store = ChromaVectorStore(chroma_collection=collection)
    embed_model = HuggingFaceEmbedding(model_name=SETTINGS.retrieval.embedding_model_name)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)
    index = VectorStoreIndex.from_vector_store(
        vector_store=vector_store,
        storage_context=storage_context,
        embed_model=embed_model,
    )
    retriever = index.as_retriever(similarity_top_k=top_k)
    return {
        "client": client,
        "collection": collection,
        "vector_store": vector_store,
        "embed_model": embed_model,
        "index": index,
        "retriever": retriever,
    }


def get_chroma_retriever(
    persist_dir: str = str(SETTINGS.paths.chroma_db_dir),
    collection_name: str = SETTINGS.retrieval.collection_name,
    top_k: int = SETTINGS.retrieval.top_k,
):
    """Return a shared LlamaIndex retriever backed by a Chroma collection."""
    os.makedirs(persist_dir, exist_ok=True)
    key = (persist_dir, collection_name)
    if key not in _pools:
        with _singleton_lock:
            if key not in _pools:
                _pools[key] = _init_entry(persist_dir, collection_name, top_k)
    retriever = _pools[key]["retriever"]  # type: ignore[index]
    try:
        retriever.similarity_top_k = top_k  # type: ignore[attr-defined]
    except Exception:
        pass
    return retriever


def retrieve(
    query: str,
    top_k: int = 5,
    persist_dir: str = os.path.join("chroma", "quotes"),
    collection_name: str = "quotes",
) -> List[NodeWithScore]:
    """Convenience function: run a retrieval query and return nodes with scores."""
    retriever = get_chroma_retriever(persist_dir=persist_dir, collection_name=collection_name, top_k=top_k)
    result = retriever.retrieve(QueryBundle(query))
    return result


def retrieve_texts(
    query: str,
    top_k: int = 5,
    persist_dir: str = os.path.join("chroma", "quotes"),
    collection_name: str = "quotes",
) -> List[Dict]:
    """Return a simplified list of {text, score, metadata} from retrieval results."""
    nodes = retrieve(query, top_k=top_k, persist_dir=persist_dir, collection_name=collection_name)
    out: List[Dict] = []
    for n in nodes:
        meta = getattr(n.node, "metadata", {}) if hasattr(n, "node") else {}
        # Prefer full original quote if present in metadata; else use chunk content
        full_original = (meta or {}).get("original")
        if isinstance(full_original, str) and full_original.strip():
            text_value = full_original.strip()
        else:
            text_value = n.node.get_content() if hasattr(n, "node") else getattr(n, "text", "")

        out.append(
            {
                "text": text_value,
                "score": getattr(n, "score", None),
                "metadata": meta,
            }
        )
    return out

__all__ = [
    "get_chroma_retriever",
    "retrieve",
    "retrieve_texts",
]

