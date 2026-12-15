"""Adapter for saved LTspice two-column text waveform exports."""

import numpy as np

from circuit_verify.adapters import SimulatorAdapter


class LTspiceWaveformAdapter(SimulatorAdapter):
    def validate_input(self, request):
        if request.design.path.suffix.lower() != ".txt":
            raise ValueError("LTspice import expects a .txt waveform")

    def prepare(self, request, workspace):
        self.validate_input(request)
        return request.design.path

    def execute(self, prepared):
        return prepared

    def parse_results(self, execution):
        data = np.loadtxt(execution)
        if data.ndim != 2 or data.shape[1] != 2 or not np.isfinite(data).all():
            raise ValueError("Expected two finite numeric columns")
        if data[0, 0] <= 0 or not np.all(np.diff(data[:, 0]) > 0):
            raise ValueError("Invalid sweep frequencies")
        return data
