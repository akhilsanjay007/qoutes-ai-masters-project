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
    from pathlib import Path

    # Ensure the directory exists and is accessible
    persist_path = Path(persist_dir)
    persist_path.mkdir(parents=True, exist_ok=True)
    
    # Verify the directory is writable (for ChromaDB to create its files)
    if not os.access(persist_dir, os.W_OK):
        raise PermissionError(f"Cannot write to ChromaDB directory: {persist_dir}")
    
    # Initialize ChromaDB PersistentClient
    # Use absolute path to avoid any path resolution issues
    abs_path = str(persist_path.absolute())
    
    try:
        # For ChromaDB 1.0.20 (0.4.x), use simple initialization without settings
        # This version doesn't have tenant/database concepts
        client = chromadb.PersistentClient(path=abs_path)
    except Exception as e:
        raise RuntimeError(
            f"Failed to initialize ChromaDB client at {persist_dir} (absolute: {abs_path}). "
            f"Error: {e}. "
            f"Please verify the directory exists, is accessible, and contains valid ChromaDB files."
        ) from e
    
    # Get or create collection
    # If HNSW index is corrupted, ChromaDB will try to rebuild it automatically
    try:
        collection = client.get_or_create_collection(name=collection_name)
    except Exception as e:
        error_msg = str(e).lower()
        # Check if it's an HNSW index error
        if "hnsw" in error_msg or "index" in error_msg:
            import sys
            print(f"WARNING: HNSW index error detected. Attempting to fix...", file=sys.stderr)
            # Try to delete corrupted index files and let ChromaDB rebuild
            try:
                import glob
                # ChromaDB stores HNSW indices in subdirectories
                # Try to find and remove corrupted index files
                index_patterns = [
                    os.path.join(abs_path, "**", "*.index"),
                    os.path.join(abs_path, "**", "*.hnsw"),
                ]
                removed_count = 0
                for pattern in index_patterns:
                    for index_file in glob.glob(pattern, recursive=True):
                        try:
                            os.remove(index_file)
                            removed_count += 1
                        except Exception:
                            pass
                
                if removed_count > 0:
                    print(f"Removed {removed_count} potentially corrupted index files. ChromaDB will rebuild them.", file=sys.stderr)
                    # Try again after removing corrupted files
                    collection = client.get_or_create_collection(name=collection_name)
                else:
                    raise e
            except Exception as fix_error:
                raise RuntimeError(
                    f"Failed to get or create collection '{collection_name}' at {persist_dir}. "
                    f"Original error: {e}. Fix attempt failed: {fix_error}. "
                    f"Please re-upload the ChromaDB database to Azure."
                ) from e
        else:
            raise RuntimeError(
                f"Failed to get or create collection '{collection_name}' at {persist_dir}. "
                f"Error: {e}"
            ) from e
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
    from pathlib import Path
    import shutil
    import tempfile
    
    # Normalize the path
    persist_path = Path(persist_dir).resolve()
    original_persist_dir = str(persist_path)
    
    # Check if the directory is writable
    is_writable = False
    if persist_path.exists():
        try:
            # Try to create a test file to verify write access
            test_file = persist_path / ".write_test"
            try:
                test_file.touch()
                test_file.unlink()
                is_writable = True
            except (PermissionError, OSError):
                is_writable = False
        except Exception:
            is_writable = os.access(str(persist_path), os.W_OK)
    
    # If not writable, copy to a temporary writable location
    if not is_writable:
        # Use a consistent temp directory based on the original path
        temp_base = Path(tempfile.gettempdir()) / "chroma_cache"
        temp_base.mkdir(parents=True, exist_ok=True)
        
        # Create a hash-based subdirectory to avoid conflicts
        import hashlib
        path_hash = hashlib.md5(original_persist_dir.encode()).hexdigest()[:8]
        temp_persist_dir = str(temp_base / path_hash)
        temp_persist_path = Path(temp_persist_dir)
        
        # Copy ChromaDB files if they exist and temp directory doesn't have them
        if persist_path.exists() and persist_path.is_dir():
            # Check if we need to copy (temp doesn't exist or is missing key files)
            needs_copy = False
            if not temp_persist_path.exists():
                needs_copy = True
            elif not (temp_persist_path / "chroma.sqlite3").exists():
                # Check if source has the file
                if (persist_path / "chroma.sqlite3").exists():
                    needs_copy = True
            
            if needs_copy:
                import sys
                print(f"Copying ChromaDB from read-only mount to writable location: {temp_persist_dir}", file=sys.stderr)
                if temp_persist_path.exists():
                    shutil.rmtree(temp_persist_path)
                
                # Copy all files and directories recursively
                # Use copytree with proper error handling
                try:
                    shutil.copytree(
                        str(persist_path), 
                        temp_persist_dir, 
                        dirs_exist_ok=False,
                        copy_function=shutil.copy2  # Preserve metadata
                    )
                    
                    # Verify the copy by checking key files and directory structure
                    copied_ok = True
                    key_files = ["chroma.sqlite3"]
                    
                    # Check key files
                    for key_file in key_files:
                        src_file = persist_path / key_file
                        dst_file = temp_persist_path / key_file
                        if src_file.exists() and not dst_file.exists():
                            copied_ok = False
                            print(f"ERROR: Key file {key_file} was not copied successfully", file=sys.stderr)
                    
                    # Count files in source and destination to verify completeness
                    def count_files(path):
                        count = 0
                        for root, dirs, files in os.walk(path):
                            count += len(files)
                        return count
                    
                    src_count = count_files(str(persist_path))
                    dst_count = count_files(str(temp_persist_path))
                    
                    if src_count > 0 and dst_count < src_count:
                        print(f"WARNING: File count mismatch - source: {src_count}, destination: {dst_count}", file=sys.stderr)
                        copied_ok = False
                    
                    if copied_ok:
                        print(f"ChromaDB copied successfully to: {temp_persist_dir} ({dst_count} files)", file=sys.stderr)
                    else:
                        print(f"WARNING: ChromaDB copy may be incomplete at: {temp_persist_dir}", file=sys.stderr)
                        
                except Exception as copy_error:
                    print(f"ERROR: Failed to copy ChromaDB files: {copy_error}", file=sys.stderr)
                    # If copy fails, try to continue anyway - ChromaDB might be able to rebuild indices
                    if not temp_persist_path.exists():
                        temp_persist_path.mkdir(parents=True, exist_ok=True)
        
        persist_dir = temp_persist_dir
        persist_path = temp_persist_path
        # Ensure the temp directory exists
        persist_path.mkdir(parents=True, exist_ok=True)
    else:
        # Ensure directory exists
        persist_path.mkdir(parents=True, exist_ok=True)
    
    key = (persist_dir, collection_name)
    if key not in _pools:
        with _singleton_lock:
            if key not in _pools:
                try:
                    _pools[key] = _init_entry(persist_dir, collection_name, top_k)
                except Exception as e:
                    # Clear the pool entry on error so we can retry
                    if key in _pools:
                        del _pools[key]
                    raise RuntimeError(
                        f"Failed to initialize ChromaDB retriever at {persist_dir}: {e}"
                    ) from e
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

