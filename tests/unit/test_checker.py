from circuit_verify.models import Verdict
from circuit_verify.verification import check_digital, check_limits, check_tolerance


def test_limits_pass_fail_and_missing_error():
    assert check_limits("r", "freq", 5, 1, 10, "Hz").status == Verdict.PASS
    assert check_limits("r", "freq", 11, 1, 10, "Hz").status == Verdict.FAIL
    assert check_limits("r", "freq", None, 1, 10, "Hz").status == Verdict.ERROR


def test_tolerances_and_expected_outputs():
    assert check_tolerance("r", 10, 10.5, absolute=0.5).status == Verdict.PASS
    assert check_tolerance("r", 10, 12, relative=0.1).status == Verdict.FAIL
    assert check_digital("r", 1, 1).status == Verdict.PASS
    assert check_digital("r", 1, 0).status == Verdict.FAIL
