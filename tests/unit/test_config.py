from pathlib import Path

import pytest
from pydantic import ValidationError

from circuit_verify.config import load_spec


def test_yaml_spec_validation(tmp_path):
    spec_path = tmp_path / "verify.yaml"
    spec_path.write_text("designs: [filter.cir]\ncutoff_hz: [100, 200]\n")
    assert load_spec(spec_path).cutoff_hz == (100, 200)
    spec_path.write_text("designs: []\ncutoff_hz: [200, 100]\n")
    with pytest.raises(ValidationError):
        load_spec(spec_path)
