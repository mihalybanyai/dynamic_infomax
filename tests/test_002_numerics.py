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

def _two_clusters():
    """Four states near the origin, three weighted and one weightless, and seven weightless
    ones 100 noise units away: more than `N_MIN_NEIGHBOURS`, so each far state's table holds
    far atoms only, and none has a weighted neighbour (2-D data, noise 1)."""
    near = np.array([[0.0, 0.0], [0.5, 0.0], [0.0, 0.5], [0.3, 0.3]])
    far = 100.0 + np.array([[0, 0], [0.5, 0], [0, 0.5], [0.5, 0.5], [1, 0], [0, 1], [1, 1]])
    w = np.concatenate([np.full(3, 1 / 3), np.zeros(1 + len(far))])
    return np.vstack([near, far]), w


@pytest.mark.parametrize("method", ["gh", "sobol"])
def test_kernel_table_refuses_a_state_without_a_weighted_neighbour(method):
    """A state whose table holds no weighted atom has no divergence in the table (the true
    one is finite): the table marks it, from its neighbour lists and the weights alone, and
    raises rather than return a value for it (IR-3: no infinity as a flag). A weightless
    state with a weighted neighbour has a finite divergence."""
    from infomax.mixture import KernelTable, log0

    Y, w = _two_clusters()
    table = KernelTable(Y, Y, 1.0, method=method)
    assert table.empty(w).tolist() == [False] * 4 + [True] * 7
    with pytest.raises(FloatingPointError):
        table.f(log0(w))
    with pytest.raises(FloatingPointError):
        table.f_and_jacobian(w)
    near = KernelTable(Y[:4], Y, 1.0, method=method)
    f, jac = near.f_and_jacobian(w)
    assert np.all(np.isfinite(f)) and np.all(np.isfinite(jac)) and np.all(np.isfinite(near.f(log0(w))))


def test_newton_never_sees_a_member_without_a_weighted_neighbour():
    """The solver drops such members, all weightless, before it evaluates the objective;
    what remains is finite."""
    from infomax.capacity import GaussianObjective, _drop_isolated

    Y, w = _two_clusters()
    obj = GaussianObjective(Y, 1.0)
    S, w2 = _drop_isolated(obj, np.arange(len(Y)), w)
    assert S.tolist() == [0, 1, 2, 3] and np.isclose(w2.sum(), 1.0)
    f, J = obj.f_and_jac(S, w2)
    assert np.all(np.isfinite(f)) and np.all(np.isfinite(J))


def test_the_boundary_is_a_state_not_a_weight():
    """A member sits on the simplex's boundary when its weight is 0 or it is an entrant still
    seeded, never because its weight is small (IR-3: no value as a flag). A threshold at
    `1e-10` of the largest weight took the light atoms a converged `p_lat` holds (13 at the
    hypercone `D = 4`, down to `7e-13`) out of the support before every sweep, and the solve
    cycled to the round cap with 20.5 nats of violation (T16(b), slow suite, 2026-11-29)."""
    from infomax.capacity import ENTRANT_WEIGHT, _on_boundary

    w = np.array([0.5, 1e-14, ENTRANT_WEIGHT, ENTRANT_WEIGHT, 0.0])
    seeded = np.array([False, False, False, True, False])
    assert _on_boundary(w, seeded).tolist() == [False, False, False, True, True]


def test_only_an_entrant_without_a_weighted_neighbour_is_seeded():
    """An entrant with a weighted neighbour joins with weight 0, as before 2026-11-29: its
    objective and Jacobian column are finite there. One without would have an empty mixture
    at weight 0 and joins seeded at `ENTRANT_WEIGHT`. Seeding every entrant made Newton crawl
    at the hypercone `D = 4`, beside atoms of weight `1e-13` (`_admit`)."""
    from infomax.capacity import ENTRANT_WEIGHT, GaussianObjective, _admit

    Y, _ = _two_clusters()
    S, w, seeded = _admit(GaussianObjective(Y, 1.0), np.array([0, 1, 2]), np.full(3, 1 / 3), np.arange(3, 11))
    assert S.tolist() == list(range(11)) and seeded.tolist() == [False] * 4 + [True] * 7
    assert w[3] == 0.0 and np.allclose(w[4:], ENTRANT_WEIGHT * w[:3].max(), rtol=1e-9) and np.isclose(w.sum(), 1.0)


