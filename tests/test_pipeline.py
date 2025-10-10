import re
from typing import Dict, List

import pytest
from fastapi.testclient import TestClient


def _make_test_app():
    from app.server.main import create_app
    return create_app()


def test_pipeline_formats_and_calls_llm(monkeypatch):
    # Stub retriever to return two quotes
    stub_results: List[Dict] = [
        {"text": "Hope is the thing with feathers.", "metadata": {"author": "Emily Dickinson"}},
        {"text": "Courage is grace under pressure.", "metadata": {"author": "Ernest Hemingway"}},
    ]

    import app.core.retriever as retr
    monkeypatch.setattr(retr, "retrieve_texts", lambda *a, **k: stub_results, raising=True)

    # Capture generator input; return a canned response
    calls = {}

    class StubGen:
        def generate(self, prompt: str, *, system: str, max_tokens: int = 256, temperature: float = 0.3) -> str:
            calls["prompt"] = prompt
            calls["system"] = system
            return "stubbed answer"

    import app.core.orchestrator as orch
    monkeypatch.setattr(orch, "OpenAIClient", lambda: StubGen(), raising=True)

    o = orch.Orchestrator(top_k=2)
    out = o.run_pipeline("What is resilience?")
    assert out == "stubbed answer"

    # Verify bullet formatting exists inside system prompt
    sys_msg = calls.get("system") or ""
    assert '- "Hope is the thing with feathers." — Emily Dickinson' in sys_msg
    assert '- "Courage is grace under pressure." — Ernest Hemingway' in sys_msg
    assert "What is resilience?" in sys_msg


def test_pipeline_handles_no_results(monkeypatch):
    # Stub empty retrieval
    import app.core.retriever as retr
    monkeypatch.setattr(retr, "retrieve_texts", lambda *a, **k: [], raising=True)

    # Stub generator to capture inputs
    captured = {}

    class StubGen:
        def generate(self, prompt: str, *, system: str, max_tokens: int = 256, temperature: float = 0.3) -> str:
            captured["prompt"] = prompt
            captured["system"] = system
            return "ok"

    import app.core.orchestrator as orch
    monkeypatch.setattr(orch, "OpenAIClient", lambda: StubGen(), raising=True)

    o = orch.Orchestrator(top_k=2)
    out = o.run_pipeline("Any wisdom?")
    assert out == "ok"
    # Context section should be empty but present; at minimum question should appear
    assert "Any wisdom?" in (captured.get("system") or "")


def test_quotes_endpoint_q_substring_filters(monkeypatch):
    # Build a tiny in-memory dataset
    sample = [
        {"text": "Hope is the thing with feathers.", "author": "Emily Dickinson", "categories": ["poetry"], "source": "Poem"},
        {"text": "Courage is grace under pressure.", "author": "Ernest Hemingway", "categories": ["courage"], "source": "Quote"},
        {"text": "To grieve is to love.", "author": "Unknown", "categories": ["grief", "love"], "source": "Saying"},
    ]

    # Monkeypatch dataset loader to return our sample
    import app.services.dataset as ds
    monkeypatch.setattr(ds, "get_dataset", lambda: sample, raising=True)

    app = _make_test_app()
    client = TestClient(app)

    # Query with q="grief" should only return the third record
    r = client.get("/api/quotes", params={"q": "grief", "page": 1, "page_size": 50})
    assert r.status_code == 200
    data = r.json()
    texts = [it.get("text", "") for it in data.get("items", [])]
    assert any("grieve" in t.lower() or "grief" in t.lower() for t in texts)
    # And should not match the first two when filtered further by category
    r2 = client.get("/api/quotes", params={"q": "grief", "category": "poetry", "page": 1, "page_size": 50})
    assert r2.status_code == 200
    data2 = r2.json()
    assert data2.get("total", 0) == 0

