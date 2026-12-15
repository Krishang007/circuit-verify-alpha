# Architecture

```mermaid
flowchart TD
  CLI[Typer CLI] --> CFG[Configuration and Pydantic models]
  CLI --> CORE[Run orchestration and evidence store]
  CORE --> AD[Simulator adapters]
  AD --> NG[ngspice]
  AD --> HDL[GHDL / Verilator + cocotb]
  AD --> LT[LTspice text import]
  CORE --> CHECK[Deterministic verification checks]
  CHECK --> REPORT[JSON and Markdown evidence]
  CORE --> AGENT[Optional LangGraph investigation]
  AGENT --> MCP[Approved FastMCP diagnostic tools]
  MCP --> CORE
```

## Phase 2 agent investigation flow

```mermaid
flowchart TD
  FAIL[Failed deterministic run] --> LOAD[Load run details and design through MCP]
  LOAD --> ANALYZE[LangGraph: analyze failure and form hypothesis]
  ANALYZE --> SELECT[LangChain ChatOllama selects an experiment]
  SELECT --> VALIDATE[Pydantic validates tool name and arguments]
  VALIDATE --> MCP[FastMCP approved diagnostic]
  MCP --> RUNNER[Controlled host runner]
  RUNNER --> DOCKER[Docker simulation: network none, resource limits]
  DOCKER --> EVIDENCE[Measured evidence and saved run]
  EVIDENCE --> EVAL[LangGraph evaluates hypothesis]
  EVAL --> GATE{Supported candidate or budget exhausted?}
  GATE -->|No, budget remains| SELECT
  GATE -->|Validated candidate PASS| HUMAN[Correction proposal for human review]
  GATE -->|No sufficient evidence| STOP[Inconclusive report]
```

The `src/circuit_verify` package is the primary architecture. `circuit_verify.models` contains domain records; `verification` owns deterministic decisions; `adapters` encapsulates simulator-specific lifecycles; `agents` owns the typed LangGraph workflow and `mcp` owns the approved FastMCP tool registry. The existing alpha persistence and standard run path remain in `compat.py` while legacy `cv.*` imports are retained. This preserves run JSON during migration.

## Adapter pattern

`SimulatorAdapter` defines `validate_input`, `prepare`, `execute`, `parse_results`, and `cleanup`. `NgspiceAdapter` and `GHDLAdapter` can evolve their command details independently. The run coordinator should depend on this interface, not on simulator command lines. `LTspiceWaveformAdapter` reads exported data; it does not claim to simulate LTspice.

## Dependency injection

The agent graph receives a `SimulationRunner` implementation. `DockerSimulationRunner` is the production default; tests can inject `NativeSimulationRunner` or a fake runner. MCP tools receive that runner in their constructor, so they do not know whether an experiment uses Docker or a deterministic test double.

## Pydantic and verdict ownership

Models reject unknown fields and non-finite numbers. YAML and MCP arguments are validated before use. Check functions create PASS/FAIL/ERROR results from measured data. Agent output is advisory evidence only and cannot be passed into the checker as a verdict.
