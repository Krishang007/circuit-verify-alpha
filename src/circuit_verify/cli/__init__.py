"""Typer command line entry point."""

import asyncio
import json
import os
import shutil
import subprocess
from pathlib import Path

import typer

from circuit_verify import core

app = typer.Typer(no_args_is_help=True)


def emit(results):
    for result in results:
        print(json.dumps(result))
    raise typer.Exit(max({"PASS": 0, "FAIL": 1, "ERROR": 2}[r["status"]] for r in results))


def error(exc):
    typer.echo(str(exc), err=True)
    raise typer.Exit(2)


@app.command()
def run(config: Path = Path("verify.yaml"), design: Path | None = None):
    try:
        spec = core.config(config)
        paths = [design] if design else [config.parent / p for p in spec.designs]
        emit([core.run(path, spec.cutoff_hz) for path in paths])
    except typer.Exit:
        raise
    except Exception as exc:
        error(exc)


@app.command()
def replay(run_id: str):
    try:
        record, source = core.load(run_id)
        emit([core.run(source, record["limits"], record.get("vectors"), run_id)])
    except typer.Exit:
        raise
    except Exception as exc:
        error(exc)


@app.command()
def investigate(run_id: str, model: str = "qwen3:8b", timeout: float = 60):
    try:
        from circuit_verify.agents import investigate as diagnose
        timeout = float(os.getenv("CIRCUIT_VERIFY_OLLAMA_TIMEOUT", str(timeout)))
        if timeout <= 0:
            raise ValueError("Timeout must be greater than zero")
        print(json.dumps(asyncio.run(diagnose(run_id, model, timeout_seconds=timeout)), indent=2))
    except Exception as exc:
        error(f"Diagnosis unavailable. {exc}")


@app.command()
def mcp():
    from circuit_verify.mcp import server
    server.run()


@app.command()
def models():
    """List models installed in the local Ollama instance."""
    from circuit_verify.agents.ollama import OllamaProvider, OllamaUnavailable
    try:
        installed = OllamaProvider().list_models()
    except OllamaUnavailable as exc:
        print(json.dumps({"available": False, "models": [], "error": str(exc)}, indent=2))
        raise typer.Exit(2)
    print(json.dumps({"available": True, "models": installed}, indent=2))


@app.command()
def doctor():
    """Check Python packages, simulators, and local Ollama availability."""
    checks = {}
    for tool in ("ngspice", "ghdl", "verilator"):
        executable = shutil.which(tool)
        info = None
        if executable:
            try:
                result = subprocess.run([executable, "--version"], capture_output=True, text=True, timeout=5)
                lines = [line.strip() for line in (result.stdout + result.stderr).splitlines()
                         if line.strip() and set(line.strip()) != {"*"}]
                info = lines[0] if lines else "version command returned no text"
            except Exception as exc:
                info = str(exc)
        checks[tool] = {"available": bool(executable), "version": info}
    from circuit_verify.agents.ollama import OllamaProvider, OllamaUnavailable
    try:
        installed_models = OllamaProvider(timeout_seconds=2).list_models()
        checks["ollama"] = {"available": True, "endpoint": "loopback",
                            "models": installed_models,
                            "default_model_ready": "qwen3:8b" in installed_models}
    except OllamaUnavailable as exc:
        checks["ollama"] = {"available": False, "endpoint": "loopback", "error": str(exc)}
    checks["python_packages"] = {}
    from importlib.util import find_spec
    for package in ("numpy", "pydantic", "typer", "cocotb", "langgraph", "langchain_ollama", "mcp", "pytest"):
        checks["python_packages"][package] = find_spec(package) is not None
    docker = shutil.which("docker")
    image = os.getenv("CIRCUIT_VERIFY_SIM_IMAGE", "circuit-verify:latest")
    local_image = False
    if docker:
        try:
            local_image = subprocess.run([docker, "image", "inspect", image],
                                         capture_output=True, timeout=5).returncode == 0
        except Exception:
            pass
    checks["simulation_container"] = {"docker_available": bool(docker), "image": image,
                                       "image_available": local_image}
    print(json.dumps(checks, indent=2))


if __name__ == "__main__":
    app()
