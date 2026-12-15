import asyncio
from pathlib import Path

import pytest
from typer.testing import CliRunner

from cv import core
from cv.agent import Choice, investigate
from cv.cli import app

EX = Path(__file__).resolve().parents[1] / "examples"


@pytest.fixture(autouse=True)
def isolate(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "ROOT", tmp_path)


@pytest.mark.parametrize(
    "filename,action,expected",
    [
        ("broken.cir", "nominal_c1", "restored cutoff"),
        ("broken.vhd", "boundary", "Equality alone"),
    ],
)
def test_fault(filename, action, expected):
    original = core.run(EX / filename, [1500, 1700])
    assert original["status"] == "FAIL", original

    class Script:
        async def ainvoke(self, prompt):
            return Choice(action=action)

    report = asyncio.run(investigate(original["id"], "scripted", Script()))
    assert expected in report["finding"]
    assert core.load(original["id"])[0] == original
    result = CliRunner().invoke(app, ["replay", original["id"]])
    assert result.exit_code == 1, result.output
    if action == "boundary":
        assert '"cycle": 4' in result.output
    else:
        assert "159.155" in result.output


def test_bad_sweep(tmp_path):
    p = tmp_path / "trace.txt"
    p.write_text("1 0\n10 0\n")
    assert core.run(p, [1, 5])["status"] == "ERROR"


def test_missing_design_is_recorded_as_error(tmp_path):
    r = core.run(tmp_path / "missing.cir", [1500, 1700])
    assert r["status"] == "ERROR"
    assert "missing.cir" in r["error"]
    assert (core.ROOT / r["id"] / "result.json").exists()


def test_trace_and_integrity(tmp_path):
    p = tmp_path / "trace.txt"
    p.write_text("1 0\n100 -3.0103\n1000 -20")
    r = core.run(p, [99, 101])
    assert r["status"] == "PASS"
    core.load(r["id"])[1].write_text("oops")
    with pytest.raises(ValueError):
        core.load(r["id"])


def test_suite():
    for name in ["filter.cir", "detector.vhd", "detector.v", "detector.sv"]:
        r = core.run(EX / name, [1500, 1700])
        assert r["status"] == "PASS", r
