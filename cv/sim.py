"""Isolated child process for one HDL build and test."""

import sys
from pathlib import Path

from cocotb_tools.runner import get_runner

if __name__ == "__main__":
    source = Path(sys.argv[1]).resolve()
    sys.path.insert(0, str(Path(__file__).parent.resolve()))
    import os

    os.environ.pop("PYTEST_CURRENT_TEST", None)
    # Verilator calls a Python helper while compiling. Keep it on the same
    # interpreter as cocotb instead of inheriting a mixed-version shell path.
    os.environ.pop("PYTHONPATH", None)
    os.environ["PATH"] = str(Path(sys.executable).parent) + os.pathsep + os.environ.get("PATH", "")
    runner = get_runner("ghdl" if source.suffix == ".vhd" else "verilator")
    runner.build(sources=[source], hdl_toplevel="detector", build_dir=".")
    runner.test(hdl_toplevel="detector", test_module="bench", build_dir=".", seed=42)
