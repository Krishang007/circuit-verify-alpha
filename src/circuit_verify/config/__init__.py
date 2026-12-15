"""Configuration loading and validation."""

import yaml

from circuit_verify.models import VerificationSpec


def load_spec(path):
    """Load a strict verification specification from YAML."""
    with path.open(encoding="utf-8") as stream:
        data = yaml.safe_load(stream)
    return VerificationSpec.model_validate(data)
