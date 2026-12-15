"""Pydantic contracts for the agent and its approved diagnostic tools."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, PositiveFloat, ValidationInfo, field_validator, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class RunIdArgs(StrictModel):
    run_id: str = Field(pattern=r"^[a-f0-9]{12}$")


class RunDetailsResult(StrictModel):
    run_id: str
    record: dict[str, Any]


class DesignContentsResult(StrictModel):
    run_id: str
    sha256: str
    design: str


class SimulationToolResult(BaseModel):
    model_config = ConfigDict(extra="allow", allow_inf_nan=False)
    id: str
    status: Literal["PASS", "FAIL", "ERROR"]


class WaveformAnalysisResult(StrictModel):
    run_id: str
    measurement: float
    unit: Literal["Hz"]
    expected_min: float
    expected_max: float
    within_limits: bool


class AnalogDiagnosticArgs(RunIdArgs):
    component: str = Field(pattern=r"^[RC][A-Za-z0-9_]{0,15}$")
    value: PositiveFloat = Field(le=1_000_000_000)
    unit: Literal["F", "mF", "uF", "nF", "pF", "ohm", "kohm", "Mohm"]

    @field_validator("component")
    @classmethod
    def component_exists(cls, value: str, info: ValidationInfo) -> str:
        available = (info.context or {}).get("components")
        if available is not None and value not in available:
            raise ValueError(f"Unknown component {value!r}; available components: {', '.join(available)}")
        return value

    @model_validator(mode="after")
    def value_within_engineering_range(self, info: ValidationInfo) -> "AnalogDiagnosticArgs":
        bounds = (info.context or {}).get("value_ranges", {}).get(self.component)
        if bounds:
            scale = {"F": 1.0, "mF": 1e-3, "uF": 1e-6, "nF": 1e-9,
                     "pF": 1e-12, "ohm": 1.0, "kohm": 1e3, "Mohm": 1e6}[self.unit]
            value_si = self.value * scale
            if not bounds["min_si"] <= value_si <= bounds["max_si"]:
                raise ValueError(
                    f"{self.component} value must be within the specification-derived range "
                    f"{bounds['min_si']:.8g} to {bounds['max_si']:.8g} {bounds['unit']}"
                )
        return self


class DigitalVector(StrictModel):
    reset: int = Field(ge=0, le=1)
    sample: int = Field(ge=0, le=4095)


class DigitalDiagnosticArgs(RunIdArgs):
    vectors: list[DigitalVector] = Field(min_length=1, max_length=64)


class ProposedFixArgs(StrictModel):
    run_id: str = Field(pattern=r"^[a-f0-9]{12}$")
    old_text: str = Field(min_length=1, max_length=160)
    new_text: str = Field(min_length=1, max_length=160)


class CompareRunsArgs(StrictModel):
    baseline_run_id: str = Field(pattern=r"^[a-f0-9]{12}$")
    candidate_run_id: str = Field(pattern=r"^[a-f0-9]{12}$")


class ExperimentPlan(StrictModel):
    hypothesis: str = Field(min_length=1, max_length=800)
    tool_name: Literal[
        "run_analog_diagnostic",
        "run_digital_diagnostic",
        "validate_proposed_fix",
        "analyze_waveform",
        "compare_runs",
    ]
    arguments: dict[str, Any]
    rationale: str = Field(min_length=1, max_length=1200)


class HypothesisAnalysis(StrictModel):
    hypothesis: str = Field(min_length=1, max_length=1200)
    evidence: list[str] = Field(min_length=1, max_length=8)
    uncertainty: str = Field(default="", max_length=800)


class HypothesisEvaluation(StrictModel):
    assessment: Literal["supported", "weakened", "inconclusive"]
    explanation: str = Field(min_length=1, max_length=1600)
    proposed_fix: str | None = Field(default=None, max_length=500)


class InvestigationReportModel(StrictModel):
    run_id: str
    model: str
    status: Literal["SUPPORTED", "INCONCLUSIVE", "UNAVAILABLE", "ERROR"]
    hypothesis: str | None = None
    diagnosis: str
    evidence: list[dict[str, Any]]
    simulation_calls: int = Field(ge=0, le=3)
    suggested_fix: str | None = None
    error: str | None = None
