# Product requirements

## Goal

Provide a local-first CLI that simulates analog and digital designs, applies deterministic engineering specifications, preserves replayable evidence, and optionally investigates failures with local AI.

## Phase 1 scope

- Run RC netlists and VHDL, Verilog, and SystemVerilog threshold-detector fixtures.
- Import a saved LTspice text waveform for cutoff measurement.
- Return deterministic PASS, FAIL, or ERROR outcomes.
- Save JSON and Markdown reports, design hash, tool version, logs, and replay inputs.
- Offer optional Ollama/LangGraph investigation using approved experiments only.
- Check the local environment with `doctor`.

## Product constraints

Verification must work without AI. AI never controls the original verdict or changes specifications, testbenches, or reference models. No circuit data is sent externally by default. Permanent edits require human approval. No Jira, grading, frontend, RAG, cloud inference, or commercial EDA integration in this phase.

## Later candidates

Typed per-design specification files, richer analog metrics, 555 timer fixtures, stronger replay provenance, isolated candidate validation, and CI portability.

## Phase 2 AI layer

Use Ollama as the only model provider. LangGraph separates failure analysis, hypothesis generation, model-selected experiment planning, Pydantic argument validation, MCP tool execution, evidence collection, and hypothesis evaluation. Every diagnostic simulation runs through a host-controlled Docker runner with networking disabled. The graph permits at most three simulator invocations, including repair validation. A correction is only reported after a candidate simulation passes, and permanent edits remain a human action.
