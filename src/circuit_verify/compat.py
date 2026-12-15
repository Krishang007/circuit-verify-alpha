"""Legacy prototype orchestration retained during the phased refactor."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import uuid
from importlib.metadata import version
from pathlib import Path

import numpy as np
import yaml

from circuit_verify.models import VerificationSpec
from circuit_verify.reporting import write_run_report
from circuit_verify.utils import sha256

ROOT = Path("runs")
ENGINES = {".cir": "ngspice", ".vhd": "ghdl", ".sv": "verilator", ".v": "verilator", ".txt": "import"}
DEFAULT = [[1, 4095], [0, 0], [0, 1999], [0, 2000], [0, 2001], [1, 4095], [0, 4095], [0, 0]]


def config(path):
    spec = VerificationSpec.model_validate(yaml.safe_load(Path(path).read_text()))
    return spec


def digest(data):
    return sha256(data)


def cutoff(path):
    data = np.loadtxt(path)
    if data.ndim != 2 or data.shape[1] != 2 or not np.isfinite(data).all():
        raise ValueError("Expected two finite numeric columns")
    f, g = data.T
    if f[0] <= 0 or not np.all(np.diff(f) > 0):
        raise ValueError("Invalid sweep frequencies")
    crossings = np.flatnonzero(g <= g[0] - 3.01029995664)
    if not len(crossings):
        raise ValueError("No half-power crossing in sweep")
    i = crossings[0]
    ratio = (g[0] - 3.01029995664 - g[i - 1]) / (g[i] - g[i - 1])
    return round(float(f[i - 1] * (f[i] / f[i - 1]) ** ratio), 3)


def load(key):
    if not re.fullmatch("[a-f0-9]{12}", key):
        raise ValueError("Invalid run ID")
    folder = ROOT / key
    record = json.loads((folder / "result.json").read_text())
    source = folder / ("design" + record["suffix"])
    if digest(source.read_bytes()) != record["sha256"]:
        raise ValueError("Saved design changed")
    return record, source


def run(source, limits, vectors=None, parent=None):
    source = Path(source)
    key = uuid.uuid4().hex[:12]
    folder = ROOT / key
    ext = source.suffix
    engine = ENGINES.get(ext)
    r = dict(id=key, design=source.name, suffix=ext, engine=engine, parent=parent,
             limits=list(limits), status="ERROR", replay=f"circuit-verify replay {key}")

    def execute(args):
        with (folder / "log.txt").open("w") as log:
            subprocess.run(args, cwd=folder, stdout=log, stderr=subprocess.STDOUT, timeout=150, check=True)

    try:
        folder.mkdir(parents=True)
        if not engine:
            raise ValueError("Unsupported file extension")
        data = source.read_bytes()
        local = folder / ("design" + ext)
        local.write_bytes(data)
        r["sha256"] = digest(data)
        if engine != "import":
            info = subprocess.run([engine, "--version"], capture_output=True, text=True, timeout=5)
            r["version"] = (info.stdout + info.stderr).strip().splitlines()[:3]
        if ext in (".cir", ".txt"):
            if ext == ".cir":
                execute(["ngspice", "-b", local.name])
            hz = cutoff(local if ext == ".txt" else folder / "sweep.txt")
            r["cutoff_hz"] = hz
            ok = limits[0] <= hz <= limits[1]
        else:
            r.update(vectors=vectors or DEFAULT, seed=42, cocotb=version("cocotb"))
            (folder / "vectors.json").write_text(json.dumps(r["vectors"]))
            execute([sys.executable, "-m", "cv.sim", local.name])
            rows = json.loads((folder / "cycles.json").read_text())
            if len(rows) != len(r["vectors"]):
                raise ValueError("Incomplete test")
            r["mismatches"] = [x for x in rows if x["actual"] != x["expected"] or not x.get("held", True)]
            ok = not r["mismatches"]
        r["status"] = "PASS" if ok else "FAIL"
    except Exception as exc:
        r["error"] = str(exc)
    if folder.exists():
        write_run_report(folder, source.name, r)
    return r
