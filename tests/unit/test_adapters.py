from pathlib import Path

import pytest

from circuit_verify.adapters.analog.ltspice import LTspiceWaveformAdapter
from circuit_verify.models import CircuitDesign, SimulationRequest


def test_waveform_adapter_validation_and_parse(tmp_path):
    trace = tmp_path / "trace.txt"
    trace.write_text("1 0\n10 -3\n")
    adapter = LTspiceWaveformAdapter()
    request = SimulationRequest(run_id="abc", design=CircuitDesign(path=trace), simulator="ltspice-import")
    values = adapter.parse_results(adapter.execute(adapter.prepare(request, tmp_path)))
    assert values.shape == (2, 2)
    bad = SimulationRequest(run_id="abc", design=CircuitDesign(path=Path("bad.cir")), simulator="ltspice-import")
    with pytest.raises(ValueError):
        adapter.validate_input(bad)
