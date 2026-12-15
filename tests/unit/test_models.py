from datetime import timezone

import pytest
from pydantic import ValidationError

from circuit_verify.models import Measurement, VerificationSpec, Verdict


def test_spec_validates_increasing_cutoff():
    assert VerificationSpec(designs=["filter.cir"], cutoff_hz=(10, 20)).cutoff_hz == (10, 20)
    with pytest.raises(ValidationError):
        VerificationSpec(designs=["filter.cir"], cutoff_hz=(20, 10))


def test_measurement_has_timezone_timestamp_and_unit():
    measurement = Measurement(name="cutoff", value=159.155, unit="Hz")
    assert measurement.timestamp.tzinfo == timezone.utc
    assert measurement.unit == "Hz"
    assert Verdict.PASS.value == "PASS"