def test_an_uncovered_entrant_gains_weight_and_leaves_the_seeded_state():
    """A seeded entrant twenty noise units from every atom has a divergence of about 28 nats:
    Newton raises it, after which it is an ordinary member of the support, no longer pinned
    or dropped as an entrant. Its Hessian entry, `-1/w`, is `1e12` times the others', which
    the equilibrated solve takes without a `LinAlgWarning` (DD-S1, *Entrants*)."""
    from infomax.capacity import ENTRANT_WEIGHT, GaussianObjective, _newton

    Y = np.array([[0.0, 0.0], [3.0, 0.0], [0.0, 3.0], [20.0, 20.0]])
    w = np.array([1 / 3, 1 / 3, 1 / 3, ENTRANT_WEIGHT / 3])
    w /= w.sum()
    S, w2, lam, f, seeded = _newton(GaussianObjective(Y, 1.0), np.arange(4), w, tol=1e-8,
                                    seeded=np.array([False, False, False, True]))
    assert S.tolist() == [0, 1, 2, 3] and not seeded.any()
    assert w2[3] > 0.1 and np.max(np.abs(f - lam)) < 1e-4  # Newton stops when I stalls


def _assert_capacity_kkt(obj, n: int, S: np.ndarray, w: np.ndarray, lam: float, f: np.ndarray) -> None:
    """The optimality conditions of the capacity over `n` candidates: `f = lambda` on the
    support and `f <= lambda` off it, under the returned weights."""
    assert np.max(np.abs(f - lam)) < 1e-9, f - lam
    off = np.setdiff1d(np.arange(n), S)
    assert np.all(obj.f(off, S, w) <= lam + 1e-9), obj.f(off, S, w) - lam


def test_a_step_to_the_boundary_ends_at_exactly_zero():
    """A light member (`1e-13`) whose `f` lies below lambda blocks Newton's step at its own
    weight's size. The step ends where that weight reaches zero, and the weight is set to
    exactly zero: `w + a_max dw` left `1.3e-29`, which kept the member off the boundary, and
    Newton stopped where it started, with 1.6 nats of residual (0.249 nats, against the
    0.551 of the two heavy atoms at even weights). Light members are how a converged support
    looks after the boundary fix (the boundary a state, DD-S1, *Entrants*): at the hypercone
    curvature ¼, `D = 2`, `p*` stopped at the round cap with 465 atoms and 0.011 nats of
    violation, where it had converged in 6 s with 131 (tier 1, 2026-11-30)."""
    from infomax.capacity import GaussianObjective, _newton

    Y = np.array([[-2.6, 2.2], [-1.1, -0.6], [-1.2, -0.6]])
    w = np.array([0.1, 0.9, 1e-13])
    obj = GaussianObjective(Y, 1.0)
    S, w2, lam, f, _ = _newton(obj, np.arange(3), w / w.sum(), tol=1e-10)
    assert S.tolist() == [0, 1]
    _assert_capacity_kkt(obj, 3, S, w2, lam, f)


def test_a_step_cut_short_at_the_boundary_is_not_a_stall():
    """A light member whose `f` lies above lambda can still block the step, when Newton moves
    mass from it to a near-duplicate neighbour: the step to the boundary gains almost
    nothing, but it changes which members sit there, and Newton goes on. Stopping on that
    step's gain (`< 1e-15`) left the solve at 0.977 nats, 0.12 nats of residual, against
    0.982 at the optimum."""
    from infomax.capacity import GaussianObjective, _newton

    Y = np.array([[2.3, 0.8], [0.0, -1.8], [-2.4, 1.5], [2.1, 0.8], [2.2, 0.8]])
    w = np.array([0.3, 0.3, 0.4, 1e-13, 1e-13])
    obj = GaussianObjective(Y, 1.0)
    S, w2, lam, f, _ = _newton(obj, np.arange(5), w / w.sum(), tol=1e-10)
    assert S.tolist() == [0, 1, 2]
    _assert_capacity_kkt(obj, 5, S, w2, lam, f)


def test_newtons_step_is_solved_accurately_and_quietly_across_80_orders_of_magnitude():
    """A Hessian whose diagonal spans `1e80` (a member whose mixture is nearly empty) is badly
    scaled, not singular: the equilibrated solve returns the exact step, with no
    `LinAlgWarning` (an error under the suite's filter), where an unscaled solve warns."""
    import warnings

    import scipy.linalg

    from infomax.capacity import _solve_bordered

    diag = np.array([-1.0, -2.0, -1e80])
    g = np.array([1.0, 2.0, 3.0])
    nu = np.sum(g / diag) / np.sum(1 / diag)  # for diagonal B: x_i = (g_i - nu) / B_ii, sum x = 0
    x = _solve_bordered(np.diag(diag), g)
    np.testing.assert_allclose(x, (g - nu) / diag, rtol=1e-12, atol=0)
    bordered = np.block([[np.diag(diag), np.ones((3, 1))], [np.ones((1, 3)), np.zeros((1, 1))]])
    with pytest.raises(scipy.linalg.LinAlgWarning), warnings.catch_warnings():
        warnings.simplefilter("error", scipy.linalg.LinAlgWarning)
        scipy.linalg.solve(bordered, np.concatenate([g, [0.0]]))


