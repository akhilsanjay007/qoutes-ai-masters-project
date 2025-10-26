"""Central app configuration loaded from environment (.env).

Provides:
- Keys (API keys)
- Endpoints (OpenAI base URL)
- Retrieval defaults (Chroma paths, collection, top_k, embedding model)
- LLM defaults (system prompt, model name)
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

try:
    from dotenv import load_dotenv  # type: ignore
except Exception:  # pragma: no cover
    load_dotenv = None  # type: ignore


# NOTE: this file lives at app/config/__init__.py; the repo root is two levels up
PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]

PROMPT_TEMPLATE = (
    """You are a compassionate assistant who responds with empathy and reflection.

Your answer must always:
1. Begin with an empathetic acknowledgement of what the user said.
   - Vary the wording naturally:
     - "I hear the depth of what you’re feeling..."
     - "It sounds like this is very meaningful to you..."
     - "I’m sorry you’re going through this..."
     - "That’s a beautiful way to see the world..."
2. Introduce quotes not as a list, but by weaving them into the reflection.
   - Example: "As Viktor Frankl once observed, '...,' which reminds us that..."
   - Always include the author’s name.
3. After each quote, explain its meaning and connect it back to the user’s prompt.
4. End with a supportive or thoughtful conclusion that empowers the user.

Quote Count Requirement:
- Use up to {num_quotes} distinct quotes from the Context when available.
- If fewer quotes are available, use all available quotes.

Special Safety Rule:
- If the user mentions harming themselves or others:
  - Start by expressing deep concern and urge them to seek immediate help
    (e.g., "If you’re in the U.S., please dial 988 or visit 988lifeline.org").
  - Only after the safety note, gently weave in quotes and reflections,
    but never trivialize their disclosure.

Quoting Policy:
- When using quotes from the Context, quote them verbatim with quotation marks.
- Include the author’s name if available.
- Do not paraphrase or fabricate quotes that are not present in the Context.

Context quotes (retrieved from knowledge base):
{context}

User question:
{question}
"""
)


def _load_dotenv_if_available() -> None:
    if load_dotenv is None:
        return
    env_path = PROJECT_ROOT / ".env"
    if env_path.exists():
        load_dotenv(dotenv_path=env_path)


def _env_str(name: str, default: Optional[str] = None) -> Optional[str]:
    return os.getenv(name, default)


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except Exception:
        return default


def _env_path(name: str, default_relative: Optional[str]) -> Path:
    raw = os.getenv(name)
    if raw and raw.strip():
        return Path(raw).expanduser().resolve()
    if default_relative is None:
        return PROJECT_ROOT
    return (PROJECT_ROOT / default_relative).resolve()


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except Exception:
        return default


@dataclass(frozen=True)
class KeysConfig:
    openai_api_key: Optional[str]
    azure_speech_key: Optional[str]


@dataclass(frozen=True)
class EndpointsConfig:
    openai_base_url: Optional[str]
    azure_speech_region: Optional[str]


@dataclass(frozen=True)
class PathsConfig:
    chroma_db_dir: Path
    quotes_dataset: Path


@dataclass(frozen=True)
class RetrievalConfig:
    collection_name: str
    top_k: int
    embedding_model_name: str


@dataclass(frozen=True)
class LLMConfig:
    system_prompt: str
    openai_model: str
    openai_temperature: float


@dataclass(frozen=True)
class AzureSpeechDefaults:
    voice_name: str
    # One of SpeechSynthesisOutputFormat names; we will map to SDK enum in code
    audio_format: str
    default_style: str
    style_degree: float
    prosody_rate: str
    prosody_pitch: str
    prosody_volume: str


@dataclass(frozen=True)
class Settings:
    project_root: Path
    keys: KeysConfig
    endpoints: EndpointsConfig
    paths: PathsConfig
    retrieval: RetrievalConfig
    llm: LLMConfig
    azure_speech: AzureSpeechDefaults


def load_settings() -> Settings:
    _load_dotenv_if_available()

    keys = KeysConfig(
        openai_api_key=_env_str("OPENAI_API_KEY"),
        azure_speech_key=_env_str("AZURE_SPEECH_KEY"),
    )

    endpoints = EndpointsConfig(
        openai_base_url=_env_str("OPENAI_BASE_URL"),
        azure_speech_region=_env_str("AZURE_SPEECH_REGION"),
    )

    paths = PathsConfig(
        chroma_db_dir=_env_path("CHROMA_DB_DIR", "chroma/quotes"),
        quotes_dataset=_env_path("QUOTES_DATA_PATH", "data/quotes.jsonl"),
    )

    retrieval = RetrievalConfig(
        collection_name=_env_str("CHROMA_COLLECTION_NAME", "quotes") or "quotes",
        top_k=_env_int("RETRIEVAL_TOP_K", 3),
        embedding_model_name=_env_str("EMBEDDING_MODEL_NAME", "sentence-transformers/all-mpnet-base-v2")
        or "sentence-transformers/all-mpnet-base-v2",
    )

    llm = LLMConfig(
        system_prompt=PROMPT_TEMPLATE,
        openai_model=_env_str("OPENAI_MODEL", "gpt-4o-mini") or "gpt-4o-mini",
        openai_temperature=_env_float("OPENAI_TEMPERATURE", 0.0),
    )

    azure_speech = AzureSpeechDefaults(
        voice_name=_env_str("AZURE_SPEECH_VOICE_NAME", "en-US-GuyNeural") or "en-US-GuyNeural",
        audio_format=_env_str("AZURE_SPEECH_AUDIO_FORMAT", "Audio48Khz192KBitRateMonoMp3")
        or "Audio48Khz192KBitRateMonoMp3",
        default_style=_env_str("AZURE_SPEECH_DEFAULT_STYLE", "empathetic") or "empathetic",
        style_degree=float(_env_str("AZURE_SPEECH_STYLE_DEGREE", "1.3") or 1.3),
        prosody_rate=_env_str("AZURE_SPEECH_PROSODY_RATE", "-15%") or "-15%",
        prosody_pitch=_env_str("AZURE_SPEECH_PROSODY_PITCH", "-3st") or "-3st",
        prosody_volume=_env_str("AZURE_SPEECH_PROSODY_VOLUME", "-1dB") or "-1dB",
    )

    return Settings(
        project_root=PROJECT_ROOT,
        keys=keys,
        endpoints=endpoints,
        paths=paths,
        retrieval=retrieval,
        llm=llm,
        azure_speech=azure_speech,
    )


SETTINGS: Settings = load_settings()



