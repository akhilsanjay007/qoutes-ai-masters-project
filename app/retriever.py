import os
from typing import List, Optional, Dict, Any

from llama_index.core import VectorStoreIndex, StorageContext, Document
from llama_index.core.embeddings import resolve_embed_model
from llama_index.vector_stores.chroma import ChromaVectorStore
import chromadb


def _get_chroma_collection(
    persist_dir: str = os.path.join("chroma", "quotes"),
    collection_name: str = "quotes",
):
    os.makedirs(persist_dir, exist_ok=True)
    client = chromadb.PersistentClient(path=persist_dir)
    collection = client.get_or_create_collection(name=collection_name)
    return client, collection


def build_retriever(
    persist_dir: str = os.path.join("chroma", "quotes"),
    collection_name: str = "quotes",
    embed_model: Optional[str] = None,
    top_k: int = 5,
):
    """Create a LlamaIndex retriever backed by an existing Chroma collection.

    - Uses the embeddings already stored in Chroma; no re-embedding performed.
    - Optionally sets an embedding model for query time (defaults to LlamaIndex preset if None).
    """
    _client, collection = _get_chroma_collection(persist_dir=persist_dir, collection_name=collection_name)

    vector_store = ChromaVectorStore(chroma_collection=collection)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    # LlamaIndex requires an embed model for queries. If None, it selects a default.
    if embed_model:
        em = resolve_embed_model(embed_model)
        index = VectorStoreIndex.from_vector_store(vector_store=vector_store, storage_context=storage_context, embed_model=em)
    else:
        index = VectorStoreIndex.from_vector_store(vector_store=vector_store, storage_context=storage_context)

    retriever = index.as_retriever(similarity_top_k=top_k)
    return retriever


def retrieve(
    query: str,
    top_k: int = 5,
    persist_dir: str = os.path.join("chroma", "quotes"),
    collection_name: str = "quotes",
    embed_model: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Run a retrieval query and return a simplified list of results.

    Each result contains: id, text, score, and metadata as stored in Chroma.
    """
    retriever = build_retriever(persist_dir=persist_dir, collection_name=collection_name, embed_model=embed_model, top_k=top_k)
    nodes = retriever.retrieve(query)
    results: List[Dict[str, Any]] = []
    for n in nodes:
        meta = n.metadata or {}
        results.append(
            {
                "id": meta.get("id") or getattr(n, "doc_id", None) or getattr(n, "node_id", None),
                "text": n.get_content() if hasattr(n, "get_content") else getattr(n, "text", ""),
                "score": getattr(n, "score", None),
                "metadata": meta,
            }
        )
    return results


if __name__ == "__main__":
    # Tiny manual test
    for r in retrieve("I feel like I'm stuck", top_k=3):
        print(f"[{r.get('metadata', {}).get('tradition')}] {r.get('metadata', {}).get('author')} — {r['text'][:120]}")


