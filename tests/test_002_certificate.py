"""Spec 002 §6.5: the certificate of every capacity build (AGENTS.md, *Certificates*).

An independent Monte-Carlo check of a build's equalizer, aimed at gross failures: no
candidate's divergence exceeds the atoms' weighted mean, on common draws, by more than
`max(1 nat, 5 paired errors)`, and the build's value lies within that margin of the mean.
A failed certificate raises in the build, so the build is never cached. The synthetic cases
take seconds; the two real builds (the cheap cell's `p*` and the square cone `D = 3`'s
`p_lat`, the build tier 1 found falsely converged) under a minute each.
"""
from __future__ import annotations

import numpy as np
import pytest

from infomax import certificate
from spec002_common import cheap_model, cone_model


def _ring(n: int = 80, far: int = 0):
    """`n` candidates on a circle in 2-D data, one noise unit apart, every other one an atom
    of equal weight: by symmetry every candidate's divergence is the same. `far` more
    candidates lie 30 noise units outside the circle, with no atom near them."""
    r = n / (2 * np.pi)
    a = 2 * np.pi * np.arange(n) / n
    Y = np.stack([r * np.cos(a), r * np.sin(a)], axis=1)
    if far:
        b = 2 * np.pi * np.arange(far) / far
        Y = np.vstack([Y, np.stack([(r + 30) * np.cos(b), (r + 30) * np.sin(b)], axis=1)])
    w = np.zeros(len(Y))
    w[0:n:2] = 2.0 / n
    return Y, w


def test_an_uncovered_region_fails_and_a_covered_one_passes():
    """The defect's signature: candidates tens of noise units beyond every atom have a
    divergence of hundreds of nats above the value. Without them the ring passes."""
    Y, w = _ring()
    value = certificate.weighted_mean_divergence(Y, w, [1.0])
    ok = certificate.check(Y, w, value, [1.0])
    assert ok["passed"] and ok["gross"] == 0 and ok["worst_excess"] < 1.0, ok
    Y, w = _ring(far=20)
    bad = certificate.check(Y, w, value, [1.0])
    assert not bad["passed"] and bad["gross"] >= 20 and bad["worst_excess"] > 100.0, bad
    with pytest.raises(certificate.CertificateFailed):
        certificate.require(bad, "a ring with uncovered candidates")


def test_a_wrong_value_fails():
    """The build's value must agree with its atoms' weighted mean divergence."""
    Y, w = _ring()
    value = certificate.weighted_mean_divergence(Y, w, [1.0])
    rec = certificate.check(Y, w, value + 3.0, [1.0])
    assert not rec["passed"] and abs(rec["value_gap"] + 3.0) < 0.5, rec


def test_a_difference_of_divergences_is_checked_on_common_draws():
    """`p_lat`'s objective, the divergence at the smaller noise minus at the larger, on the
    same draws: the ring passes, and fails with candidates far outside it."""
    noises = [1.0 / np.sqrt(2.0), 1.0]
    Y, w = _ring()
    value = certificate.weighted_mean_divergence(Y, w, noises)
    assert certificate.check(Y, w, value, noises)["passed"]
    Y, w = _ring(far=20)
    assert not certificate.check(Y, w, value, noises)["passed"]


def test_the_check_is_deterministic_and_shares_no_code_with_the_solver():
    """Fixed draws, so a cached build's certificate is the one a fresh build computes; and
    the module imports neither the solver nor its kernel tables."""
    import ast
    import inspect

    Y, w = _ring()
    a, b = (certificate.check(Y, w, 1.0, [1.0]) for _ in range(2))
    assert {k: v for k, v in a.items() if k != "seconds"} == {k: v for k, v in b.items() if k != "seconds"}
    tree = ast.parse(inspect.getsource(certificate))
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    imported |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    assert not any(m.startswith("infomax") for m in imported), imported


def test_pstar_and_plat_builds_carry_a_passed_certificate():
    """Every capacity build is certified when it is built: the cheap cell's `p*`, and the
    `p_lat` at the square cone `D = 3` that once converged falsely."""
    from infomax.plat import build_plat
    from infomax.pstar import build_pstar

    for res in (build_pstar(cheap_model()), build_plat(cone_model(3))):
        rec = res.certificate
        assert rec is not None and rec["passed"] and rec["gross"] == 0, rec
        assert rec["n_x"] == certificate.N_X and rec["candidates"] > 0


def test_a_failed_certificate_stops_the_build(monkeypatch, tmp_path):
    """The build raises, and nothing is stored in the build cache."""
    from infomax.pstar import build_pstar

    monkeypatch.setenv("INFOMAX_BUILD_CACHE", str(tmp_path))
    real = certificate.check
    monkeypatch.setattr(certificate, "check", lambda *a, **k: {**real(*a, **k), "passed": False})
    with pytest.raises(certificate.CertificateFailed):
        build_pstar(cheap_model(), spacing=0.7)  # a spacing no other test builds, so no memo serves it
    assert not list(tmp_path.glob("*.pkl"))
