import json

import pytest
import asyncio

from circuit_verify.agents.ollama import OllamaProvider, OllamaUnavailable
from circuit_verify.agents.workflow import investigate


def test_provider_lists_local_models(monkeypatch):
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self):
            return json.dumps({"models": [{"name": "qwen3:8b"}, {"name": "llama3.2:3b"}]}).encode()

    monkeypatch.setattr("urllib.request.urlopen", lambda request, timeout: Response())
    assert OllamaProvider().list_models() == ["llama3.2:3b", "qwen3:8b"]


def test_provider_refuses_non_loopback_endpoint():
    for url in ("https://example.com", "http://127.0.0.1:11434@attacker.example"):
        with pytest.raises(ValueError):
            OllamaProvider(base_url=url)


def test_unavailable_model_returns_a_graceful_report(monkeypatch):
    def fail(self, name):
        raise OllamaUnavailable("test Ollama offline")

    monkeypatch.setattr(OllamaProvider, "get_model", fail)
    result = asyncio.run(investigate("0123456789ab", "qwen3:8b"))
    assert result["status"] == "UNAVAILABLE"
    assert result["simulation_calls"] == 0
    assert "test Ollama offline" in result["error"]
