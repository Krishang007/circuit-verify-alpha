# Agent guidance

- Preserve deterministic verification behavior and saved run evidence compatibility.
- AI agents may propose experiments and diagnoses, but may not set verification verdicts or modify specifications, testbenches, or reference models.
- Keep simulator-specific behavior in adapters and engineering checks independent of AI libraries.
- Keep the default workflow local; do not add external transmission of circuit data.
- Add focused unit coverage for model validation and deterministic checks. Clearly report simulator-dependent tests that could not run.
- Ollama is the only inference provider. Keep all model traffic on loopback; do not add cloud providers.
- Diagnostic simulation runs use the controlled Docker runner with networking disabled. The AI may call only registered Pydantic-validated MCP tools.
- Count every additional simulator invocation, including candidate fix validation, against the three-call budget.
- A suggested correction requires passing simulation evidence and always requires human review before permanent application.
- Do not implement Jira, grading, frontend, RAG, or additional AI providers.
