"""Small deterministic SPICE parser and analytical RC network checks."""

from __future__ import annotations

import math
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, PositiveFloat


class SpiceComponent(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    reference: str
    kind: Literal["R", "C", "L"]
    nodes: tuple[str, str]
    raw_value: str
    value_si: PositiveFloat
    unit: Literal["ohm", "F", "H"]
    line_number: int


class CircuitAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    components: list[SpiceComponent]
    topology: Literal["rc_low_pass", "rc_high_pass", "unknown"] = "unknown"
    theoretical_cutoff_hz: PositiveFloat | None = None
    gain_at_cutoff: float | None = None
    passband_gain: float | None = None
    required_capacitance_f: tuple[PositiveFloat, PositiveFloat] | None = None
    calculated_measurements: dict[str, float | str] = {}


_VALUE = re.compile(r"^([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?)(meg|[tgkmunpf]?)(ohm|f|h)?$", re.IGNORECASE)
_MULTIPLIER = {"": 1.0, "t": 1e12, "g": 1e9, "meg": 1e6, "k": 1e3,
               "m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12, "f": 1e-15}


def _parse_value(raw: str, kind: str) -> tuple[float, str]:
    match = _VALUE.fullmatch(raw.strip())
    if not match:
        raise ValueError(f"Unsupported SPICE numeric value {raw!r}")
    number, multiplier, unit_suffix = match.groups()
    value = float(number) * _MULTIPLIER[multiplier.lower()]
    unit = {"R": "ohm", "C": "F", "L": "H"}[kind]
    if unit_suffix and unit_suffix.lower() != {"R": "ohm", "C": "f", "L": "h"}[kind]:
        raise ValueError(f"Value {raw!r} has a unit suffix inconsistent with {kind}")
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"SPICE value must be finite and positive: {raw!r}")
    return value, unit


def parse_spice_components(text: str) -> list[SpiceComponent]:
    """Parse R/C/L device identifiers, terminal nodes, and SI values."""
    components: list[SpiceComponent] = []
    for line_number, original in enumerate(text.splitlines(), start=1):
        line = original.strip()
        # SPICE treats the first physical line as the netlist title, even if it
        # begins with the same letter as a device reference.
        if line_number == 1:
            continue
        if not line or line.startswith(("*", ";", ".")):
            continue
        tokens = line.split()
        reference = tokens[0]
        kind = reference[0].upper()
        if kind not in {"R", "C", "L"}:
            continue
        if len(tokens) < 4:
            raise ValueError(f"Malformed {kind} component on line {line_number}")
        value_si, unit = _parse_value(tokens[3], kind)
        components.append(SpiceComponent(
            reference=reference, kind=kind, nodes=(tokens[1], tokens[2]),
            raw_value=tokens[3], value_si=value_si, unit=unit, line_number=line_number,
        ))
    return components


def analyze_spice(text: str, limits_hz: tuple[float, float] | list[float] | None = None) -> CircuitAnalysis:
    """Compute the supported single-pole RC cutoff and spec-compatible C range."""
    components = parse_spice_components(text)
    resistors = [part for part in components if part.kind == "R"]
    capacitors = [part for part in components if part.kind == "C"]
    result = CircuitAnalysis(components=components)
    ground = {"0", "gnd", "ground"}
    for resistor in resistors:
        for capacitor in capacitors:
            r_nodes = {node.lower() for node in resistor.nodes}
            c_nodes = {node.lower() for node in capacitor.nodes}
            common = r_nodes & c_nodes
            if len(common) != 1:
                continue
            shared = next(iter(common))
            r_other = next(node.lower() for node in r_nodes if node != shared)
            c_other = next(node.lower() for node in c_nodes if node != shared)
            resistance = resistor.value_si
            capacitance = capacitor.value_si
            if c_other in ground and r_other not in ground:
                topology = "rc_low_pass"
                passband_gain = 1.0
            elif r_other in ground and c_other not in ground:
                topology = "rc_high_pass"
                passband_gain = 1.0
            else:
                continue
            cutoff_hz = 1.0 / (2.0 * math.pi * resistance * capacitance)
            gain_at_cutoff = 1.0 / math.sqrt(2.0)
            values: dict[str, float | str] = {
                "resistance_ohm": resistance,
                "capacitance_f": capacitance,
                "theoretical_cutoff_hz": cutoff_hz,
                "gain_at_cutoff_linear": gain_at_cutoff,
                "gain_at_cutoff_db": 20.0 * math.log10(gain_at_cutoff),
                "passband_gain_linear": passband_gain,
                "output_node": shared,
            }
            required_c = None
            if limits_hz:
                low, high = limits_hz
                if 0 < low < high:
                    c_at_high = 1.0 / (2.0 * math.pi * resistance * high)
                    c_at_low = 1.0 / (2.0 * math.pi * resistance * low)
                    required_c = (min(c_at_high, c_at_low), max(c_at_high, c_at_low))
                    values["required_capacitance_min_f"] = required_c[0]
                    values["required_capacitance_max_f"] = required_c[1]
            result = CircuitAnalysis(
                components=components, topology=topology,
                theoretical_cutoff_hz=cutoff_hz, gain_at_cutoff=gain_at_cutoff,
                passband_gain=passband_gain, required_capacitance_f=required_c,
                calculated_measurements=values,
            )
            return result
    return result


def spec_value_ranges(analysis: CircuitAnalysis, limits_hz: tuple[float, float] | list[float]) -> dict[str, dict[str, float | str]]:
    """Return component SI ranges that satisfy a supported single-pole RC cutoff spec."""
    if analysis.topology not in {"rc_low_pass", "rc_high_pass"} or not analysis.calculated_measurements:
        return {}
    low, high = limits_hz
    if not (0 < low < high):
        return {}
    measurements = analysis.calculated_measurements
    resistance = float(measurements["resistance_ohm"])
    capacitance = float(measurements["capacitance_f"])
    resistor = next(part for part in analysis.components if part.kind == "R")
    capacitor = next(part for part in analysis.components if part.kind == "C")
    ranges: dict[str, dict[str, float | str]] = {
        capacitor.reference: {
            "min_si": 1.0 / (2.0 * math.pi * resistance * high),
            "max_si": 1.0 / (2.0 * math.pi * resistance * low),
            "unit": "F",
        },
        resistor.reference: {
            "min_si": 1.0 / (2.0 * math.pi * capacitance * high),
            "max_si": 1.0 / (2.0 * math.pi * capacitance * low),
            "unit": "ohm",
        },
    }
    return ranges
