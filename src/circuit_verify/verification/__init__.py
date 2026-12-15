"""Deterministic engineering checks; no AI participates in verdicts."""

from math import isfinite

from circuit_verify.models import VerificationResult, Verdict


def check_limits(run_id, name, measured, minimum, maximum, unit):
    if measured is None or not isfinite(measured):
        return VerificationResult(run_id=run_id, status=Verdict.ERROR, error=f"Missing or invalid measurement: {name}")
    passed = minimum <= measured <= maximum
    return VerificationResult(run_id=run_id, status=Verdict.PASS if passed else Verdict.FAIL,
                              expected=f"{minimum}..{maximum}", measured=measured, unit=unit)


def check_tolerance(run_id, expected, measured, *, absolute=0.0, relative=0.0, unit=None):
    if measured is None or expected is None or not isfinite(measured) or not isfinite(expected):
        return VerificationResult(run_id=run_id, status=Verdict.ERROR, expected=expected,
                                  measured=measured, unit=unit, error="Missing or invalid measurement")
    passed = abs(measured - expected) <= max(absolute, relative * abs(expected))
    return VerificationResult(run_id=run_id, status=Verdict.PASS if passed else Verdict.FAIL,
                              expected=expected, measured=measured, unit=unit)


def check_digital(run_id, expected, measured):
    if expected is None or measured is None:
        return VerificationResult(run_id=run_id, status=Verdict.ERROR, expected=expected,
                                  measured=measured, error="Missing digital output")
    return VerificationResult(run_id=run_id, status=Verdict.PASS if expected == measured else Verdict.FAIL,
                              expected=expected, measured=measured)
