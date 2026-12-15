# circuit-verify

Local-first CLI for repeatable analog and digital circuit verification. The original alpha workflow runs ngspice netlists and cocotb tests through GHDL or Verilator, stores evidence under `runs/`, replays saved designs, and can investigate failures with an optional local Ollama model.

## Quick start

Use Python 3.12 and install the project and development extras:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[agent,test]'
```

Install ngspice, Verilator, and GHDL for native analog/digital simulation. Install Docker Desktop and build the isolated experiment image with `docker build -t circuit-verify:latest .`. Install Ollama natively on macOS to use Apple Silicon inference; the deterministic verification path works without it. Pull a local model such as `ollama pull qwen3:8b` (or a smaller compatible model such as `qwen3:1.7b`).

```sh
circuit-verify doctor
circuit-verify run
circuit-verify run --design examples/faulty/broken.cir
circuit-verify replay RUN_ID
circuit-verify models
circuit-verify investigate RUN_ID --model qwen3:8b --timeout 90
circuit-verify mcp
python -m pytest -q
```

The host LangGraph orchestrator uses Ollama through `127.0.0.1` and invokes each additional simulation through a Docker runner (`--network none`, read-only container root, resource limits, temporary design-only mount). Configure the image with `CIRCUIT_VERIFY_SIM_IMAGE` and the model call timeout with `CIRCUIT_VERIFY_OLLAMA_TIMEOUT`. MCP exposes only run-scoped reads and validated diagnostic/repair experiments; there is no arbitrary shell tool.

For supported RC low-pass and high-pass netlists, the analyzer parses actual R/C identifiers and computes cutoff/gain quantities in Python. Agent-selected components must match those parsed identifiers. Invalid arguments receive at most two model correction attempts; those do not consume the three-simulation budget. Unsupported numerical claims are excluded, and a diagnosis stays inconclusive until simulation evidence supports a candidate.

The `examples/` tree is organized into `analog/`, `digital/`, and `faulty/`. Root-level examples remain as compatibility copies for existing workflows. Configuration is in `verify.yaml`. See [docs/architecture.md](docs/architecture.md), [docs/development.md](docs/development.md), [docs/testing.md](docs/testing.md), and [docs/PRD.md](docs/PRD.md).

Native runs execute local trusted inputs; this prototype does not sandbox arbitrary circuits. AI can select only registered diagnostic experiments and cannot set the original verdict or edit specifications, testbenches, or reference models.
