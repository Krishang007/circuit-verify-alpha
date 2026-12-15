"""Controlled simulation runner boundary used by AI diagnostics."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Protocol

from circuit_verify import compat


class SimulationRunner(Protocol):
    def run(self, source: Path, limits: tuple[float, float] | list[float],
            vectors: list[list[int]] | None = None, parent: str | None = None) -> dict: ...


class NativeSimulationRunner:
    """Explicitly injected runner for tests and trusted native development."""

    def run(self, source, limits, vectors=None, parent=None):
        return compat.run(source, limits, vectors=vectors, parent=parent)


class DockerSimulationRunner:
    """Run one candidate in a network-isolated, resource-limited container."""

    def __init__(self, image: str | None = None, timeout_seconds: int = 210):
        self.image = image or os.getenv("CIRCUIT_VERIFY_SIM_IMAGE", "circuit-verify:latest")
        self.timeout_seconds = timeout_seconds

    def run(self, source, limits, vectors=None, parent=None):
        docker = shutil.which("docker")
        if not docker:
            raise RuntimeError("Docker is required for agent experiments; install Docker or inject a native runner")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/:@-]{0,254}", self.image):
            raise ValueError("Invalid local simulator image reference")
        inspected = subprocess.run([docker, "image", "inspect", self.image],
                                   capture_output=True, text=True, timeout=10)
        if inspected.returncode != 0:
            raise RuntimeError(f"Simulator image {self.image!r} is not available locally; build it before investigation")
        source = Path(source).resolve()
        if not source.is_file():
            raise FileNotFoundError(f"Candidate design does not exist: {source}")

        run_root = Path(compat.ROOT).resolve()
        run_root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="agent-job-", dir=run_root) as temp:
            workspace = Path(temp)
            os.chmod(workspace, 0o777)
            design_dir = workspace / "design"
            design_dir.mkdir(mode=0o777)
            staged_source = design_dir / ("candidate" + source.suffix.lower())
            shutil.copyfile(source, staged_source)
            request = {
                "design": f"/cv-job/design/{staged_source.name}",
                "limits": list(limits),
                "vectors": vectors,
                "parent": parent,
                "output": "/cv-job/result.json",
                "run_root": "/cv-job/runs",
            }
            (workspace / "request.json").write_text(json.dumps(request), encoding="utf-8")
            command = [
                docker, "run", "--pull=never", "--rm", "--network", "none", "--read-only",
                "--cap-drop=ALL", "--security-opt=no-new-privileges", "--pids-limit=128",
                "--memory=2g", "--cpus=2",
                "--tmpfs", "/tmp:rw,nosuid,nodev,size=512m",
                "--env", "HOME=/tmp",
                "--mount", f"type=bind,source={workspace},target=/cv-job",
                "--entrypoint", "python", self.image,
                "-m", "circuit_verify.worker", "/cv-job/request.json",
            ]
            try:
                subprocess.run(command, check=True, capture_output=True, text=True,
                               timeout=self.timeout_seconds)
            except subprocess.CalledProcessError as exc:
                details = (exc.stderr or exc.stdout or str(exc))[-2000:]
                raise RuntimeError(f"Simulation container failed: {details}") from exc
            result_path = workspace / "result.json"
            if not result_path.is_file():
                raise RuntimeError("Simulation container exited without a result record")
            result = json.loads(result_path.read_text(encoding="utf-8"))
            saved_run = workspace / "runs" / result["id"]
            if saved_run.is_dir():
                destination = run_root / result["id"]
                shutil.copytree(saved_run, destination)
            return result
