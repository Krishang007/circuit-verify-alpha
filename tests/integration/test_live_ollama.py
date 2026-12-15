"""Opt-in live local model test; mocked agent tests live under tests/unit."""

import asyncio
import os

import pytest
from pydantic import BaseModel, ConfigDict

from circuit_verify.agents.ollama import OllamaProvider

pytestmark = pytest.mark.skipif(
    os.getenv("CIRCUIT_VERIFY_LIVE_OLLAMA") != "1",
    reason="Set CIRCUIT_VERIFY_LIVE_OLLAMA=1 to call the host Ollama model",
)


class LocalProbe(BaseModel):
    model_config = ConfigDict(extra="forbid")
    available: bool


def test_live_ollama_structured_output():
    async def run():
        model = OllamaProvider(timeout_seconds=120).get_model(os.getenv("CIRCUIT_VERIFY_TEST_MODEL", "qwen3:1.7b"))
        response = await model.with_structured_output(LocalProbe).ainvoke("Return available=true.")
        return response.available

    assert asyncio.run(run()) is True
