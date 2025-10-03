import re
from typing import Dict, List

import pytest


def test_pipeline_formats_and_calls_llm(monkeypatch):
    # Stub retriever to return two quotes
    stub_results: List[Dict] = [
        {"text": "Hope is the thing with feathers.", "metadata": {"author": "Emily Dickinson"}},
        {"text": "Courage is grace under pressure.", "metadata": {"author": "Ernest Hemingway"}},
    ]

    import app.retriever as retr
    monkeypatch.setattr(retr, "retrieve_texts", lambda *a, **k: stub_results, raising=True)

    # Capture generator input; return a canned response
    calls = {}

    class StubGen:
        def generate(self, prompt: str, *, system: str, max_tokens: int = 256, temperature: float = 0.3) -> str:
            calls["prompt"] = prompt
            calls["system"] = system
            return "stubbed answer"

    import app.orchestrator as orch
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
    import app.retriever as retr
    monkeypatch.setattr(retr, "retrieve_texts", lambda *a, **k: [], raising=True)

    # Stub generator to capture inputs
    captured = {}

    class StubGen:
        def generate(self, prompt: str, *, system: str, max_tokens: int = 256, temperature: float = 0.3) -> str:
            captured["prompt"] = prompt
            captured["system"] = system
            return "ok"

    import app.orchestrator as orch
    monkeypatch.setattr(orch, "OpenAIClient", lambda: StubGen(), raising=True)

    o = orch.Orchestrator(top_k=2)
    out = o.run_pipeline("Any wisdom?")
    assert out == "ok"
    # Context section should be empty but present; at minimum question should appear
    assert "Any wisdom?" in (captured.get("system") or "")

