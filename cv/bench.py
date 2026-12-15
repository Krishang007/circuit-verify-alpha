import json
from pathlib import Path

import cocotb
from cocotb.triggers import Timer


@cocotb.test()
async def detector(dut):
    rows = []
    for i, (reset, value) in enumerate(json.loads(Path("vectors.json").read_text()), 1):
        dut.clk.value = 0
        dut.rst.value = reset
        dut.sample.value = value
        await Timer(5, unit="ns")
        if rows:
            rows[-1]["held"] = int(dut.detected.value) == rows[-1]["actual"]
        dut.clk.value = 1
        await Timer(5, unit="ns")
        rows.append(
            dict(
                cycle=i,
                reset=reset,
                sample=value,
                expected=int(not reset and value >= 2000),
                actual=int(dut.detected.value),
            )
        )
    Path("cycles.json").write_text(json.dumps(rows))
    assert all(x["actual"] == x["expected"] and x.get("held", True) for x in rows)
