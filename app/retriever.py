import os
from typing import List, Optional, Dict

from llama_index.core import VectorStoreIndex, StorageContext, QueryBundle
from llama_index.core.schema import NodeWithScore
from llama_index.vector_stores.chroma import ChromaVectorStore
from llama_index.embeddings.huggingface import HuggingFaceEmbedding


def get_chroma_retriever(
    persist_dir: str = os.path.join("chroma", "quotes"),
    collection_name: str = "quotes",
    top_k: int = 5,
):
    """Return a LlamaIndex retriever backed by existing Chroma collection.

    Expects vectors to already be loaded into Chroma at persist_dir/collection_name.
    """
    import chromadb

    os.makedirs(persist_dir, exist_ok=True)
    client = chromadb.PersistentClient(path=persist_dir)
    collection = client.get_or_create_collection(name=collection_name)

    vector_store = ChromaVectorStore(chroma_collection=collection)
    # Use local sentence-transformers model for query embeddings
    embed_model = HuggingFaceEmbedding(model_name="sentence-transformers/all-mpnet-base-v2")
    storage_context = StorageContext.from_defaults(vector_store=vector_store)
    index = VectorStoreIndex.from_vector_store(
        vector_store=vector_store,
        storage_context=storage_context,
        embed_model=embed_model,
    )
    retriever = index.as_retriever(similarity_top_k=top_k)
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
        out.append(
            {
                "text": n.node.get_content() if hasattr(n, "node") else getattr(n, "text", ""),
                "score": getattr(n, "score", None),
                "metadata": getattr(n.node, "metadata", {}) if hasattr(n, "node") else {},
            }
        )
    return out

 