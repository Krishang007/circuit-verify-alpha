"""Analog simulator adapters."""

import subprocess

from circuit_verify.adapters import SimulatorAdapter


class NgspiceAdapter(SimulatorAdapter):
    def validate_input(self, request):
        if request.design.path.suffix != ".cir":
            raise ValueError("ngspice expects a .cir netlist")

    def prepare(self, request, workspace):
        self.validate_input(request)
        target = workspace / request.design.path.name
        target.write_bytes(request.design.path.read_bytes())
        return (request, workspace, target)

    def execute(self, prepared):
        request, workspace, target = prepared
        with (workspace / "log.txt").open("w") as log:
            return subprocess.run(["ngspice", "-b", target.name], cwd=workspace,
                                  stdout=log, stderr=subprocess.STDOUT,
                                  timeout=request.timeout_seconds, check=True)

    def parse_results(self, execution):
        return execution
