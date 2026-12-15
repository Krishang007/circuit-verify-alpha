"""Pydantic-validated FastMCP diagnostics with a narrow capability surface."""

from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path
from typing import Annotated, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from circuit_verify import compat
from circuit_verify.agents.runner import SimulationRunner
from circuit_verify.analysis.spice import analyze_spice, parse_spice_components, spec_value_ranges
from circuit_verify.agents.schemas import (
    AnalogDiagnosticArgs,
    CompareRunsArgs,
    DigitalDiagnosticArgs,
    ProposedFixArgs,
    RunIdArgs,
    RunDetailsResult,
    DesignContentsResult,
    SimulationToolResult,
    WaveformAnalysisResult,
)


class DiagnosticTools:
    """Expose only run-scoped, validated reads and simulator experiments."""

    def __init__(self, runner: SimulationRunner):
        self.runner = runner
        self.server = FastMCP("circuit-verify-diagnostics")
        self._register()

    def _register(self) -> None:
        @self.server.tool()
        def get_run_details(run_id: Annotated[str, Field(pattern=r"^[a-f0-9]{12}$")]) -> RunDetailsResult:
            args = RunIdArgs(run_id=run_id)
            record, _ = compat.load(args.run_id)
            return RunDetailsResult(run_id=args.run_id, record=record)

        @self.server.tool()
        def read_design(run_id: Annotated[str, Field(pattern=r"^[a-f0-9]{12}$")]) -> DesignContentsResult:
            args = RunIdArgs(run_id=run_id)
            record, design = compat.load(args.run_id)
            content = design.read_text(encoding="utf-8", errors="replace")
            if len(content) > 64_000:
                raise ValueError("Design exceeds the 64 KiB diagnostic read limit")
            return DesignContentsResult(run_id=args.run_id, sha256=record["sha256"], design=content)

        @self.server.tool()
        def run_analog_diagnostic(
            run_id: Annotated[str, Field(pattern=r"^[a-f0-9]{12}$")],
            component: Annotated[str, Field(pattern=r"^[RC][A-Za-z0-9_]{0,15}$")],
            value: Annotated[float, Field(gt=0, le=1_000_000_000)],
            unit: Literal["F", "mF", "uF", "nF", "pF", "ohm", "kohm", "Mohm"],
        ) -> SimulationToolResult:
            record, source = self._failed_source(run_id, {".cir"})
            content = source.read_text(encoding="utf-8")
            parsed = analyze_spice(content, tuple(record["limits"]))
            component_ids = [part.reference for part in parsed.components]
            args = AnalogDiagnosticArgs.model_validate(
                {"run_id": run_id, "component": component, "value": value, "unit": unit},
                context={"components": component_ids,
                         "value_ranges": spec_value_ranges(parsed, tuple(record["limits"]))},
            )
            if (args.component.startswith("C") and args.unit not in {"F", "mF", "uF", "nF", "pF"}) or (
                args.component.startswith("R") and args.unit not in {"ohm", "kohm", "Mohm"}
            ):
                raise ValueError("Unit must match the selected capacitor or resistor")
            text = content
            pattern = re.compile(rf"(?im)^{re.escape(args.component)}\s+([^\r\n]+)$")
            replacement = f"{args.component} "
            suffix = {"F": "", "mF": "m", "uF": "u", "nF": "n", "pF": "p",
                      "ohm": "", "kohm": "k", "Mohm": "meg"}[args.unit]
            updated, count = pattern.subn(lambda match: f"{args.component} {match.group(1).rsplit(maxsplit=1)[0]} {args.value:.8g}{suffix}", text)
            if count != 1 or updated == text:
                raise ValueError("Selected component must appear exactly once as a circuit value")
            result = self._run_candidate(source, updated, record, None)
            return SimulationToolResult.model_validate(result)

        @self.server.tool()
        def run_digital_diagnostic(
            run_id: Annotated[str, Field(pattern=r"^[a-f0-9]{12}$")],
            vectors: list[dict],
        ) -> SimulationToolResult:
            args = DigitalDiagnosticArgs(run_id=run_id, vectors=vectors)
            record, source = self._failed_source(args.run_id, {".vhd", ".v", ".sv"})
            normalized = [[row.reset, row.sample] for row in args.vectors]
            result = self.runner.run(source, record["limits"], vectors=normalized, parent=args.run_id)
            return SimulationToolResult.model_validate(result)

        @self.server.tool()
        def compare_runs(
            baseline_run_id: Annotated[str, Field(pattern=r"^[a-f0-9]{12}$")],
            candidate_run_id: Annotated[str, Field(pattern=r"^[a-f0-9]{12}$")],
        ) -> dict:
            args = CompareRunsArgs(baseline_run_id=baseline_run_id, candidate_run_id=candidate_run_id)
            baseline, _ = compat.load(args.baseline_run_id)
            candidate, _ = compat.load(args.candidate_run_id)
            return {"baseline": baseline, "candidate": candidate,
                    "status_changed": baseline.get("status") != candidate.get("status"),
                    "cutoff_delta_hz": (candidate["cutoff_hz"] - baseline["cutoff_hz"]
                                         if "cutoff_hz" in baseline and "cutoff_hz" in candidate else None)}

        @self.server.tool()
        def analyze_waveform(run_id: Annotated[str, Field(pattern=r"^[a-f0-9]{12}$")]) -> WaveformAnalysisResult:
            args = RunIdArgs(run_id=run_id)
            record, design = compat.load(args.run_id)
            waveform = (compat.ROOT / args.run_id / "sweep.txt") if design.suffix == ".cir" else design
            if not waveform.is_file():
                raise ValueError("Run does not contain a saved analog waveform")
            measured = compat.cutoff(waveform)
            low, high = record["limits"]
            return WaveformAnalysisResult(run_id=args.run_id, measurement=measured, unit="Hz",
                                          expected_min=low, expected_max=high,
                                          within_limits=low <= measured <= high)

        @self.server.tool()
        def validate_proposed_fix(
            run_id: Annotated[str, Field(pattern=r"^[a-f0-9]{12}$")],
            old_text: Annotated[str, Field(min_length=1, max_length=160)],
            new_text: Annotated[str, Field(min_length=1, max_length=160)],
        ) -> SimulationToolResult:
            args = ProposedFixArgs(run_id=run_id, old_text=old_text, new_text=new_text)
            if args.old_text == args.new_text or any(c in args.old_text + args.new_text for c in "\r\n\0"):
                raise ValueError("A fix must replace one distinct single-line design fragment")
            record, source = self._failed_source(args.run_id, {".cir", ".vhd", ".v", ".sv"})
            original = source.read_text(encoding="utf-8")
            available_lines = [line for line in original.splitlines() if line.strip()]
            if args.old_text not in available_lines:
                examples = available_lines[:8]
                raise ValueError(
                    "old_text must exactly match one full non-empty design line; "
                    f"valid examples: {examples}"
                )
            updated, count = re.subn(re.escape(args.old_text), lambda _: args.new_text, original, count=2)
            if count != 1:
                raise ValueError("The old fragment must match exactly one place in the design")
            vectors = record.get("vectors")
            candidate = self._run_candidate(source, updated, record, vectors)
            candidate["validated_fix"] = {"old_text": args.old_text, "new_text": args.new_text}
            return SimulationToolResult.model_validate(candidate)

    async def call(self, name: str, arguments: dict) -> dict:
        """Invoke a registered MCP tool and normalize its content response."""
        response = await self.server.call_tool(name, arguments)
        payload = self.unwrap(response)
        if hasattr(payload, "model_dump"):
            return payload.model_dump(mode="json")
        return payload

    def run(self):
        """Serve this tool registry over MCP stdio for an approved client."""
        self.server.run()

    @staticmethod
    def _failed_source(run_id: str, suffixes: set[str]):
        record, source = compat.load(run_id)
        if record.get("status") != "FAIL":
            raise ValueError("Diagnostic experiments require a failed run")
        if source.suffix.lower() not in suffixes:
            raise ValueError("Tool does not support this design type")
        return record, source

    def _run_candidate(self, source: Path, content: str, record: dict,
                       vectors: list[list[int]] | None) -> dict:
        root = Path(compat.ROOT).resolve()
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="cv-candidate-", dir=root) as temp:
            candidate = Path(temp) / ("candidate" + source.suffix)
            candidate.write_text(content, encoding="utf-8")
            return self.runner.run(candidate, record["limits"], vectors=vectors,
                                   parent=record["id"])

    @staticmethod
    def unwrap(response):
        if isinstance(response, tuple):
            content = response[0]
            structured = response[1] if len(response) > 1 else None
            if isinstance(structured, dict):
                return structured
        else:
            content = getattr(response, "content", response)
        if isinstance(content, dict):
            return content
        if isinstance(content, list) and content:
            block = content[0]
            text = getattr(block, "text", None)
            if text:
                return json.loads(text)
        raise ValueError("MCP tool returned no structured result")
