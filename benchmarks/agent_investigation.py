"""Run a measured deterministic-vs-agent diagnostic benchmark.

Live agent results are generated only when --model is supplied and Ollama is
serving that installed model. This script does not embed benchmark outcomes.
"""

from __future__ import annotations

import argparse
import json
import tempfile
import time
from pathlib import Path

from circuit_verify import compat
from circuit_verify.agents import investigate

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "examples" / "faulty" / "broken.cir"
LIMITS = (1500.0, 1700.0)


def deterministic_diagnostic(original: dict) -> dict:
    """Evaluate a small, declared capacitor sweep without using an AI model."""
    started = time.perf_counter()
    trials = []
    source_text = DESIGN.read_text(encoding="utf-8")
    for nf in (10.0, 30.0, 100.0):
        candidate_text = source_text.replace("C1 out 0 100n", f"C1 out 0 {nf:g}n", 1)
        with tempfile.TemporaryDirectory(prefix="cv-bench-") as tmp:
            candidate = Path(tmp) / "candidate.cir"
            candidate.write_text(candidate_text, encoding="utf-8")
            result = compat.run(candidate, LIMITS, parent=original["id"])
        trials.append({"candidate_nf": nf, "result": result})
        if result["status"] == "PASS":
            break
    elapsed = time.perf_counter() - started
    return {"method": "deterministic", "simulation_calls": len(trials), "latency_seconds": elapsed,
            "correct_localization": any(row["result"].get("status") == "PASS" for row in trials),
            "unsupported_diagnosis": False,
            "repair_validation_success": any(row["result"]["status"] == "PASS" for row in trials),
            "reproducible_trials": trials}


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", help="Run the live Ollama agent with this installed local model")
    parser.add_argument("--output", type=Path, default=ROOT / "benchmarks" / "latest-results.json")
    args = parser.parse_args()

    first = compat.run(DESIGN, LIMITS)
    repeat = compat.run(DESIGN, LIMITS)
    reproducible = first.get("status") == repeat.get("status") and first.get("cutoff_hz") == repeat.get("cutoff_hz")
    baseline = deterministic_diagnostic(first)
    baseline["reproducible_original_run"] = reproducible
    results = {"fixture": DESIGN.name, "limits_hz": LIMITS,
               "deterministic_verification": {"status": first["status"], "cutoff_hz": first.get("cutoff_hz"),
                                               "repeat_cutoff_hz": repeat.get("cutoff_hz"),
                                               "reproducible": reproducible},
               "deterministic_diagnostics": baseline}
    if args.model:
        started = time.perf_counter()
        agent = await investigate(first["id"], args.model)
        results["agentic_investigation"] = {
            "model": args.model,
            "simulation_calls": agent.get("simulation_calls", 0),
            "total_simulation_calls_including_baseline": 1 + agent.get("simulation_calls", 0),
            "latency_seconds": time.perf_counter() - started,
            "status": agent.get("status"),
            "correct_localization": bool(agent.get("suggested_fix") and "C1" in agent["suggested_fix"]),
            "unsupported_diagnosis": agent.get("status") == "SUPPORTED" and not agent.get("suggested_fix"),
            "repair_validation_success": agent.get("status") == "SUPPORTED" and bool(agent.get("suggested_fix")),
            "report": agent,
        }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
