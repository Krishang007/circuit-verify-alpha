"""Container entry point for one agent-requested simulation."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from circuit_verify import compat


def main(manifest_path: str) -> None:
    request = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    compat.ROOT = Path(request["run_root"])
    result = compat.run(
        Path(request["design"]),
        request["limits"],
        vectors=request["vectors"],
        parent=request["parent"],
    )
    Path(request["output"]).write_text(json.dumps(result, indent=2), encoding="utf-8")
    if result["status"] == "ERROR":
        raise SystemExit(2)


if __name__ == "__main__":
    main(sys.argv[1])
