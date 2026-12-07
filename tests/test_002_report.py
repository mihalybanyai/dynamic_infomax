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


def test_errors_are_widened_once_at_load(rep):
    """Every Monte-Carlo error in a row is multiplied by `MC_ERROR_SCALE`, the measured spread
    of z-scores (red team m4): the scores' errors and each `[mean, error]` pair of the gaps.
    Means are untouched, and so is the input. A beyond-the-cap label survives only if the
    excess over `C_N` still clears four widened errors plus the capacity gap."""
    row = {
        "R_mean": {"p*": 1.0, "p_J": 2.0, "p_U": 1.45}, "R_mcse": {"p*": 0.1, "p_J": 0.1, "p_U": 0.1},
        "r_mcse": {"p*": 0.01, "p_J": 0.02}, "mismatch_R_mcse": {"p_J": 0.1}, "mismatch_r_mcse": {"p_J": 0.02},
        "C_N": 1.0, "capacity_gap": 0.0, "beyond_cap": {"p*": False, "p_J": True, "p_U": True},
        "gap_J": {"p*": {"R": [-1.0, 0.1], "r": [-0.2, 0.05]}}, "gap_pair": {"p*|p_U": {"R": [-0.5, 0.1]}},
        "gap_budget": {"R": [-0.1, 0.02]}, "gap_rival": None, "delta_R_pref": {"slowest": [-0.3, 0.1]},
    }
    k = rep.MC_ERROR_SCALE
    assert 1.0 < k < 1.5
    (w,) = rep.widen_errors([row])
    assert w["R_mcse"]["p_J"] == pytest.approx(0.1 * k) and w["r_mcse"]["p_J"] == pytest.approx(0.02 * k)
    assert w["mismatch_R_mcse"]["p_J"] == pytest.approx(0.1 * k)
    assert w["gap_J"]["p*"]["r"] == pytest.approx([-0.2, 0.05 * k])
    assert w["gap_pair"]["p*|p_U"]["R"] == pytest.approx([-0.5, 0.1 * k])
    assert w["gap_budget"]["R"] == pytest.approx([-0.1, 0.02 * k])
    assert w["delta_R_pref"]["slowest"] == pytest.approx([-0.3, 0.1 * k])
    assert w["gap_rival"] is None and w["R_mean"] == row["R_mean"]
    assert row["R_mcse"]["p_J"] == 0.1  # the input is left as it was
    assert w["beyond_cap"] == {"p*": False, "p_J": True, "p_U": False}  # 0.45 > 0.4, < 4 × 0.1 k


def _slope_row(cell, nature, mm, se=0.1):
    return {"nature": nature, "D": int(cell.rsplit("D", 1)[1]), "seed_stream": {"cell": cell, "row": 0},
            "mismatch_R": dict(mm), "mismatch_R_mcse": {p: se for p in mm}}


def test_tail_slopes_per_group_over_natures_present_at_every_D(rep):
    """F4 (result red team): per cell kind and group of natures, each prior's largest `R_N`
    mismatch at `D` = 2, 3, 4 over the natures present at all three, away from its own world;
    its slope in `D` is the least-squares one, `(y4 − y2)/2`, with the error of the two end
    values. A nature present at `D = 2` only (here `p_ref[stiffest]`'s world) does not enter."""
    rows = []
    for D, (a, b, few) in {2: (0.4, 0.3, 1.0), 3: (0.6, 0.2, 1.1), 4: (0.8, 0.5, 1.2)}.items():
        cell = f"exp_decay/base/D{D}"
        rows += [_slope_row(cell, "p_J", {"p*": a, "p_J": 0.0, "p_U": 0.2}),
                 _slope_row(cell, "p_U", {"p*": b, "p_J": 0.9, "p_U": 0.0}),
                 _slope_row(cell, "nested:few_rates", {"p*": few, "p_J": 3.0 * D, "p_U": 2.0}),
                 _slope_row(cell, "p_proj", {"p*": 9.0, "p_J": 9.0, "p_U": 9.0})]  # a relative's world
    rows.append(_slope_row("exp_decay/base/D2", "p_ref[stiffest]", {"p*": 5.0, "p_J": 5.0, "p_U": 5.0}))
    t = rep.tail_slopes(rows)
    (k, slope, err, top), = t[("exp_decay/base", "round robin")]["p*"]
    assert k == "exp_decay/base" and slope == pytest.approx((0.8 - 0.4) / 2) and top == pytest.approx(0.8)
    assert err == pytest.approx(0.1 * 2 ** 0.5 / 2)
    (_, slope_J, _, _), = t[("exp_decay/base", "round robin")]["p_J"]
    assert slope_J == pytest.approx(0.0)  # p_U's world only: its own is excluded
    (_, slope_few, _, _), = t[("exp_decay/base", "nested")]["p_J"]
    assert slope_few == pytest.approx(3.0)
    assert ("exp_decay/base", "stress") not in t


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
    """The ten items of §6.4 in order; those tier 0 cannot fill say so and name the tier. Item 5
    is written at every tier, since its tails need only the table (spec §6.4, 2026-11-30)."""
    assert len(rep.ITEMS) == 10
    text = rep.pending_items_markdown()
    for k in (6, 7, 8):
        assert f"## {k}. " in text and "Pending" in text
    assert "## 5. " not in text
    titles = [t for t, _ in rep.ITEMS]
    assert titles[0].startswith("The A&M Fig. 5 reproduction") and titles[9].startswith("Notes")


# --------------------------------------------------------------------------- tier 1

def test_unconverged_builds_widen_the_reading(rep):
    """PLAN, *Tier 1's settings* (MB, 2026-11-29): a gap involving an unconverged build is read
    as resolved only beyond two errors plus that build's remaining violation."""
    assert rep.read(-0.03, 0.01) == "ahead"
    assert rep.read(-0.03, 0.01, extra=0.0156) == "tie"
    assert rep.read(0.05, 0.01, extra=0.02) == "behind"


def test_violations_come_from_the_build_records(rep):
    """A build counts as unconverged when its flag says so, or when its remaining violation
    exceeds the solver's acceptance whatever the flag says: `p_lat` at the square cone `D = 3`
    reported convergence with 14 nats left (tier 1, 2026-11-29)."""
    prov = {"cells": {"c/1": {"builds": {"p*": {"converged": True, "max_violation": 0.0009},
                                         "p*_10N": {"converged": False, "max_violation": 0.0156},
                                         "p_lat": {"converged": True, "max_violation": 14.0},
                                         "p_U": {"cache": "off", "seconds": 0.0}}}}}
    assert rep.violations(prov) == {("c/1", "p*_10N"): 0.0156, ("c/1", "p_lat"): 14.0}
    assert rep.suspect_builds(prov) == [("c/1", "p_lat", 14.0)]


