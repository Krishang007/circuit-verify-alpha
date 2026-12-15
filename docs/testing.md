# Testing

Run `python -m pytest -q`. Pytest's cache provider is disabled in project configuration so tests do not try to write `.pytest_cache` in read-only container workspaces.

## Test classes

- Unit tests validate Pydantic schemas, YAML, deterministic checks, MCP tool contracts, Ollama discovery, and graph control flow with a scripted structured model.
- Mocked recovery tests exercise invalid component IDs, omitted units, non-positive values, correction retries, retry exhaustion, and ungrounded LLM calculations. These are not live model accuracy tests.
- Regression/integration tests run ngspice, GHDL, and Verilator through the existing fixture suite and check saved replay behavior.
- Docker tests run with the image's network disabled. The host orchestration path also invokes candidate simulations with `--network none`.
- Live AI checks use an installed local Ollama model and are opt-in; they are reported separately from mocked tests.

Run only the connectivity/structured-output test with `CIRCUIT_VERIFY_LIVE_OLLAMA=1 CIRCUIT_VERIFY_TEST_MODEL=qwen3:1.7b python -m pytest tests/integration/test_live_ollama.py -q`. The live full investigation is `circuit-verify investigate RUN_ID --model qwen3:1.7b`; its report records inference calls, argument retries, simulator calls, latency, and measured evidence.

The benchmark command `python benchmarks/agent_investigation.py --model qwen3:1.7b` records an actual live run. Without `--model`, only deterministic verification/diagnostics are measured. The script does not fabricate or ship benchmark values.
