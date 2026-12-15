# Development

## Environment

Use Python 3.12 and install the project extras with `python -m pip install -e '.[agent,test]'`. Install ngspice, GHDL, and Verilator for native suite runs. For agent diagnostics, install Docker Desktop, build the runner image as `circuit-verify:latest`, and install Ollama natively on the host. Pull a local model such as `qwen3:1.7b` for development or `qwen3:8b` for the configured default.

## Run commands

`circuit-verify doctor` checks host tooling and the local Ollama endpoint. `circuit-verify models` lists installed model tags. Use `circuit-verify investigate RUN_ID --model qwen3:1.7b --timeout 90` to choose a model and request timeout. Set `CIRCUIT_VERIFY_SIM_IMAGE` to select the Docker simulator image and `CIRCUIT_VERIFY_OLLAMA_TIMEOUT` to set a default timeout.

## Architecture rules

Keep simulator execution behind `SimulationRunner`; the production agent uses Docker with networking disabled and a temporary design-only workspace. Use `NativeSimulationRunner` or a fake runner only in tests. Keep engineering verdicts deterministic. MCP may expose only run-scoped reads and bounded diagnostics. Proposed changes are copied into a temporary candidate, validated by simulation, and reported for human review; never apply them to the source design automatically.

## Tests and benchmarks

Run `python -m pytest -q`. Mocked workflow tests use a scripted structured model and fake runner; they do not count as live AI tests. The live benchmark is opt-in: `python benchmarks/agent_investigation.py --model qwen3:1.7b`. It writes actual observed measurements to `benchmarks/latest-results.json`; do not interpret a mocked unit result as an LLM accuracy result.