def test_groups_follow_3_7(rep):
    """§3.7's groups: the worlds of `p*` and its relatives stand apart from the rest of the
    round robin; nested and stress natures are their own groups."""
    def g(n):
        return rep.group_of({"nature": n})

    assert g("p*") == g("p_lat") == g("p*_10N") == "worlds of p* and its relatives"
    assert g("p_U") == g("p_LN") == "round robin"
    assert g("nested:few_rates") == "few rates (nested)"
    assert g("stress:vertex") == "vertex (stress)"


def test_prior_readings_skip_home_and_jeffreys(rep):
    """A prior's gap to Jeffreys is read in every row where neither is at home, with the
    prior's violation in that cell added to the errors."""
    def row(nature, D, m, se):
        return {"nature": nature, "D": D, "seed_stream": {"cell": f"x/base/D{D}", "row": 0},
                "gap_J": {"p_lat": {"R": [m, se]}}}

    rows = [row("p_lat", 2, -1.0, 0.1), row("p_U", 2, -0.03, 0.01), row("p_U", 3, -0.03, 0.01),
            row("nested:thin", 2, 0.5, 0.1)]
    rd = rep.prior_readings(rows, "p_lat", "R", {("x/base/D3", "p_lat"): 0.02})
    assert rd[("x/base", "round robin", "D≥2")] == {"ahead": 1, "tie": 1, "behind": 0}
    assert rd[("x/base", "thin (nested)", "D≥2")] == {"ahead": 0, "tie": 0, "behind": 1}
    assert ("x/base", "worlds of p* and its relatives", "D≥2") not in rd


def test_tier1_fills_items_6_and_8(rep):
    text = rep.pending_items_markdown(tier=1)
    assert "## 7. " in text and "## 5. " not in text and "## 6. " not in text and "## 8. " not in text


def test_plat_is_neither_shown_nor_read_on_R(rep):
    """Spec §2.2 (MB, 2026-11-29): `p_lat` is read on `r_N` only. Its criterion fixes where its
    mass goes but hardly how little a disfavoured region keeps, so its `R_N` there is the
    solver's, not the principle's: the report leaves it out of every `R_N` figure, table and
    reading, and out of the `R_N` colour scale, which its losses would otherwise set."""
    assert not rep.shown("p_lat", "R") and rep.shown("p_lat", "r") and rep.shown("p*", "R")
    rows = [_row("hypercone/base/D3", "p_J", {"p*": 0.4, "p_lat": 21.0, "p_J": 0.0}, {"p*": 0.05, "p_lat": 0.5, "p_J": 0.0},
                 mismatch_r={"p*": 0.1, "p_lat": 0.05, "p_J": 0.0}, mismatch_r_mcse={"p*": 0.01, "p_lat": 0.01, "p_J": 0.0})]
    assert "p_lat" not in rep._priors(rows, "R") and "p_lat" in rep._priors(rows, "r")
    assert "p_lat" in rep._priors(rows)  # the table keeps it
    assert rep._vmax(rows, "R") == pytest.approx(0.4)
    assert rep._vmax(rows, "r") == pytest.approx(0.1)


def test_a_partial_tier_names_its_pending_cells(rep):
    """After tier 1a alone the table holds 1a's cells; the status says which of tier 1's cells
    are not in it yet, so a partial table is never read as the whole tier (MB, 2026-11-30)."""
    assert rep.pending_markdown({"part": None, "pending": {}}) == ""
    text = rep.pending_markdown({"tier": 1, "part": "1a", "pending": {"hypercone/base/D4": ["missing"],
                                                                     "exp_decay/base/D4": ["missing"]}})
    assert "2 of tier 1's cells" in text and "`exp_decay/base/D4`" in text and "`hypercone/base/D4`" in text



# --------------------------------------------------------------------------- the tails

def _tail_row(cell, nature, mm, gap=None):
    r = _row(cell, nature, mm, {p: 0.01 for p in mm})
    r["gap_J"] = {"p*": {"R": list(gap)}} if gap else {}
    return r


def test_tails_take_the_largest_loss_outside_the_relatives_worlds(rep):
    """Spec §6.1, `tails.png` (MB, 2026-11-30): per cell kind, prior and `D`, the largest
    mismatch over the rows outside the worlds of `p*` and its relatives, with the nature that
    attains it; a relative's world is left out however large the loss there."""
    rows = [_tail_row("x/base/D2", "p_U", {"p*": 0.4, "p_J": 1.0, "p_U": 0.0}),
            _tail_row("x/base/D2", "nested:thin", {"p*": 0.7, "p_J": 2.0, "p_U": 0.5}),
            _tail_row("x/base/D2", "p*_N/10", {"p*": 0.9, "p_J": 9.0, "p_U": 4.0}),
            _tail_row("x/base/D2", "p*", {"p*": 0.0, "p_J": 5.0, "p_U": 3.0}),
            _tail_row("x/twin/D2", "p_U", {"p*": 0.45, "p_J": 1.1, "p_U": 0.0})]
    t = rep.tails(rows)
    assert t["x/base"]["p*"][2][0] == pytest.approx(0.7) and t["x/base"]["p*"][2][2] == "nested:thin"
    assert t["x/base"]["p_J"][2][0] == pytest.approx(2.0)
    assert t["x/base"]["p_U"][2][0] == pytest.approx(0.5)
    assert t["x/twin"]["p*"][2][0] == pytest.approx(0.45)
    assert "p_lat" not in t["x/base"]


def test_jeffreys_minus_pstar_is_positive_where_pstar_leads(rep):
    """The tails figure's last panel: Jeffreys' `R_N` minus `p*`'s, `-gap_J[p*][R]`, in the rows
    where neither is at home and outside the relatives' worlds, read against two errors."""
    rows = [_tail_row("x/base/D3", "p_U", {"p*": 0.4}, gap=(-0.5, 0.1)),
            _tail_row("x/base/D3", "nested:thick", {"p*": 0.6}, gap=(0.3, 0.2)),
            _tail_row("x/base/D3", "p_J", {"p*": 0.8}, gap=(0.8, 0.1)),
            _tail_row("x/base/D3", "p_proj", {"p*": 0.1}, gap=(-2.0, 0.1))]
    pts = rep.jeffreys_minus_pstar(rows)
    assert sorted((n, v, read) for _, _, n, v, _, read in pts) == [("nested:thick", -0.3, False), ("p_U", 0.5, True)]


