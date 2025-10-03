import os
from typing import Dict, Iterable, List, Optional

from app.generator import OpenAIClient
from app.retriever import retrieve_texts
from app.config import SETTINGS


def _format_context(results: List[Dict], max_chars: int = 1200) -> str:
    parts: List[str] = []
    for r in results:
        text = (r.get("text") or "").strip()
        meta = r.get("metadata") or {}
        author = meta.get("author")
        source = meta.get("source")
        trad = meta.get("tradition")
        header_bits = [b for b in [trad, author, source] if b]
        header = " | ".join(header_bits)
        if header:
            parts.append(f"[{header}]\n{text}")
        else:
            parts.append(text)
    ctx = "\n\n".join(parts)
    if len(ctx) > max_chars:
        return ctx[: max_chars] + "..."
    return ctx


class Orchestrator:
    """Combines vector retrieval with LLM generation."""

    def __init__(
        self,
        *,
        persist_dir: str = str(SETTINGS.paths.chroma_db_dir),
        collection_name: str = SETTINGS.retrieval.collection_name,
        top_k: int = SETTINGS.retrieval.top_k,
        system_prompt: Optional[str] = None,
    ) -> None:
        self.persist_dir = persist_dir
        self.collection_name = collection_name
        self.top_k = top_k
        self.system_prompt = system_prompt or SETTINGS.llm.system_prompt
        self.llm = OpenAIClient()

    def build_prompt(self, query: str, ctx: str) -> str:
        # User message kept minimal; PROMPT_TEMPLATE (system) contains full instructions
        return "Write your best possible answer:"

    def answer(self, query: str) -> Dict:
        results = retrieve_texts(
            query,
            top_k=self.top_k,
            persist_dir=self.persist_dir,
            collection_name=self.collection_name,
        )
        ctx = _format_context(results)
        prompt = self.build_prompt(query, ctx)
        system_filled = self.system_prompt.format(context=ctx, question=query, num_quotes=self.top_k)
        text = self.llm.generate(prompt, system=system_filled, max_tokens=512)
        return {"answer": text, "context": results}

    def stream_answer(self, query: str) -> Iterable[str]:
        results = retrieve_texts(
            query,
            top_k=self.top_k,
            persist_dir=self.persist_dir,
            collection_name=self.collection_name,
        )
        ctx = _format_context(results)
        prompt = self.build_prompt(query, ctx)
        system_filled = self.system_prompt.format(context=ctx, question=query, num_quotes=self.top_k)
        return self.llm.stream(prompt, system=system_filled, max_tokens=512)

    def run_pipeline(self, user_query: str) -> str:
        """High-level entrypoint used by integration tests.

        - Retrieves top-k quotes
        - Formats a bullet list of quotes ( - "QUOTE" — AUTHOR )
        - Builds/uses the system prompt template
        - Calls LLM and returns final answer string
        - Does not crash on empty retrieval; proceeds with empty context
        """
        results = retrieve_texts(
            user_query,
            top_k=self.top_k,
            persist_dir=self.persist_dir,
            collection_name=self.collection_name,
        )
        # Format as bullet list
        bullets: List[str] = []
        for r in results or []:
            text = (r.get("text") or "").strip()
            meta = r.get("metadata") or {}
            author = meta.get("author") or "Unknown"
            if text:
                bullets.append(f'- "{text}" — {author}')
        ctx = "\n".join(bullets)
        system_filled = self.system_prompt.format(context=ctx, question=user_query, num_quotes=self.top_k)
        # Minimal user prompt
        prompt = "Write your best possible answer:"
        return self.llm.generate(prompt, system=system_filled, max_tokens=512)


__all__ = ["Orchestrator"]


