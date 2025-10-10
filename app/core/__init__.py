"""Core modules for retrieval and orchestration, plus a simple language model client.

For compatibility, modules under `app/` still re-export from here.
Prefer importing from `app.core` in new code.
"""

from .orchestrator import Orchestrator  # noqa: F401
from .retriever import (
    get_chroma_retriever,
    retrieve,
    retrieve_texts,
)  # noqa: F401
from .generator import OpenAIClient  # noqa: F401