def test_the_tails_figure_is_written(rep, tmp_path):
    rows = [_tail_row(f"x/base/D{D}", n, {"p*": 0.1 * D, "p_J": 0.5 * D, "p_U": 0.2 * D}, gap=(-0.4 * D, 0.1))
            for D in (1, 2, 3) for n in ("p_U", "nested:thin")]
    rep.figure_tails(rows, tmp_path / "tails.png")
    assert (tmp_path / "tails.png").stat().st_size > 0


# --------------------------------------------------------------------------- p_proj's build noise

def test_an_order_with_p_proj_is_read_beyond_its_build_noise(rep):
    """Spec §6.4 item 3 (MB, 2026-12-06): `p_proj`'s build noise is not in the errors, so between
    it and another budget-conscious prior a gap is read beyond two errors plus that noise, the
    twins' largest move; against Jeffreys or a privileged-information prior, as usual. Until
    2026-12-06 no order was read at all; tier 2 showed gaps the twins reproduce, beyond the noise."""
    assert rep.noise_margin("p*", "p_proj", 0.17) == 0.17 and rep.noise_margin("p_proj", "p_lat", 0.17) == 0.17
    assert rep.noise_margin("p_proj", "p_J", 0.17) == 0.0 and rep.noise_margin("p*", "p_lat", 0.17) == 0.0
    rows = [{"seed_stream": {"cell": "x/base/D2", "row": 0}, "D": 2, "nature": n,
             "gap_pair": {"p*|p_proj": {"R": [g, 0.01]}}} for n, g in (("p_J", 0.30), ("p_U", 0.10))]
    assert rep.pair_readings(rows, "p*", "p_proj", "R", {}, margin=0.17)[("x/base", "round robin", "D≥2")] == \
        {"ahead": 0, "tie": 1, "behind": 1}
    assert rep.pair_readings(rows, "p*", "p_proj", "R", {})[("x/base", "round robin", "D≥2")]["behind"] == 2


def test_twin_moves_measure_the_gap_between_replicates(rep):
    """A twin replicates its base cell on `R_N` with fresh draws and a fresh `p_proj` cloud
    (spec §2.1): the move of `gap_pair[p*|p_proj]` from cell to twin, with the two errors in
    quadrature, over the natures that are the same priors in both cells."""
    def row(cell, nature, g):
        return {"seed_stream": {"cell": cell, "row": 0}, "nature": nature, "D": int(cell[-1]),
                "gap_pair": {"p*|p_proj": {"R": list(g)}}}

    rows = [row("x/base/D2", "p_U", (-0.10, 0.03)), row("x/twin/D2", "p_U", (-0.02, 0.04)),
            row("x/base/D2", "p_proj", (0.5, 0.1)), row("x/twin/D2", "p_proj", (0.1, 0.1)),
            row("x/base/D3", "p_J", (0.0, 0.01))]
    moves = rep.twin_moves(rows)
    assert len(moves) == 1
    kind, D, nature, d, se = moves[0]
    assert (kind, D, nature) == ("x/base", 2, "p_U") and d == pytest.approx(0.08) and se == pytest.approx(0.05)


# --------------------------------------------------------------------------- the priors themselves

def test_face_distance(rep):
    """Exp-decay's axis for the priors figure: the distance in `xi` to the nearest face of the
    ordered cube, an edge rate or two coinciding rates (spec §6.1, `priors_<kind>.png`)."""
    xi = np.array([[0.2, 0.5, 0.9], [0.0, 0.3, 0.6], [0.4, 0.4, 0.5]])
    assert np.allclose(rep.face_distance(xi), [0.1, 0.0, 0.0])


def test_prior_axis_follows_the_gradient(rep):
    """`theta_1` in the cones; in exp-decay `xi` itself at `D = 1`, the face distance beyond."""
    st = np.array([[3.0, 0.2], [10.0, 0.9]])
    assert np.allclose(rep.prior_axis({"family": "hypercone", "D": 2}, st), [3.0, 10.0])
    assert np.allclose(rep.prior_axis({"family": "exp_decay", "D": 1}, np.array([[0.3], [0.8]])), [0.3, 0.8])
    assert np.allclose(rep.prior_axis({"family": "exp_decay", "D": 2}, np.array([[0.2, 0.5], [0.1, 0.95]])), [0.2, 0.05])


def _prior_file(path, family, D, priors):
    """A priors file in the runner's format (`run.save_priors`): `meta` as JSON, then each
    prior's states and weights by its place in `meta["priors"]`."""
    import json
    meta = {"cell": f"{family}/base/D{D}", "family": family, "D": D, "sigma_eff": 0.1,
            "box_low": [0.0] * D, "box_high": [1.0] * D, "priors": []}
    arrays = {}
    for i, (name, (st, w, kind)) in enumerate(priors.items()):
        meta["priors"].append({"name": name, "kind": kind, "n": len(w)})
        arrays[f"states_{i}"], arrays[f"weights_{i}"] = st, w
    np.savez_compressed(path, meta=np.array(json.dumps(meta)), **arrays)


def test_the_priors_figure_is_written(rep, tmp_path):
    rng = np.random.default_rng(0)
    for D in (1, 2, 3):
        draws = np.sort(rng.uniform(size=(500, D)), axis=1)
        atoms = np.sort(rng.uniform(size=(7, D)), axis=1)
        _prior_file(tmp_path / f"exp_decay__base__D{D}.npz", "exp_decay", D,
                    {"p*": (atoms, np.full(7, 1 / 7), "atoms"), "p_J": (draws, np.full(500, 1 / 500), "draws")})
    meta, priors = rep.read_priors(tmp_path / "exp_decay__base__D2.npz")
    assert meta["D"] == 2 and set(priors) == {"p*", "p_J"}
    rep.figure_priors(tmp_path, "exp_decay/base", tmp_path / "priors.png")
    assert (tmp_path / "priors.png").stat().st_size > 0


def test_face_mass(rep):
    """The mass a prior puts on a face of `Theta`: a coordinate at a bound, within `FACE_TOL` of
    its range, or in exp-decay two coinciding rates (spec §6.1, `priors_<kind>.png`)."""
    cone = {"family": "hypercone", "D": 2, "box_low": [0.0, 0.0], "box_high": [50.0, 1.0], "ordered": False}
    st = np.array([[10.0, 0.0], [10.0, 0.5], [50.0, 0.5], [20.0, 1.0 - 1e-9]])
    assert rep.face_mass(cone, st, np.array([0.1, 0.2, 0.3, 0.4])) == pytest.approx(0.8)
    ed = {"family": "exp_decay", "D": 2, "box_low": [0.0, 0.0], "box_high": [1.0, 1.0], "ordered": True}
    st = np.array([[0.2, 0.2], [0.2, 0.6], [0.0, 0.6]])
    assert rep.face_mass(ed, st, np.array([1.0, 1.0, 2.0])) == pytest.approx(0.75)


