"""Spec 002: numerical helpers replaced for speed, against independent references.

No §5 property covers these; they guard implementation changes (docs DD-K5). The cone's
posterior moments (§3.3's split, §4.5) come from the moments of a normal truncated to the
slice `[0, a]`. `scipy.stats.truncnorm.stats` computed them one scalar at a time (103 s of a
nested row's 103.5 s, 2026-11-28) and is wrong for slices much narrower than the noise (its
variance off by up to 1.5e5 relative, some negative). The vectorised helper is checked here
against a dense sum on the slice, and the cone's moments end to end against the scipy route
where scipy is right. Seconds.
"""
from __future__ import annotations

import numpy as np
import pytest
import scipy.stats

from infomax import priors002
from infomax.priors002 import _truncated_gauss_moments


def _dense(x: float, a: float, s: float, n: int = 200_000) -> tuple[float, float]:
    """Mean and variance of `N(x, s^2)` restricted to `[0, a]`, by a midpoint sum."""
    y = (np.arange(n) + 0.5) * (a / n)
    lw = -0.5 * ((y - x) / s) ** 2
    w = np.exp(lw - lw.max())
    w /= w.sum()
    mu = float(w @ y)
    return mu, float(w @ (y - mu) ** 2)


@pytest.mark.parametrize("regime,log_a", [("narrow", (-6.0, -1.3)), ("wide", (-1.3, 1.3))])
def test_truncated_moments_against_a_dense_sum(regime, log_a):
    """Slices from 1e-6 to 20 noise units, data from 8 noise units below the slice to 9 above:
    the mean within 1e-8 of the slice's width, the variance within 1e-6 relative (the dense
    sum's own accuracy at the widest slices is about 1e-7)."""
    rng = np.random.default_rng(20261128)
    s = 1.0
    xs = rng.uniform(-8, 9, 60)
    a = 10 ** rng.uniform(*log_a, 60)
    for x, ai in zip(xs, a):
        m, v = _truncated_gauss_moments(float(x), np.array([ai]), s)
        rm, rv = _dense(float(x), float(ai), s)
        assert abs(m[0] - rm) <= 1e-8 * ai
        assert abs(v[0] - rv) <= 1e-6 * rv


def test_truncated_moments_are_bounded_and_scale_free():
    """A mean inside the slice and a variance in `(0, a^2/4]` (Popoviciu), for data up to 30
    noise units away; and, for data within 10 noise units of the slice, the regime the cone's
    draws reach (beyond it has probability below 1e-23), the moments scale with the noise:
    `(x, a, s) -> (cx, ca, cs)` scales the mean by `c` and the variance by `c^2` to 1e-9. Far
    out the closed-form variance, a difference of terms of order `(x/s)^2`, keeps about eight
    digits (6.5e-9 relative at 30 noise units, 2026-11-28)."""
    rng = np.random.default_rng(20261129)
    x = rng.uniform(-30, 30, 500)
    a = 10 ** rng.uniform(-7, 1.5, 500)
    for xi, ai in zip(x, a):
        m, v = _truncated_gauss_moments(float(xi), np.array([ai]), 1.0)
        assert 0.0 <= m[0] <= ai and 0.0 < v[0] <= ai**2 / 4
        if not -10.0 <= xi <= ai + 10.0:
            continue
        m2, v2 = _truncated_gauss_moments(3.0 * float(xi), np.array([3.0 * ai]), 3.0)
        assert m2[0] == pytest.approx(3 * m[0], rel=1e-10, abs=1e-12 * ai)
        assert v2[0] == pytest.approx(9 * v[0], rel=1e-9)


def test_truncated_moments_vectorise_over_slices():
    """One datum against many slices, as the cone's moments call it, equals the slices one at
    a time."""
    a = np.array([1e-6, 0.01, 0.3, 1.0, 5.0])
    m, v = _truncated_gauss_moments(0.7, a, 1.0)
    for i, ai in enumerate(a):
        mi, vi = _truncated_gauss_moments(0.7, np.array([ai]), 1.0)
        assert m[i] == mi[0] and v[i] == vi[0]


def _scipy_moments(x: float, a: np.ndarray, s: float):
    lo, hi = (0.0 - x) / s, (a - x) / s
    m, v = scipy.stats.truncnorm.stats(lo, hi, loc=x, scale=s, moments="mv")
    return np.asarray(m, float), np.asarray(v, float)


def test_cone_moments_match_the_scipy_route(monkeypatch):
    """The cone's posterior predictive moments, `p_U` and `p_J` at the base cone `D = 3`, 30
    draws: the vectorised helper against scipy's, which is right on these slices (none
    narrower than 0.05 noise units carries weight). Means to 1e-10, covariances to 1e-8,
    against a noise variance of 1."""
    from infomax.jeffreys import build_jeffreys
    from infomax.models import build_model
    from infomax.pref import build_uniform

    model = build_model("hypercone", 3, m=26, sigma=1.0, N=1, W=50.0)
    rng = np.random.default_rng(20261130)
    theta = np.column_stack([rng.uniform(10, 50, 30), rng.uniform(0, 1, (30, 2))])
    xbar = model.y(theta) + model.sigma_eff * rng.standard_normal((30, model.m_out))
    for prior in (build_uniform(model), build_jeffreys(model)):
        mu_new, cov_new = prior.posterior_predictive_moments(model, xbar)
        with monkeypatch.context() as mp:
            mp.setattr(priors002, "_truncated_gauss_moments", _scipy_moments)
            mu_old, cov_old = prior.posterior_predictive_moments(model, xbar)
        np.testing.assert_allclose(mu_new, mu_old, rtol=0, atol=1e-10)
        np.testing.assert_allclose(cov_new, cov_old, rtol=0, atol=1e-8)


# --------------------------------------------------------------------------- IR-3 in the solver

def test_weighted_dot_raises_on_a_weighted_infinity():
    """`_wdot` sums the objective over positive weights only, and an infinite objective at a
    weighted atom is a bug, not a value (IR-3)."""
    from infomax.capacity import _wdot

    assert _wdot(np.array([0.5, 0.5, 0.0]), np.array([1.0, 3.0, np.inf])) == 2.0
    with pytest.raises(FloatingPointError):
        _wdot(np.array([0.5, 0.5]), np.array([1.0, np.inf]))


def test_difference_keeps_infinity_a_flag_and_raises_on_nan():
    """`p_lat`'s difference of divergences: an entrant empty in both tables is flagged `+inf`
    (it wants weight; only comparisons and masked sums see it); a NaN raises."""
    from infomax.capacity import _difference

    d = _difference(np.array([1.0, np.inf]), np.array([0.25, np.inf]))
    assert d[0] == 0.75 and d[1] == np.inf
    with pytest.raises(FloatingPointError):
        _difference(np.array([np.nan]), np.array([0.0]))
