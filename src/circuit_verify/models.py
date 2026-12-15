"""Validated domain models shared by adapters, verification, and reporting."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, PositiveFloat, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Verdict(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    ERROR = "ERROR"


class CircuitDesign(StrictModel):
    path: Path
    language: str | None = None
    sha256: str | None = None


class VerificationSpec(StrictModel):
    designs: list[str] = Field(min_length=1)
    cutoff_hz: tuple[PositiveFloat, PositiveFloat]

    @model_validator(mode="after")
    def increasing_limits(self) -> "VerificationSpec":
        if self.cutoff_hz[0] >= self.cutoff_hz[1]:
            raise ValueError("cutoff_hz lower bound must be below upper bound")
        return self


class SimulationRequest(StrictModel):
    run_id: str
    design: CircuitDesign
    simulator: str
    timeout_seconds: PositiveFloat = 150
    vectors: list[list[int]] | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Measurement(StrictModel):
    name: str
    value: float
    unit: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class SimulationResult(StrictModel):
    run_id: str
    status: Verdict
    design_hash: str | None = None
    simulator: str
    simulator_version: str | None = None
    measurements: list[Measurement] = Field(default_factory=list)
    data: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    completed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class VerificationResult(StrictModel):
    run_id: str
    status: Verdict
    expected: float | int | str | None = None
    measured: float | int | str | None = None
    unit: str | None = None
    error: str | None = None
    checked_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class DiagnosticExperiment(StrictModel):
    name: str
    action: str
    description: str
    simulation_budget: int = Field(default=3, ge=1, le=3)


class InvestigationReport(StrictModel):
    run_id: str
    model: str
    finding: str
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
