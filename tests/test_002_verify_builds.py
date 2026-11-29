"""Experiment 002's independent check of the solver's builds (`verify_builds.py`).

It must pass a sound build and fail one that leaves a region uncovered, the signature of the
defect found in `p_lat` at the square cone `D = 3` (2026-11-29). Seconds.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

PATH = Path(__file__).resolve().parents[1] / "experiments" / "002-foreign-q-prediction" / "verify_builds.py"


@pytest.fixture(scope="module")
def vb():
    spec = importlib.util.spec_from_file_location("exp002_verify", PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def built():
    from infomax.models import build_model
    from infomax.pstar import build_pstar

    model = build_model("exp_decay", 1, m=26, sigma=0.1, N=1)
    return model, build_pstar(model)


def test_a_sound_build_passes(vb, built):
    model, res = built
    out = vb.check(model, res.candidates, res.masses, res.capacity, [model.sigma / np.sqrt(res.budget)])
    assert out["passed"] and out["gross"] == 0
    assert abs(out["max_excess"]) < 0.1  # every candidate at or below C_N, within the Monte Carlo error


def test_an_uncovered_region_fails(vb, built):
    """Remove the weight of the upper half of the support: the candidates there lose every
    nearby atom, as the defect's weightless support members did."""
    model, res = built
    w = res.masses.copy()
    on = np.flatnonzero(w > 0)
    w[on[on.size // 2:]] = 0.0
    out = vb.check(model, res.candidates, w / w.sum(), res.capacity, [model.sigma / np.sqrt(res.budget)])
    assert not out["passed"] and out["gross"] > 0 and out["gross_weightless"] > 0
