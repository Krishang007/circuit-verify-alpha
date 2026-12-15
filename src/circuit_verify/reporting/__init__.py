"""Stable JSON and Markdown report writers."""

import json
from pathlib import Path


def write_run_report(folder: Path, design_name: str, record: dict) -> None:
    (folder / "result.json").write_text(json.dumps(record, indent=2))
    (folder / "report.md").write_text(
        f"# {design_name} • {record['status']}\n\n```json\n"
        f"{json.dumps(record, indent=2)}\n```\n"
    )
