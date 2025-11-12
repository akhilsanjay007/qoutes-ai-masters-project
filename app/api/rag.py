from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException
from starlette.concurrency import run_in_threadpool

from app.config import SETTINGS
from app.core.orchestrator import Orchestrator
from app.models.schemas import RAGRequest, RAGResponse


router = APIRouter()


@router.post("/rag", response_model=RAGResponse)
async def rag_answer(payload: RAGRequest) -> Dict[str, Any]:
    query = payload.query.strip()
    if not query:
        raise HTTPException(status_code=422, detail="query must be non-empty")

    # Use payload.top_k if provided, otherwise use default from settings (3)
    top_k = int(payload.top_k) if payload.top_k is not None else SETTINGS.retrieval.top_k
    
    try:
        orch = Orchestrator(top_k=top_k)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Orchestrator init failed: {exc}")

    def _do_answer() -> Dict[str, Any]:
        return orch.answer(query)

    result = await run_in_threadpool(_do_answer)
    return result


