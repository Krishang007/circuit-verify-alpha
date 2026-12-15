"""Local-only Ollama discovery and LangChain model construction."""

from __future__ import annotations

import json
import re
import urllib.error
from urllib.parse import urlsplit
import urllib.request


class OllamaUnavailable(RuntimeError):
    pass


class OllamaProvider:
    def __init__(self, base_url: str = "http://127.0.0.1:11434", timeout_seconds: float = 60):
        parts = urlsplit(base_url)
        if (parts.scheme != "http" or parts.hostname not in {"127.0.0.1", "localhost"}
                or parts.username or parts.password or parts.path not in {"", "/"}
                or parts.query or parts.fragment):
            raise ValueError("Ollama must use a local loopback URL")
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def list_models(self) -> list[str]:
        request = urllib.request.Request(self.base_url + "/api/tags", headers={"Accept": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                payload = json.loads(response.read())
        except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise OllamaUnavailable(f"Ollama is unavailable at {self.base_url}: {exc}") from exc
        return sorted({row["name"] for row in payload.get("models", []) if isinstance(row.get("name"), str)})

    def get_model(self, name: str):
        if not re.fullmatch(r"[A-Za-z0-9_.-]+(?::[A-Za-z0-9_.-]+)?", name):
            raise ValueError("Invalid local model name")
        models = self.list_models()
        if name not in models:
            raise OllamaUnavailable(f"Model {name!r} is not installed locally. Installed models: {', '.join(models) or '(none)'}")
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=name,
            base_url=self.base_url,
            temperature=0,
            client_kwargs={"timeout": self.timeout_seconds, "trust_env": False},
        )
