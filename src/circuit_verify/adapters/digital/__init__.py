"""Digital HDL simulator adapters."""

import subprocess
import sys

from circuit_verify.adapters import SimulatorAdapter


class HDLAdapter(SimulatorAdapter):
    simulator = ""

    def validate_input(self, request):
        if request.design.path.suffix not in self.extensions:
            raise ValueError(f"{self.simulator} does not support this HDL extension")

    def prepare(self, request, workspace):
        self.validate_input(request)
        local = workspace / ("design" + request.design.path.suffix)
        local.write_bytes(request.design.path.read_bytes())
        (workspace / "vectors.json").write_text(__import__("json").dumps(request.vectors or []))
        return request, workspace, local

    def execute(self, prepared):
        request, workspace, local = prepared
        with (workspace / "log.txt").open("w") as log:
            subprocess.run([sys.executable, "-m", "cv.sim", local.name], cwd=workspace,
                           stdout=log, stderr=subprocess.STDOUT,
                           timeout=request.timeout_seconds, check=True)
        return prepared

    def parse_results(self, execution):
        import json
        _, workspace, _ = execution
        return json.loads((workspace / "cycles.json").read_text())


class GHDLAdapter(HDLAdapter):
    simulator = "ghdl"
    extensions = (".vhd", ".vhdl")


class VerilatorAdapter(HDLAdapter):
    simulator = "verilator"
    extensions = (".v", ".sv")
