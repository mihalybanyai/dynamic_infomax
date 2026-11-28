"""Experiment 002's report: the readings it computes from the runner's tables.

`experiments/002-foreign-q-prediction/report.py` writes REPORT.md (spec §6.4). These tests pin
what its numbers mean: the reading of a gap against its Monte-Carlo error (§3.7), §5.4's
escalation rule, the exchange (§2.4), the trend across `D` on a nested nature (§3.7), the
θ1-only prediction of a prior's loss on the cone's nested natures, and that the report keeps
§6.4's ten items in order, marking those a tier does not fill. Seconds; no cell is computed.
"""
from __future__ import annotations

import importlib.util
import sys
from math import log, sqrt
from pathlib import Path

import numpy as np
import pytest

REPORT_PY = Path(__file__).resolve().parents[1] / "experiments" / "002-foreign-q-prediction" / "report.py"


@pytest.fixture(scope="module")
def rep():
    spec = importlib.util.spec_from_file_location("exp002_report", REPORT_PY)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_verdict_reads_two_errors(rep):
    """A gap is read as a lead only beyond `Z_READ` errors; exactly at it, a tie."""
    assert rep.Z_READ == 2.0
    assert rep.verdict(-0.3, 0.1) == "ahead"
    assert rep.verdict(0.3, 0.1) == "behind"
    assert rep.verdict(0.15, 0.1) == "tie"
    assert rep.verdict(-0.2, 0.1) == "tie"


def test_escalation_rule(rep):
    """§5.4: more draws where a gap's error exceeds a tenth of its size."""
    assert rep.escalate(0.1, 0.011)
    assert not rep.escalate(0.1, 0.009)
    assert rep.escalate(0.0, 0.001)


def _row(cell, nature, mm, se, **kw):
    r = {"seed_stream": {"cell": cell, "row": 0}, "nature": nature, "mismatch_R": mm,
         "mismatch_R_mcse": se, "D": int(cell[-1])}
    r.update(kw)
    return r


def test_exchange(rep):
    """What `a` loses in `b`'s world minus what `b` loses in `a`'s; errors add in
    quadrature, the two rows having independent draws."""
    rows = {"p*": _row("x/base/D2", "p*", {"p*": 0.0, "p_J": 0.7}, {"p*": 0.0, "p_J": 0.08}),
            "p_J": _row("x/base/D2", "p_J", {"p*": 0.3, "p_J": 0.0}, {"p*": 0.06, "p_J": 0.0})}
    e, se = rep.exchange(rows, "p*", "p_J")
    assert e == pytest.approx(0.3 - 0.7) and se == pytest.approx(0.1)


def test_trend_from_first_to_last_D(rep):
    """A prior's rise across the sweep is its mismatch at the largest `D` minus at the
    smallest; the comparison of two priors' rises carries all four errors."""
    track = {1: _row("x/base/D1", "nested:a", {"p*": 0.8, "p_J": 0.7}, {"p*": 0.01, "p_J": 0.01}),
             4: _row("x/base/D4", "nested:a", {"p*": 1.4, "p_J": 3.7}, {"p*": 0.02, "p_J": 0.09})}
    d, se = rep.trend_gap(track, "p*", "p_J")
    assert d == pytest.approx((1.4 - 0.8) - (3.7 - 0.7))
    assert se == pytest.approx(sqrt(0.01**2 + 0.01**2 + 0.02**2 + 0.09**2))


@pytest.mark.parametrize("half", [(0.0, 25.0), (25.0, 50.0)])
@pytest.mark.parametrize("D", [1, 2, 4, 8])
def test_theta1_kl_matches_quadrature(rep, half, D):
    """KL from a nature uniform on a half of θ1 to Jeffreys' θ1-marginal `D θ1^{D-1}/W^D`,
    in closed form, against a midpoint sum; at `D = 1` it is log 2."""
    a, b = half
    t = np.linspace(a, b, 400_001)[1:]
    t = t - (t[1] - t[0]) / 2
    q = 1.0 / (b - a)
    num = float(np.mean(np.log(q) - np.log(D * t ** (D - 1) / rep.W_CONE**D)))
    assert rep.theta1_kl(a, b, D) == pytest.approx(num, abs=1e-3)
    if D == 1:
        assert rep.theta1_kl(a, b, 1) == pytest.approx(log(2))


def test_report_keeps_the_items_of_6_4(rep):
    """The ten items of §6.4 in order; those tier 0 cannot fill say so and name the tier."""
    assert len(rep.ITEMS) == 10
    text = rep.pending_items_markdown()
    for k in (5, 6, 7, 8):
        assert f"## {k}. " in text and "Pending" in text
    titles = [t for t, _ in rep.ITEMS]
    assert titles[0].startswith("The A&M Fig. 5 reproduction") and titles[9].startswith("Notes")
