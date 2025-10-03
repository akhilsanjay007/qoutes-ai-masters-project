import os
from types import SimpleNamespace
from typing import Any, Dict, Iterable, List

import pytest


def _make_fake_resp(text: str):
    Message = SimpleNamespace
    Choice = SimpleNamespace
    resp = SimpleNamespace(
        choices=[Choice(message=Message(content=text))]
    )
    return resp


def test_init_missing_api_key_raises(monkeypatch):
    from app import generator as gen
    from types import SimpleNamespace

    # Ensure env key absent
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    # Replace module-bound SETTINGS with a stub that has no API key
    fake_settings = SimpleNamespace(
        keys=SimpleNamespace(openai_api_key=None),
        endpoints=SimpleNamespace(openai_base_url=None),
        llm=SimpleNamespace(openai_model="gpt-4o-mini"),
    )
    monkeypatch.setattr(gen, "SETTINGS", fake_settings, raising=False)

    with pytest.raises(RuntimeError):
        gen.OpenAIClient()


def test_init_with_api_key_ok(monkeypatch):
    from app import generator as gen

    # Provide API key only; no network calls in __init__
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")

    client = gen.OpenAIClient()
    # Internal attributes exist
    assert hasattr(client, "_client")
    assert hasattr(client, "_model")


def test_generate_returns_text(monkeypatch):
    from app import generator as gen

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    client = gen.OpenAIClient()

    captured: Dict[str, Any] = {}

    def fake_create(model: str, messages: List[Dict], max_tokens: int, temperature: float):
        captured["model"] = model
        captured["messages"] = messages
        captured["max_tokens"] = max_tokens
        captured["temperature"] = temperature
        return _make_fake_resp("hello world")

    # Patch the underlying OpenAI chat completions method
    chat = client._client.chat  # type: ignore[attr-defined]
    completions = chat.completions  # type: ignore[attr-defined]
    monkeypatch.setattr(completions, "create", fake_create, raising=True)

    out = client.generate("Say hi", system="system here", max_tokens=42, temperature=0.1)
    assert out == "hello world"
    assert captured["model"] == client._model
    # Verify messages structure
    assert captured["messages"][0]["role"] == "system"
    assert captured["messages"][1]["role"] == "user"


def test_stream_yields_chunks_fallback_stream(monkeypatch):
    from app import generator as gen

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    client = gen.OpenAIClient()

    # Force fallback path by breaking with_streaming_response
    chat = client._client.chat  # type: ignore[attr-defined]
    completions = chat.completions  # type: ignore[attr-defined]
    monkeypatch.setattr(completions, "with_streaming_response", None, raising=False)

    # Build a stream=True style iterator of chunks
    class Delta(SimpleNamespace):
        pass

    class Choice(SimpleNamespace):
        pass

    class Chunk(SimpleNamespace):
        pass

    chunks: List[Any] = [
        Chunk(choices=[Choice(delta=Delta(content="Hello "))]),
        Chunk(choices=[Choice(delta=Delta(content="world"))]),
        Chunk(choices=[Choice(delta=Delta(content="!"))]),
    ]

    def fake_create(model: str, messages: List[Dict], max_tokens: int, temperature: float, stream: bool):
        assert stream is True
        return iter(chunks)

    monkeypatch.setattr(completions, "create", fake_create, raising=True)

    out = "".join(client.stream("Hi", system="sys"))
    assert out == "Hello world!"


def test_generate_propagates_client_error(monkeypatch):
    from app import generator as gen

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    client = gen.OpenAIClient()

    chat = client._client.chat  # type: ignore[attr-defined]
    completions = chat.completions  # type: ignore[attr-defined]

    def boom(**kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(completions, "create", boom, raising=True)

    with pytest.raises(RuntimeError):
        client.generate("Anything")


