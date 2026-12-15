import asyncio
import json
from pathlib import Path

import pytest

from circuit_verify import compat
from circuit_verify.agents.runner import NativeSimulationRunner
from circuit_verify.agents.schemas import AnalogDiagnosticArgs, ExperimentPlan, HypothesisAnalysis, HypothesisEvaluation
from circuit_verify.agents.workflow import _FinalDiagnosis, _analog_range_examples, investigate
from circuit_verify.analysis.spice import analyze_spice
from pydantic import ValidationError

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


class MockRunner:
    def __init__(self, status="PASS"):
        self.status = status
        self.calls = []

    def run(self, source, limits, vectors=None, parent=None):
        self.calls.append({"source": str(source), "limits": limits, "vectors": vectors, "parent": parent})
        return {"id": f"a{len(self.calls):011d}", "status": self.status,
                "cutoff_hz": 1591.488 if self.status == "FAIL" else 1591.488}


class MockModel:
    def __init__(self, plan_factory, assessment="supported", hypothesis=None, hypothesis_evidence=None):
        self.plan_factory = plan_factory
        self.assessment = assessment
        self.hypothesis = hypothesis or "A circuit parameter changes the measured response."
        self.hypothesis_evidence = hypothesis_evidence or ["The measured cutoff is outside the configured interval."]
        self.plan_calls = 0
        self.final_calls = 0

    def with_structured_output(self, schema):
        parent = self

        class Chain:
            async def ainvoke(self, prompt):
                if schema is HypothesisAnalysis:
                    return HypothesisAnalysis(hypothesis=parent.hypothesis,
                                              evidence=parent.hypothesis_evidence)
                if schema is ExperimentPlan:
                    plan = parent.plan_factory(parent.plan_calls)
                    parent.plan_calls += 1
                    return plan
                if schema is HypothesisEvaluation:
                    return HypothesisEvaluation(assessment=parent.assessment,
                                                explanation="The experiment produced the expected measured outcome.")
                if schema is _FinalDiagnosis:
                    parent.final_calls += 1
                    payload = json.loads(prompt.split("\n", 1)[1])
                    assert isinstance(payload.get("evaluation"), dict)
                    assert payload["evaluation"]["assessment"] in {"supported", "weakened", "inconclusive"}
                    return _FinalDiagnosis(diagnosis="The measured evidence supports the tested candidate.")
                raise AssertionError(f"Unexpected structured schema: {schema}")

        return Chain()


def test_graph_records_supported_candidate_and_original_is_unchanged(tmp_path, monkeypatch):
    monkeypatch.setattr(compat, "ROOT", tmp_path / "runs")
    original = compat.run(EXAMPLES / "faulty" / "broken.cir", [1500, 1700])
    assert original["status"] == "FAIL"
    runner = MockRunner()
    model = MockModel(lambda _: ExperimentPlan(
        hypothesis="Changing the capacitor value should move the cutoff into range.",
        tool_name="run_analog_diagnostic",
        arguments={"run_id": original["id"], "component": "C1", "value": 10, "unit": "nF"},
        rationale="This is a bounded single-component diagnostic.",
    ))

    result = asyncio.run(investigate(original["id"], "mock:unit", runner=runner, model=model))

    assert result["status"] == "SUPPORTED", result
    assert result["simulation_calls"] == 1
    assert "Human review" in result["suggested_fix"]
    assert "1591.488 Hz" in result["diagnosis"]
    assert "aligns with" not in result["diagnosis"]
    assert "model_rationale_unverified" in result["evidence"][0]
    assert compat.load(original["id"])[0] == original
    assert len(runner.calls) == 1
    assert model.final_calls == 1


def test_graph_enforces_three_simulation_budget(tmp_path, monkeypatch):
    monkeypatch.setattr(compat, "ROOT", tmp_path / "runs")
    original = compat.run(EXAMPLES / "faulty" / "broken.cir", [1500, 1700])
    runner = MockRunner(status="FAIL")

    def next_plan(index):
        return ExperimentPlan(
            hypothesis="The measured cutoff depends on capacitance.",
            tool_name="run_analog_diagnostic",
            arguments={"run_id": original["id"], "component": "C1",
                       "value": [10.5, 10.0, 9.5][index], "unit": "nF"},
            rationale="Test a distinct bounded value.",
        )

    result = asyncio.run(investigate(
        original["id"], "mock:unit", runner=runner,
        model=MockModel(next_plan, assessment="inconclusive"),
    ))

    assert result["status"] == "INCONCLUSIVE", result
    assert result["simulation_calls"] == 3
    assert len(runner.calls) == 3
    assert result["suggested_fix"] is None


def test_native_runner_is_explicitly_injectable():
    assert callable(NativeSimulationRunner().run)


def test_netlist_analysis_calculates_rc_values_and_spec_range():
    text = (EXAMPLES / "faulty" / "broken.cir").read_text()
    result = analyze_spice(text, (1500, 1700))
    assert result.topology == "rc_low_pass"
    assert result.theoretical_cutoff_hz == pytest.approx(159.154943, rel=1e-6)
    assert result.gain_at_cutoff == pytest.approx(2**-0.5)
    assert result.required_capacitance_f == pytest.approx((9.362e-9, 1.061e-8), rel=1e-3)


def test_pydantic_rejects_unknown_component_missing_unit_and_invalid_value():
    valid_ids = ["R1", "C1"]
    base = {"run_id": "0123456789ab", "component": "C1", "value": 10, "unit": "nF"}
    with pytest.raises(ValidationError, match="available components"):
        AnalogDiagnosticArgs.model_validate({**base, "component": "C2"}, context={"components": valid_ids})
    with pytest.raises(ValidationError, match="unit"):
        AnalogDiagnosticArgs.model_validate({k: v for k, v in base.items() if k != "unit"}, context={"components": valid_ids})
    with pytest.raises(ValidationError, match="greater than 0"):
        AnalogDiagnosticArgs.model_validate({**base, "value": 0}, context={"components": valid_ids})


