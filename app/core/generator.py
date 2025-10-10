import os
from typing import Iterable, Optional

from app.config import SETTINGS


class OpenAIClient:
    """Lightweight wrapper around the OpenAI chat completions API."""

    def __init__(self) -> None:
        try:
            from openai import OpenAI  # type: ignore
        except Exception as exc:  # pragma: no cover - import dependency
            raise RuntimeError("openai package is required: pip install openai") from exc

        api_key = SETTINGS.keys.openai_api_key or os.getenv("OPENAI_API_KEY")
        base_url = SETTINGS.endpoints.openai_base_url or os.getenv("OPENAI_BASE_URL")
        if not api_key:
            raise RuntimeError("Missing OPENAI_API_KEY in environment")

        self._model = SETTINGS.llm.openai_model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self._client = OpenAI(api_key=api_key, base_url=base_url) if base_url else OpenAI(api_key=api_key)

    def generate(self, prompt: str, *, system: Optional[str] = None, max_tokens: int = 256, temperature: Optional[float] = None) -> str:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        # Prefer configured temperature unless an explicit override is passed
        effective_temperature = SETTINGS.llm.openai_temperature if temperature is None else temperature

        resp = self._client.chat.completions.create(
            model=self._model,
            messages=messages,
            max_tokens=max_tokens,
            temperature=effective_temperature,
        )
        choice = resp.choices[0]
        return (choice.message.content or "").strip()

    def stream(self, prompt: str, *, system: Optional[str] = None, max_tokens: int = 256, temperature: Optional[float] = None) -> Iterable[str]:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        # Prefer configured temperature unless an explicit override is passed
        effective_temperature = SETTINGS.llm.openai_temperature if temperature is None else temperature

        try:
            with self._client.chat.completions.with_streaming_response.create(
                model=self._model,
                messages=messages,
                max_tokens=max_tokens,
                temperature=effective_temperature,
            ) as stream:
                for event in stream:
                    for ch in getattr(event, "choices", []) or []:
                        delta = getattr(getattr(ch, "delta", None), "content", None)
                        if delta:
                            yield delta
                return
        except Exception:
            pass

        resp = self._client.chat.completions.create(
            model=self._model,
            messages=messages,
            max_tokens=max_tokens,
            temperature=effective_temperature,
            stream=True,
        )
        for chunk in resp:
            try:
                delta = chunk.choices[0].delta.content  # type: ignore[attr-defined]
            except Exception:
                delta = None
            if delta:
                yield delta


__all__ = ["OpenAIClient"]


