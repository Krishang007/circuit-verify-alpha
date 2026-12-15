"""Compatibility exports; implementation lives in circuit_verify.compat."""

from circuit_verify.compat import *  # noqa: F403
from circuit_verify import compat as _compat

# Preserve monkeypatching of ROOT in legacy tests and scripts.
ROOT = _compat.ROOT


def run(*args, **kwargs):
    _compat.ROOT = ROOT
    return _compat.run(*args, **kwargs)


def load(*args, **kwargs):
    _compat.ROOT = ROOT
    return _compat.load(*args, **kwargs)