def test_analog_tool_arguments_must_fit_deterministic_spec_range():
    parsed = analyze_spice((EXAMPLES / "faulty" / "broken.cir").read_text(), (1500, 1700))
    from circuit_verify.analysis.spice import spec_value_ranges

    ranges = spec_value_ranges(parsed, (1500, 1700))
    context = {"components": [part.reference for part in parsed.components], "value_ranges": ranges}
    valid = {"run_id": "0123456789ab", "component": "C1", "value": 10, "unit": "nF"}
    assert AnalogDiagnosticArgs.model_validate(valid, context=context).value == 10
    with pytest.raises(ValidationError, match="specification-derived range"):
        AnalogDiagnosticArgs.model_validate({**valid, "value": 100}, context=context)
    examples = _analog_range_examples(parsed.model_dump(mode="json"), (1500, 1700))
    assert examples["C1"]["unit"] == "nF"
    assert examples["C1"]["valid_value_min"] == pytest.approx(9.362, rel=1e-3)


def test_malformed_tool_arguments_recover_with_bounded_retry(tmp_path, monkeypatch):
    monkeypatch.setattr(compat, "ROOT", tmp_path / "runs")
    original = compat.run(EXAMPLES / "faulty" / "broken.cir", [1500, 1700])
    runner = MockRunner()

    def plans(index):
        if index == 0:
            return ExperimentPlan(
                hypothesis="The capacitor may be outside the range required by the cutoff spec.",
                tool_name="run_analog_diagnostic",
                arguments={"component": "R/C reference", "value": 10},
                rationale="Initial malformed proposal used to exercise validation feedback.",
            )
        return ExperimentPlan(
            hypothesis="Test the parsed capacitor with a bounded alternate value.",
            tool_name="run_analog_diagnostic",
            arguments={"component": "C1", "value": 10, "unit": "nF"},
            rationale="Corrected after Pydantic feedback.",
        )

    model = MockModel(plans)
    report = asyncio.run(investigate(original["id"], "mock:recovery", runner=runner, model=model))
    assert report["status"] == "SUPPORTED"
    assert report["validation_retries"] == 1
    assert report["simulation_calls"] == 1
    assert model.plan_calls == 2
    assert len(runner.calls) == 1


def test_fix_line_validation_retry_does_not_consume_simulation_budget(tmp_path, monkeypatch):
    monkeypatch.setattr(compat, "ROOT", tmp_path / "runs")
    original = compat.run(EXAMPLES / "faulty" / "broken.cir", [1500, 1700])
    runner = MockRunner()

    def plans(index):
        if index == 0:
            return ExperimentPlan(
                hypothesis="The capacitor line should be changed to meet the cutoff requirement.",
                tool_name="validate_proposed_fix",
                arguments={"old_text": "one exact single-line design fragment", "new_text": "C1 out 0 10n"},
                rationale="Test whether a specification compatible capacitance corrects the response.",
            )
        return ExperimentPlan(
            hypothesis="A capacitor value inside the deterministic range should meet the specification.",
            tool_name="run_analog_diagnostic",
            arguments={"component": "C1", "value": 10, "unit": "nF"},
            rationale="Run the parsed capacitor at a spec-compatible value.",
        )

    model = MockModel(plans)
    report = asyncio.run(investigate(original["id"], "mock:fix-feedback", runner=runner, model=model))
    assert report["validation_retries"] == 1
    assert report["simulation_calls"] == 1
    assert model.plan_calls == 2
    assert len(runner.calls) == 1


def test_retry_budget_exhaustion_uses_no_simulator_calls(tmp_path, monkeypatch):
    monkeypatch.setattr(compat, "ROOT", tmp_path / "runs")
    original = compat.run(EXAMPLES / "faulty" / "broken.cir", [1500, 1700])
    runner = MockRunner()
    model = MockModel(lambda _: ExperimentPlan(
        hypothesis="Possible circuit parameter mismatch.",
        tool_name="run_analog_diagnostic",
        arguments={"component": "R/C reference", "value": 10},
        rationale="Malformed response for retry exhaustion test.",
    ))
    report = asyncio.run(investigate(original["id"], "mock:exhaustion", runner=runner, model=model))
    assert report["status"] == "INCONCLUSIVE"
    assert report["simulation_calls"] == 0
    assert report["validation_retries"] == 2
    assert report["model_calls"] == 5
    assert not runner.calls
    assert len(report["rejected_arguments"]) == 3


def test_ungrounded_model_calculation_is_excluded(tmp_path, monkeypatch):
    monkeypatch.setattr(compat, "ROOT", tmp_path / "runs")
    original = compat.run(EXAMPLES / "faulty" / "broken.cir", [1500, 1700])
    runner = MockRunner()
    model = MockModel(
        lambda _: ExperimentPlan(
            hypothesis="A valid analog experiment is still needed.", tool_name="analyze_waveform",
            arguments={}, rationale="Read measured waveform before another experiment.",
        ),
        hypothesis="The theoretical cutoff is 15915 Hz, based on calculation.",
        hypothesis_evidence=["The measured cutoff is 159.155 Hz."],
    )
    report = asyncio.run(investigate(original["id"], "mock:numbers", runner=runner, model=model))
    assert report["engineering_analysis"]["theoretical_cutoff_hz"] == pytest.approx(159.154943, rel=1e-6)
    assert "15915" not in report["hypothesis"]
    assert report["analysis_warning"]