def test_mass_near_the_few_rates_support(rep):
    """Spec §3.7 (d633428): beside the few-rates trend, each prior's mass whose predictions lie
    within one noise unit of the nature's support, the line of coinciding rates at decay times 1
    to 5. Atoms on that line count, and so does mass near it; a coinciding pair outside the
    window, or rates far apart, do not (result red team F1)."""
    meta = {"family": "exp_decay", "D": 2, "sigma": 0.1, "N": 1, "sigma_eff": 0.1,
            "label": {"args": {"model": {"family": "exp_decay", "D": 2, "m": 26, "sigma": 0.1, "N": 1}}}}
    states = np.array([[0.6, 0.6], [0.6, 0.62], [0.05, 0.95], [0.1, 0.1]])
    w = np.array([0.4, 0.2, 0.3, 0.1])
    assert rep.few_rates_support_mass(meta, states, w) == pytest.approx(0.6)
    assert rep.few_rates_support_mass(meta, states, 2 * w) == pytest.approx(0.6)  # normalised


# --------------------------------------------------------------------------- budget against ordering

def test_tier2_fills_item_7(rep):
    assert "## 7. " in rep.pending_items_markdown(tier=1)
    assert "## 7. " not in rep.pending_items_markdown(tier=2)


def _pref_row(cell, nature, deltas):
    return {"nature": nature, "D": int(cell.rsplit("D", 1)[1]), "seed_stream": {"cell": cell, "row": 0},
            "delta_R_pref": {k: list(v) for k, v in deltas.items()}}


def test_pref_readings_skip_the_two_home_worlds(rep):
    """Item 7 (spec §3.5, §3.7): `δR(p*, p_ref)` per cell kind, ranking and `D`, in every row where
    neither prior is at home: not `p*`'s world, nor the compared `p_ref`'s (in the cones,
    where `p_ref = p_U`, `p_U`'s), with `p*`'s violation in the cell added to the errors."""
    rows = [
        _pref_row("exp_decay/base/D2", "p_J", {"slowest": (-0.5, 0.1), "fastest": (0.05, 0.1)}),
        _pref_row("exp_decay/base/D3", "p_U", {"slowest": (-0.03, 0.01), "fastest": (0.5, 0.1)}),
        _pref_row("exp_decay/base/D3", "p*", {"slowest": (-1.0, 0.1), "fastest": (-1.0, 0.1)}),
        _pref_row("exp_decay/base/D3", "p_ref[slowest]", {"slowest": (2.0, 0.1), "fastest": (1.0, 0.1)}),
        _pref_row("hypercone/base/D2", "p_U", {"p_ref": (1.0, 0.1)}),
        _pref_row("hypercone/base/D2", "stress:interior", {"p_ref": (0.5, 0.1)}),
    ]
    rd = rep.pref_readings(rows, {("exp_decay/base/D3", "p*"): 0.02})
    assert rd[("exp_decay/base", "slowest", 2)]["ahead"] == 1
    assert rd[("exp_decay/base", "slowest", 3)] == {"ahead": 0, "tie": 1, "behind": 0}  # within 2 errors + 0.02
    assert rd[("exp_decay/base", "fastest", 2)] == {"ahead": 0, "tie": 1, "behind": 0}
    assert rd[("exp_decay/base", "fastest", 3)] == {"ahead": 0, "tie": 0, "behind": 2}  # p_ref[slowest]'s world counts
    assert rd[("hypercone/base", "p_ref", 2)] == {"ahead": 0, "tie": 0, "behind": 1}


def test_p_U_is_p_refs_home_only_where_p_ref_is_read_off_it(rep):
    """In the cones with the curvature knob off, twins and the nested cones included,
    `p_ref = p_U`, so `p_U`'s world is `p_ref`'s home. The curvature cells build `p_ref`, and
    there `p_U`'s world is read like any other; only `p_ref`'s own is home (red team F2)."""
    rows = [
        _pref_row("hypercone/curv0.5/D2", "p_U", {"p_ref": (1.0, 0.1)}),
        _pref_row("hypercone/curv0.5/D2", "p_ref", {"p_ref": (1.0, 0.1)}),
        _pref_row("hypercone/curv0.25/D3", "p_U", {"p_ref": (-1.0, 0.1)}),
        _pref_row("hypercone/falloff0.1/D2", "p_U", {"p_ref": (1.0, 0.1)}),
        _pref_row("hypercone/twin/D2", "p_U", {"p_ref": (1.0, 0.1)}),
        _pref_row("hypercone/nested/D2", "p_U", {"p_ref": (1.0, 0.1)}),
    ]
    rd = rep.pref_readings(rows, {})
    assert rd[("hypercone/curv0.5", "p_ref", 2)] == {"ahead": 0, "tie": 0, "behind": 1}
    assert rd[("hypercone/curv0.25", "p_ref", 3)] == {"ahead": 1, "tie": 0, "behind": 0}
    for kind in ("hypercone/falloff0.1", "hypercone/twin", "hypercone/nested"):
        assert (kind, "p_ref", 2) not in rd


def test_item_7_names_where_p_ref_is_read_off_p_U(rep):
    """In the square and fall-off cones, twins included, `p_ref = p_U` and is read off `p_U`;
    only the curvature cells build it. Tier 2a's first report called the square-cone twin's
    `p_ref` built (2026-12-03)."""
    assert rep.pref_label("hypercone/base", "p_ref") == "`= p_U` (φ = 1)"
    assert rep.pref_label("hypercone/twin", "p_ref") == "`= p_U` (φ = 1)"
    assert rep.pref_label("hypercone/falloff0.1", "p_ref") == "`= p_U` (φ = 0.1)"
    assert rep.pref_label("hypercone/curv0.5", "p_ref") == "built"
    assert rep.pref_label("exp_decay/base", "fastest") == "fastest first"


def test_a_parts_report_names_the_part(rep):
    """A table from one part of a tier is titled by the part (`2a`), not the whole tier."""
    assert rep.tier_label({"tier": 2, "part": "2a"}) == "2a"
    assert rep.tier_label({"tier": 1, "part": None}) == "1"
    assert rep.tier_label({"tier": 0}) == "0"


