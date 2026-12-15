"""Approved MCP diagnostics for run evidence and isolated experiments."""

from circuit_verify.agents.runner import DockerSimulationRunner
from circuit_verify.agents.tools import DiagnosticTools

tools = DiagnosticTools(DockerSimulationRunner())
server = tools.server

__all__ = ["DiagnosticTools", "server", "tools"]