def test_weighted_dot_and_difference_take_finite_values_only():
    """No infinity reaches the solver's sums or `p_lat`'s difference: either raises on one,
    weighted or not, and on a NaN."""
    from infomax.capacity import _difference, _wdot

    assert _wdot(np.array([0.5, 0.5, 0.0]), np.array([1.0, 3.0, 7.0])) == 2.0
    assert _difference(np.array([1.0]), np.array([0.25]))[0] == 0.75
    for bad in (np.inf, np.nan):
        with pytest.raises(FloatingPointError):
            _wdot(np.array([0.5, 0.5, 0.0]), np.array([1.0, 3.0, bad]))
        with pytest.raises(FloatingPointError):
            _difference(np.array([1.0, bad]), np.array([0.25, 0.0]))


def test_binomial_divergence_is_truly_infinite_where_the_mixture_misses_a_count():
    """The binomial objective's `+inf` is a true value: a state that can produce a count the
    mixture cannot. The solver accepts it in the candidate sweep, where comparisons alone
    read it; inside the support such a state is isolated and leaves before Newton."""
    from infomax.capacity import BinomialObjective, GaussianObjective

    obj = BinomialObjective(np.array([0.0, 0.5, 1.0]), 2)
    S, w = np.array([0, 2]), np.array([0.5, 0.5])
    f = obj.f(np.array([0, 1, 2]), S, w)
    assert np.all(np.isfinite(f[[0, 2]])) and f[1] == np.inf
    assert obj.true_infinities and not GaussianObjective(np.zeros((2, 1)), 1.0).true_infinities
    assert obj.isolated(np.array([0, 1, 2]), np.array([0.5, 0.0, 0.5])).tolist() == [False, True, False]


def test_a_four_dimensional_span_takes_a_fourth_quadrature_direction():
    """The per-state divergence where a state's neighbours span four directions (DD-K1). On
    the 3^4 grid at 1.5 noise units every state's span is four-dimensional; integrating three
    directions and taking the fourth to second order erred by up to 4.5e-2 nats here (8.9e-3
    on the cone `D = 4` `p_lat`, 2026-11-30). With the fourth on 4 nodes beside the
    three-direction rule it errs by at most 1.3e-4, against the mean of two 32 768-point Sobol
    estimates (DD-K1's reference, which agree to 1e-5). Nine states, for speed."""
    from infomax.mixture import KernelTable, kl_to_mixture

    Y = np.stack(np.meshgrid(*[np.arange(3) * 1.5] * 4, indexing="ij"), axis=-1).reshape(-1, 4)
    lw = np.full(Y.shape[0], -np.log(Y.shape[0]))
    states = Y[::9]
    assert np.all(KernelTable(states, Y, 1.0)._data[6] == 5)  # node set 5: four leading directions
    ref = 0.5 * sum(kl_to_mixture(states, Y, lw, 1.0, method="sobol", n_q=32768, seed=sd, chunk=4) for sd in (11, 12))
    f = kl_to_mixture(states, Y, lw, 1.0)
    assert np.max(np.abs(f - ref)) < 5e-4, f - ref


@pytest.mark.parametrize("D", [3, pytest.param(4, marks=[pytest.mark.slow, pytest.mark.dim(4)])])
@pytest.mark.parametrize("ranking", ["slowest", "fastest"])
def test_pref_tables_against_direct_quadrature(D, ranking):
    """Exp-decay `p_ref` at `D >= 3` (docs DD-A2) takes `log Z(psi)` and `E(psi)`, the
    normaliser of the conditional Jeffreys factor and the exponent of `[^3-schur]`'s formula,
    from a table in the log distance of `psi` to the end where the other rates' range
    collapses. At random `psi` across the table, the interpolated values lie within 1e-4 of
    the direct nested quadrature they tabulate."""
    from infomax.models import build_model
    from infomax.pref import _nuisance_integrals, _RankedTable

    model = build_model("exp_decay", D, m=26, sigma=0.1, N=1)
    table = _RankedTable(model, ranking)
    lo, hi = float(model.box.low[0]), float(model.box.high[0])
    rng = np.random.default_rng(20261203)
    d = (hi - lo) / (1.0 + np.exp(-rng.uniform(table.z_min, table.z_max, 40)))  # across the table, both ends
    psi = lo + d if ranking == "slowest" else hi - d
    want_logZ, want_E = _nuisance_integrals(model, psi, ranking)
    got_logZ, got_E = table(psi)
    np.testing.assert_allclose(got_logZ, want_logZ, atol=1e-4)
    np.testing.assert_allclose(got_E, want_E, atol=1e-4)
