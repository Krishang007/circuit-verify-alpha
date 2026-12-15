import asyncio
from pathlib import Path

from circuit_verify import compat
from circuit_verify.agents.runner import NativeSimulationRunner
from circuit_verify.agents.schemas import ExperimentPlan, HypothesisAnalysis, HypothesisEvaluation
from circuit_verify.agents.workflow import _FinalDiagnosis, investigate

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
    def __init__(self, plan_factory, assessment="supported"):
        self.plan_factory = plan_factory
        self.assessment = assessment
        self.plan_calls = 0

    def with_structured_output(self, schema):
        parent = self

        class Chain:
            async def ainvoke(self, prompt):
                if schema is HypothesisAnalysis:
                    return HypothesisAnalysis(hypothesis="A circuit parameter changes the measured response.",
                                              evidence=["The measured cutoff is outside the configured interval."])
                if schema is ExperimentPlan:
                    plan = parent.plan_factory(parent.plan_calls)
                    parent.plan_calls += 1
                    return plan
                if schema is HypothesisEvaluation:
                    return HypothesisEvaluation(assessment=parent.assessment,
                                                explanation="The experiment produced the expected measured outcome.")
                if schema is _FinalDiagnosis:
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
    assert compat.load(original["id"])[0] == original
    assert len(runner.calls) == 1


def test_graph_enforces_three_simulation_budget(tmp_path, monkeypatch):
    monkeypatch.setattr(compat, "ROOT", tmp_path / "runs")
    original = compat.run(EXAMPLES / "faulty" / "broken.cir", [1500, 1700])
    runner = MockRunner(status="FAIL")

    def next_plan(index):
        return ExperimentPlan(
            hypothesis="The measured cutoff depends on capacitance.",
            tool_name="run_analog_diagnostic",
            arguments={"run_id": original["id"], "component": "C1",
                       "value": [80, 60, 40][index], "unit": "nF"},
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