def test_a_table_of_several_parts_names_them(rep):
    """A table holds every part whose cells match, whichever part's run assembled it: tier 2's
    whole table came from the `--tier 2a` run after 2b's (2026-12-06), and was titled 2a."""
    rows = [{"seed_stream": {"cell": "exp_decay/base/D2", "row": 0}},
            {"seed_stream": {"cell": "exp_decay/N8/D2", "row": 0}}]
    assert rep.tier_label({"tier": 2, "part": "2a"}, rows) == "2a and 2b"
    assert rep.tier_label({"tier": 2, "part": "2a"}, rows[:1]) == "2a"
    assert rep.tier_label({"tier": 2, "part": "2b-fine"}, rows[1:]) == "2b"


def test_a_wide_heat_map_is_split_by_group_of_natures(rep):
    """A heat map stays readable at page width: panels per row fall with a panel's width, and
    a map with more than `MAX_PANEL_ROWS` rows of panels is split into one figure per group of
    natures (§3.7's groups). Tier 2a's exp-decay map, four panels of eleven priors across,
    was unreadable (MB, 2026-12-03)."""
    wide = ["p*", "p*_N/10", "p*_10N", "p_proj", "p_LN^*", "p_J", "p_U", "p_LN",
            "p_ref[slowest]", "p_ref[fastest]", "p_ref[stiffest]"]
    parts = rep.heatmap_parts(wide + ["p_lat", "nested:few_rates"], wide)
    assert [p[0] for p in parts] == ["relatives", "round_robin", "other"]
    assert parts[0][2] == ["p*", "p*_N/10", "p*_10N", "p_lat", "p_proj", "p_LN^*"]
    assert parts[1][2] == ["p_J", "p_U", "p_LN", "p_ref[slowest]", "p_ref[fastest]", "p_ref[stiffest]"]
    assert parts[2][2] == ["nested:few_rates"]
    assert all(p[3] == min(2, len(p[2])) and -(-len(p[2]) // p[3]) <= rep.MAX_PANEL_ROWS for p in parts)
    narrow = ["p*", "p*_N/10", "p*_10N", "p_proj", "p_J", "p_U", "p_ref"]
    parts = rep.heatmap_parts(narrow + ["p_lat", "stress:vertex"], narrow)
    assert len(parts) == 1 and parts[0][0] == "" and parts[0][3] == 3
    assert rep.heatmap_file("exp_decay/base", "R", "round_robin") == "mismatch_cumulative_exp_decay_base_round_robin.png"
    assert rep.heatmap_file("exp_decay/base", "R") == "mismatch_cumulative_exp_decay_base.png"


def test_the_priors_maps_wrap_into_balanced_rows(rep):
    """At most `MAP_COLS` maps a row, the rows as even as they can be."""
    assert rep.map_grid(12) == (2, 6)
    assert rep.map_grid(8) == (2, 4)
    assert rep.map_grid(6) == (1, 6)
    assert rep.map_grid(7) == (2, 4)


def test_a_lead_under_only_some_rankings_is_reported_as_such(rep):
    """§3.7: in exp-decay `p*` is read against `p_ref` under each ranking, and a lead that holds
    under only some is reported as such: per row outside every compared prior's world, whether
    `p*` leads under all the cell's rankings, some, or none."""
    rows = [
        _pref_row("exp_decay/base/D2", "p_J", {"slowest": (-0.5, 0.1), "fastest": (0.05, 0.1), "stiffest": (-0.4, 0.1)}),
        _pref_row("exp_decay/base/D3", "p_J", {"slowest": (-0.5, 0.1), "fastest": (-0.6, 0.1)}),
        _pref_row("exp_decay/base/D3", "p_U", {"slowest": (0.5, 0.1), "fastest": (0.0, 0.1)}),
        _pref_row("exp_decay/base/D3", "p_ref[fastest]", {"slowest": (-0.5, 0.1), "fastest": (-0.6, 0.1)}),
        _pref_row("hypercone/base/D2", "p_J", {"p_ref": (-1.0, 0.1)}),
    ]
    agree = rep.ranking_agreement(rows, {})
    assert agree == {"exp_decay/base": {"all": 1, "some": 1, "none": 1}}


def test_p_ref_is_drawn_and_tabled_with_the_privileged_priors(rep):
    """`p_ref` belongs to the privileged-information priors (spec §2.2): it takes their place in
    every table, and `p_U`'s green in every figure, told apart by marker and line style, as
    `p*`'s copies are by `p*`'s blue (no eighth hue passes the palette's checks)."""
    for p in ("p_ref", "p_ref[slowest]", "p_ref[fastest]", "p_ref[stiffest]"):
        assert p in rep.PRIOR_GROUPS["privileged information"] and p in rep.PRIORS_DRAWN
        colour, marker, line = rep._prior_style(p)
        assert colour == rep.STYLE["p_U"][0] and (marker, line) != rep.STYLE["p_U"][1:]
    markers = {rep._prior_style(p)[1] for p in ("p_ref", "p_ref[slowest]", "p_ref[fastest]", "p_ref[stiffest]")}
    assert len(markers) == 4
    assert "hypercone/falloff0.1" in rep.KINDS and "hypercone/falloff0.1" in rep.SHORT


# --------------------------------------------------------------------------- tier 2b's cell kinds

@pytest.fixture(scope="module")
def run_mod():
    """The runner, for its list of cells. Importing it sets the thread variables for its
    workers; they are restored at once, as in `test_002_runner.py`."""
    import os

    from infomax.buildcache import CACHE_ENV, THREAD_VARS

    saved = {v: os.environ.get(v) for v in (*THREAD_VARS, CACHE_ENV)}
    spec = importlib.util.spec_from_file_location("exp002_run_for_report", REPORT_PY.parent / "run.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    try:
        spec.loader.exec_module(mod)
    finally:
        for v, val in saved.items():
            if val is None:
                os.environ.pop(v, None)
            else:
                os.environ[v] = val
    return mod


def test_every_cell_kind_is_registered(rep, run_mod):
    """Every kind of cell the runner makes has a title and a short name of its own, and every
    cone kind whose `p_ref` is read off `p_U` (all but the curvature cells, §3.5) the fall-off
    its model is built with. Tier 2b's 17 kinds were missing, and the report dropped their cells
    without a word (2026-12-06)."""
    kinds = {f"{c.family}/{c.variant}": c for c in run_mod.all_cells()}
    for kind, c in kinds.items():
        assert kind in rep.KINDS and kind in rep.SHORT, kind
        if c.family == "hypercone" and not c.variant.startswith("curv"):
            assert rep.FALLOFF[kind] == run_mod.model_args(c).get("falloff", 1.0), kind
    assert len({rep.SHORT[k] for k in kinds}) == len(kinds)
    assert set(rep.TIER2B_KINDS) == {f"{c.family}/{c.variant}" for c in run_mod.tier2b_only_cells()}


def test_an_unregistered_kind_fails_loudly(rep):
    rows = [{"seed_stream": {"cell": "exp_decay/base/D2", "row": 0}},
            {"seed_stream": {"cell": "exp_decay/new_knob/D2", "row": 0}}]
    with pytest.raises(ValueError, match="exp_decay/new_knob"):
        rep._kinds(rows)


def test_item_4_reads_both_boxes_and_both_fall_offs(rep):
    """§6.4 item 4: the nested natures in exp-decay in both boxes (§5.4: the whole manifold and
    the window's range), and in the cones at both fall-offs they run at (`φ = 0.5` and 0.1),
    each kind's track apart, in the panels' order; a kind absent from the table is skipped."""
    rows = [{"seed_stream": {"cell": f"{k}/D{D}", "row": 0}, "D": D, "nature": n}
            for k, n in (("exp_decay/base", "nested:few_rates"), ("exp_decay/matched", "nested:few_rates"),
                         ("hypercone/nested_falloff0.1", "nested:thin"),
                         ("hypercone/nested_falloff0.1", "nested:thick"))
            for D in (1, 2)]
    tr = rep.nested_tracks(rows)
    assert list(tr) == [("exp_decay/base", "nested:few_rates"), ("exp_decay/matched", "nested:few_rates"),
                        ("hypercone/nested_falloff0.1", "nested:thin"), ("hypercone/nested_falloff0.1", "nested:thick")]
    assert sorted(tr[("exp_decay/matched", "nested:few_rates")]) == [1, 2]


def test_the_tails_figure_keeps_to_the_kinds_before_2b(rep):
    """2b's 17 one-knob kinds would add 17 panels to `tails.png`; the figure keeps to the
    kinds before them, as the tails' table does, until MB chooses a view of the knobs."""
    t = {k: {} for k in ("exp_decay/base", "exp_decay/twin", "hypercone/falloff0.1", "exp_decay/N8",
                         "hypercone/taper0", "hypercone/falloff0.5", "hypercone/nested_falloff0.1")}
    assert [b for b, _ in rep.tail_panels(t)] == ["exp_decay/base", "hypercone/falloff0.1"]


def test_pooled_counts_keep_to_the_kinds_before_2b(rep):
    """The pooled counts (the headline, items 3 and 6) keep to tiers 0–2a's kinds: 2b's cast
    holds `p*` but not the other protagonists, so pooling its rows would count `p*` over cells
    the others are not in (2026-12-06). 2b's readings stay per kind (item 10)."""
    rd = {("exp_decay/base", "round robin", "D≥2"): {"ahead": 2, "tie": 1, "behind": 0},
          ("exp_decay/N8", "round robin", "D≥2"): {"ahead": 5, "tie": 0, "behind": 4},
          ("exp_decay/base", "round robin", "D=1"): {"ahead": 1, "tie": 0, "behind": 0}}
    assert rep.pooled(rd) == {"ahead": 2, "tie": 1, "behind": 0}


def test_pooled_counts_read_the_relatives_worlds_apart(rep):
    """§3's counts read the worlds of `p*` and its relatives apart from the other groups, as
    §2.5 and §3.7 do (result red team m1); without the filter every group is pooled."""
    rel = "worlds of p* and its relatives"
    rd = {("exp_decay/base", "round robin", "D≥2"): {"ahead": 2, "tie": 1, "behind": 0},
          ("exp_decay/base", "few rates (nested)", "D≥2"): {"ahead": 1, "tie": 0, "behind": 0},
          ("exp_decay/base", rel, "D≥2"): {"ahead": 7, "tie": 0, "behind": 1}}
    assert rep.pooled(rd) == {"ahead": 10, "tie": 1, "behind": 1}
    assert rep.pooled(rd, relatives=False) == {"ahead": 3, "tie": 1, "behind": 0}
    assert rep.pooled(rd, relatives=True) == {"ahead": 7, "tie": 0, "behind": 1}


# --------------------------------------------------------------------------- tier 2b across its knobs

def _knob_row(cell, sigma, N, nature, gJ=None, pref=None):
    D = int(cell.rsplit("D", 1)[1])
    return {"seed_stream": {"cell": cell, "row": 0}, "D": D, "sigma": sigma, "N": N, "nature": nature,
            "gap_J": {"p*": {"R": list(gJ)}} if gJ else {}, "delta_R_pref": {k: list(v) for k, v in (pref or {}).items()}}


def test_resolution_series_put_sigma_and_N_on_one_axis(rep):
    """§2.4 reads the table per `σ` and `N`; `R_N` depends on `σ/√N` alone (§2.1), so both
    series share that axis, each with the base cell, and meet where `σ/√N` coincides. The twin,
    a replicate of the base cell, is in neither."""
    rows = [_knob_row(f"exp_decay/{v}/D2", s, n, "p_U") for v, s, n in
            (("base", 0.1, 1), ("sigma0.05", 0.05, 1), ("sigma0.2", 0.2, 1), ("N2", 0.1, 2), ("N4", 0.1, 4),
             ("twin", 0.2, 4))]
    ser = rep.resolution_series(rows, "exp_decay")
    assert [k for _, k in ser["sigma"]] == ["exp_decay/sigma0.05", "exp_decay/base", "exp_decay/sigma0.2"]
    assert [k for _, k in ser["N"]] == ["exp_decay/N4", "exp_decay/N2", "exp_decay/base"]
    assert [round(x, 4) for x, _ in ser["N"]] == [0.05, 0.0707, 0.1]
    assert ser["sigma"][0][0] == pytest.approx(ser["N"][0][0])


def test_shape_series_start_from_the_base_cell(rep):
    """The knobs other than resolution, in their order, each from its family's base cell (§5.4):
    exp-decay's box, the cone's taper and fall-off; every kind registered."""
    assert [(f, k) for f, k, _ in rep.SHAPE_SERIES] == [("exp_decay", "box"), ("hypercone", "taper"),
                                                        ("hypercone", "fall-off")]
    for family, _, cells in rep.SHAPE_SERIES:
        assert cells[0][0] == f"{family}/base"
        assert all(k in rep.KINDS for k, _ in cells)
    assert [lab for _, lab in rep.SHAPE_SERIES[2][2]] == ["1", "½", "0.1"]


def test_knob_lines_keep_to_shared_natures_away_from_home(rep):
    """A line per nature present in every cell of the series at that `D`, where neither compared
    prior is at home: for the gap to Jeffreys, not `p*`'s world nor Jeffreys'; for `δR(p*, p_ref)`,
    not `p*`'s nor the ranking's (§3.7). A nature in some cells only (tier 1's relatives, in the
    base cell) draws no line."""
    kinds = ["exp_decay/base", "exp_decay/sigma0.2"]
    rows = []
    for k, s in zip(kinds, (0.1, 0.2)):
        rows += [_knob_row(f"{k}/D2", s, 1, "p_U", gJ=(0.1 * s, 0.01), pref={"slowest": (0.2, 0.01)}),
                 _knob_row(f"{k}/D2", s, 1, "p*", gJ=(-1.0, 0.1), pref={"slowest": (-1.0, 0.1)}),
                 _knob_row(f"{k}/D2", s, 1, "p_ref[slowest]", gJ=(0.3, 0.1), pref={"slowest": (0.5, 0.1)})]
    rows.append(_knob_row("exp_decay/base/D2", 0.1, 1, "p*_N/10", gJ=(-2.0, 0.1)))
    lines = rep.knob_lines(rows, kinds, 2, "J")
    assert sorted(lines) == ["p_U", "p_ref[slowest]"]
    assert lines["p_U"] == [pytest.approx((0.01, 0.01)), pytest.approx((0.02, 0.01))]
    assert sorted(rep.knob_lines(rows, kinds, 2, "slowest")) == ["p_U"]
    assert rep.knob_lines(rows, kinds, 4, "J") == {}


def test_the_knob_figures_are_written(rep, tmp_path):
    rows = []
    for fam, base_s, variants in (("exp_decay", 0.1, (("base", 0.1, 1), ("sigma0.2", 0.2, 1), ("N2", 0.1, 2),
                                                      ("matched", 0.1, 1))),
                                  ("hypercone", 1.0, (("base", 1.0, 1), ("sigma2", 2.0, 1), ("N2", 1.0, 2),
                                                      ("taper0", 1.0, 1), ("falloff0.5", 1.0, 1)))):
        for v, s, n in variants:
            for D in (2, 4):
                pref = {"slowest": (0.1, 0.05), "fastest": (0.2, 0.05)} if fam == "exp_decay" else {"p_ref": (0.1, 0.05)}
                rows += [_knob_row(f"{fam}/{v}/D{D}", s, n, nat, gJ=(-0.1 * D * s / base_s, 0.05), pref=pref)
                         for nat in ("p_J", "p_LN" if fam == "exp_decay" else "stress:interior")]
    rep.figure_knobs_resolution(rows, tmp_path / "knobs_resolution.png")
    rep.figure_knobs_shape(rows, tmp_path / "knobs_shape.png")
    assert (tmp_path / "knobs_resolution.png").stat().st_size > 0
    assert (tmp_path / "knobs_shape.png").stat().st_size > 0


# --------------------------------------------------------------------------- the summary's practical reading

def test_the_practical_reading_treats_close_calls_as_ties(rep):
    """MB (2026-12-06): close calls are ties, since a practical algorithm's approximation errors
    would swamp them. A gap counts beyond two errors (plus a build's violation), a fifth of the
    larger loss, and a floor in nats."""
    assert rep.practical(-0.5, 0.05, 1.0) == "ahead"
    assert rep.practical(0.5, 0.05, 1.0) == "behind"
    assert rep.practical(-0.15, 0.01, 1.0) == "tie"  # below a fifth of the loss at stake
    assert rep.practical(-0.04, 0.001, 0.05) == "tie"  # below the floor
    assert rep.practical(0.3, 0.2, 0.1) == "tie"  # within two errors
    assert rep.practical(0.3, 0.05, 1.0, extra=0.25) == "tie"  # within two errors and the violation
    assert rep.practical(-0.15, 0.01, 0.2, floor=0.17) == "tie"  # within a raised floor (build noise)


def _sum_row(cell, nature, mm, gJ=None, pref=None, pair=None):
    D = int(cell.rsplit("D", 1)[1])
    return {"seed_stream": {"cell": cell, "row": 0}, "D": D, "nature": nature, "D_max": None,
            "mismatch_R": mm, "mismatch_R_mcse": {p: 0.01 for p in mm},
            "gap_J": {"p*": {"R": list(gJ)}} if gJ else {},
            "delta_R_pref": {k: list(v) for k, v in (pref or {}).items()},
            "gap_pair": {k: {"R": list(v)} for k, v in (pair or {}).items()}}


def test_summary_counts_keep_to_rows_away_from_home_outside_the_relatives(rep):
    """The summary counts `p*` against a rival over a setting's rows at `D ≥ 2`, outside the
    worlds of `p*` and its relatives (a lead there is built in, §3.7) and away from both priors'
    homes; against `p_ref`, once per ranking, read off `p_U` in the cones."""
    mm = {"p*": 0.5, "p_J": 1.5, "p_U": 0.2, "p_ref[slowest]": 0.3, "p_ref[fastest]": 0.9}
    rows = [_sum_row("exp_decay/base/D2", "p_LN", mm, gJ=(-1.0, 0.05), pref={"slowest": (0.2, 0.01), "fastest": (-0.4, 0.01)}),
            _sum_row("exp_decay/base/D2", "p*_N/10", mm, gJ=(-3.0, 0.05)),
            _sum_row("exp_decay/base/D1", "p_LN", mm, gJ=(-1.0, 0.05)),
            _sum_row("exp_decay/base/D2", "p_U", {**mm, "p_U": 0.0}, gJ=(0.6, 0.05)),
            _sum_row("hypercone/base/D2", "p_J", {"p*": 0.3, "p_J": 0.0, "p_U": 0.1}, pref={"p_ref": (0.2, 0.01)})]
    c = rep.summary_counts(rows, ("exp_decay/base",), "p_J", {})
    assert c == {"ahead": 1, "tie": 0, "behind": 1}
    assert rep.summary_counts(rows, ("exp_decay/base",), "p_U", {}) == {"ahead": 0, "tie": 0, "behind": 1}
    assert rep.summary_counts(rows, ("exp_decay/base",), "p_ref", {}) == {"ahead": 1, "tie": 0, "behind": 1}
    assert rep.summary_counts(rows, ("hypercone/base",), "p_ref", {}) == {"ahead": 0, "tie": 0, "behind": 1}


def test_a_summary_written_against_another_table_says_so(rep):
    """The summary's prose is Claude's reading of one table; a report built on another table
    (rows, cells or source changed) prints a warning above it, never the prose alone."""
    rows = [{"seed_stream": {"cell": "exp_decay/base/D2", "row": 0}}] * 3
    prov = {"src_hash": "abcdef1234567890"}
    text = "<!-- summary of: rows=3 cells=1 src=abcdef123456 -->\nThe prose."
    assert "written against another table" not in rep.summary_prose(text, rows, prov)
    assert "The prose." in rep.summary_prose(text, rows, prov)
    assert "written against another table" in rep.summary_prose(text, rows[:2], prov)
    assert "written against another table" in rep.summary_prose(text, rows, {"src_hash": "ffffff"})


# --------------------------------------------------------------------------- the summary's mechanisms

def test_face_dimension_counts_the_active_constraints(rep):
    """A state's face dimension is `D` less the number of `Theta`'s constraints it meets: in
    exp-decay's ordered cube the gaps `xi_1, xi_2 − xi_1, …, 1 − xi_D` at zero (a rate at an edge,
    rates coinciding); in a box, the coordinates at a bound. The bulk has dimension `D`, a vertex 0."""
    ed = {"family": "exp_decay", "D": 3, "box_low": [0.0] * 3, "box_high": [1.0] * 3, "ordered": True}
    st = np.array([[0.2, 0.5, 0.8], [0.3, 0.3, 0.7], [0.5, 0.5, 0.5], [1.0, 1.0, 1.0], [0.0, 0.4, 0.9], [0.0, 0.0, 1.0]])
    assert list(rep.face_dimension(ed, st)) == [3, 2, 1, 0, 2, 0]
    cone = {"family": "hypercone", "D": 3, "box_low": [0.0] * 3, "box_high": [50.0, 1.0, 1.0], "ordered": False}
    st = np.array([[25.0, 0.5, 0.5], [25.0, 0.0, 1.0], [0.0, 0.0, 0.0]])
    assert list(rep.face_dimension(cone, st)) == [3, 1, 0]
    m = rep.face_dimension_mass(ed, np.array([[0.2, 0.5, 0.8], [0.5, 0.5, 0.5], [0.4, 0.4, 0.4]]), np.array([2.0, 1.0, 1.0]))
    assert m == pytest.approx([0.0, 0.5, 0.0, 0.5])


def _codim_row(cell, sigma, N, mm, se=0.05):
    D = int(cell.rsplit("D", 1)[1])
    return {"seed_stream": {"cell": cell, "row": 0}, "D": D, "sigma": sigma, "N": N, "nature": "nested:few_rates",
            "mismatch_R": mm, "mismatch_R_mcse": {p: se for p in mm}}


def test_codimension_slopes_recover_a_known_slope(rep):
    """On the few-rates nature a prior's loss is fitted against `ln(1/(σ/√N))` over the exp-decay
    cells at base resolution or finer, the twin and the window's box left out; the slope's error
    comes from the Monte-Carlo errors alone. The heuristic's slopes: `(D−1)/2` for a prior whose
    density stays positive where the rates coincide, `(D−1)(D+2)/4` for Jeffreys."""
    cells = [("exp_decay/N8/D3", 0.1, 8), ("exp_decay/N4/D3", 0.1, 4), ("exp_decay/sigma0.05/D3", 0.05, 1),
             ("exp_decay/N2/D3", 0.1, 2), ("exp_decay/base/D3", 0.1, 1)]
    rows = [_codim_row(c, s, n, {"p_U": 0.3 + 1.0 * log(sqrt(n) / s), "p_J": -1.0 + 2.5 * log(sqrt(n) / s)})
            for c, s, n in cells]
    rows += [_codim_row("exp_decay/sigma0.4/D3", 0.4, 1, {"p_U": 9.0, "p_J": 9.0}),
             _codim_row("exp_decay/matched/D3", 0.1, 1, {"p_U": 9.0, "p_J": 9.0}),
             _codim_row("exp_decay/twin/D3", 0.1, 1, {"p_U": 9.0, "p_J": 9.0})]
    sl = rep.codimension_slopes(rows)
    assert sl[3]["p_U"][0] == pytest.approx(1.0)
    assert sl[3]["p_J"][0] == pytest.approx(2.5)
    x = np.log([sqrt(n) / s for _, s, n in cells])
    assert sl[3]["p_U"][1] == pytest.approx(0.05 / np.sqrt(np.sum((x - x.mean()) ** 2)))
    assert rep.codimension_prediction(4) == (1.5, 4.5)


def _cap_row(cell, nature, R, C, beyond):
    D = int(cell.rsplit("D", 1)[1])
    return {"seed_stream": {"cell": cell, "row": 0}, "D": D, "nature": nature, "R_mean": R, "C_N": C,
            "beyond_cap": beyond}


def test_cap_readings_count_the_labels_away_from_home(rep):
    """How far each prior goes beyond the capacity `C_N`: over rows at `D ≥ 2` outside the worlds
    of `p*` and its relatives and away from the prior's own world, the rows §3.7 labels beyond the
    cap, and the largest `R_N − C_N` with where it falls; per family of cells."""
    rows = [_cap_row("exp_decay/base/D2", "p_U", {"p*": 2.9, "p_J": 3.5, "p_U": 2.0}, 3.0, {"p*": False, "p_J": True}),
            _cap_row("exp_decay/base/D3", "nested:few_rates", {"p*": 3.1, "p_J": 5.0, "p_U": 3.4}, 3.0,
                     {"p*": False, "p_J": True, "p_U": True}),
            _cap_row("exp_decay/base/D2", "p_J", {"p*": 2.5, "p_J": 1.0, "p_U": 2.2}, 3.0, {"p*": False}),
            _cap_row("exp_decay/base/D2", "p*_10N", {"p*": 3.0, "p_J": 9.0, "p_U": 9.0}, 3.0, {"p_J": True, "p_U": True}),
            _cap_row("exp_decay/base/D1", "p_U", {"p*": 3.0, "p_J": 9.0, "p_U": 1.0}, 3.0, {"p_J": True}),
            _cap_row("hypercone/base/D2", "p_U", {"p*": 2.0, "p_J": 2.5, "p_U": 1.0}, 2.1, {"p_J": True})]
    c = rep.cap_readings(rows)
    assert c[("exp-decay", "p_J")]["n"] == 2 and c[("exp-decay", "p_J")]["beyond"] == 2
    assert c[("exp-decay", "p_J")]["largest"] == pytest.approx((2.0, "nested:few_rates", "exp_decay/base", 3))
    assert c[("exp-decay", "p_U")]["n"] == 2 and c[("exp-decay", "p_U")]["beyond"] == 1
    assert c[("exp-decay", "p*")]["n"] == 3 and c[("exp-decay", "p*")]["largest"][0] == pytest.approx(0.1)
    assert c[("cones", "p_J")]["beyond"] == 1
