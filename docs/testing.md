# Testing

Run `python -m pytest -q`. Pytest's cache provider is disabled in project configuration so tests do not try to write `.pytest_cache` in read-only container workspaces.

## Test classes

- Unit tests validate Pydantic schemas, YAML, deterministic checks, MCP tool contracts, Ollama discovery, and graph control flow with a scripted structured model.
- Regression/integration tests run ngspice, GHDL, and Verilator through the existing fixture suite and check saved replay behavior.
- Docker tests run with the image's network disabled. The host orchestration path also invokes candidate simulations with `--network none`.
- Live AI checks use an installed local Ollama model and are opt-in; they are reported separately from mocked tests.

The benchmark command `python benchmarks/agent_investigation.py --model qwen3:1.7b` records an actual live run. Without `--model`, only deterministic verification/diagnostics are measured. The script does not fabricate or ship benchmark values.
