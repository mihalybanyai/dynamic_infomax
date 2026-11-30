"""Experiment 002's runner: cell outputs are reused only under a matching label.

`experiments/002-foreign-q-prediction/PLAN.md`, *Caches and reuse*: every cell file carries a
label saying what produced it, and a run reuses a cell only while the validity fields of its
label (source hash, `cell.py`'s hash, package versions, thread settings, the cell's arguments)
equal the current ones. An unlabelled or stale cell is recomputed, never reused, and never
enters the results table; `--force` recomputes every cell. Recorded peaks, which only order
the schedule, are read from any cell file. No cell is computed here: these tests take seconds.
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import os
import sys
from pathlib import Path

import numba  # noqa: F401  loaded before the runner sets thread variables (restored below)
import numpy as np
import pytest

from infomax import buildcache
from infomax.buildcache import CACHE_ENV, THREAD_VARS, source_hash

RUN_PY = Path(__file__).resolve().parents[1] / "experiments" / "002-foreign-q-prediction" / "run.py"


@pytest.fixture(scope="module")
def run():
    """The runner as a module. Importing it sets the thread variables for its workers; they
    are restored at once, since the build cache's key reads them in this process."""
    saved = {v: os.environ.get(v) for v in (*THREAD_VARS, CACHE_ENV)}
    spec = importlib.util.spec_from_file_location("exp002_run", RUN_PY)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # dataclasses look their module up there
    try:
        spec.loader.exec_module(mod)
    finally:
        for v, val in saved.items():
            if val is None:
                os.environ.pop(v, None)
            else:
                os.environ[v] = val
    return mod


@pytest.fixture(scope="module")
def labels(run):
    """The current label of every tier-0 cell, under the experiment's seed streams."""
    cells = run.tier0_cells()
    seeds = run.cell_seeds(cells)
    code = run.code_label()
    return {c.name: run.cell_label(c, seeds[c.name], run.S_Q, code=code) for c in cells}


def _write(run, cells_dir: Path, cell, label, peak=100.0) -> None:
    res = {"cell": cell.name, "rows": [{"cell": cell.name}], "seconds": 1.0, "build_seconds": 0.5,
           "peak_rss_mb": peak, "pid": 0}
    if label is not None:
        res["label"] = dict(label, created="2026-11-28T00:00:00+01:00", seconds=1.0)
    run.cell_path(cells_dir, cell).write_text(json.dumps(res))


def test_label_contents(run, labels):
    """The label holds PLAN's fields: the package's source hash (`buildcache.source_hash`),
    `cell.py`'s hash (it fixes the model, the cast, the seed split, the scoring and the rows;
    `run.py` only schedules cells and is outside it, MB, 2026-11-30), the git head,
    the versions, the thread settings and the cell's arguments; and it survives JSON."""
    cells = run.tier0_cells()
    lab = labels[cells[0].name]
    assert lab["src_hash"] == source_hash()
    assert lab["cell_hash"] == hashlib.sha256(RUN_PY.with_name("cell.py").read_bytes()).hexdigest()
    assert "runner_hash" not in lab
    assert set(lab["packages"]) == {"numpy", "scipy", "numba"} and all(lab["packages"].values())
    assert set(lab["threads"]) == set(THREAD_VARS) | {"numba"}
    assert {"git_head", "git_dirty"} <= set(lab)
    assert lab["args"]["cell"] == cells[0].name and lab["args"]["S_q"] == run.S_Q
    assert lab["args"]["model"] == run.model_args(cells[0])
    assert lab["args"]["seed"]["entropy"] == run.SEED
    assert run.label_mismatch(json.loads(json.dumps(lab)), lab) == []


def test_labels_differ_across_cells_and_draws(run, labels):
    """Two cells never share a label's arguments (model or seed stream), and the draws count."""
    cells = run.tier0_cells()
    seeds = [labels[c.name]["args"]["seed"]["spawn_key"] for c in cells]
    assert len({json.dumps(s) for s in seeds}) == len(cells)
    lab = labels[cells[0].name]
    other = run.cell_label(cells[0], run.cell_seeds(cells)[cells[0].name], run.S_Q + 1)
    assert run.label_mismatch(other, lab) == ["args"]


def test_unlabelled_cell_is_recomputed(run, labels, tmp_path):
    cell = run.tier0_cells()[0]
    _write(run, tmp_path, cell, None)
    todo, stale = run.plan_cells([cell], tmp_path, labels, force=False)
    assert todo == [cell] and stale == {cell.name: ["label"]}


def test_matching_cell_is_reused(run, labels, tmp_path):
    """A match on the validity fields reuses the cell, whatever its git head, its dirty flag,
    when it was made and how long it took: those help a reader find the code, and the source
    hashes already decide whether the code is the same."""
    cell = run.tier0_cells()[0]
    lab = dict(labels[cell.name], git_head="0" * 40, git_dirty=not labels[cell.name]["git_dirty"])
    _write(run, tmp_path, cell, lab)
    todo, stale = run.plan_cells([cell], tmp_path, labels, force=False)
    assert todo == [] and stale == {}


@pytest.mark.parametrize("field", ["src_hash", "cell_hash", "packages", "threads", "args"])
def test_each_validity_field_invalidates(run, labels, tmp_path, field):
    cell = run.tier0_cells()[0]
    lab = copy.deepcopy(labels[cell.name])
    if isinstance(lab[field], dict):
        key = next(iter(lab[field]))
        lab[field][key] = "changed"
    else:
        lab[field] = "changed"
    _write(run, tmp_path, cell, lab)
    todo, stale = run.plan_cells([cell], tmp_path, labels, force=False)
    assert todo == [cell] and stale == {cell.name: [field]}


def test_missing_cell_is_run_and_force_runs_all(run, labels, tmp_path):
    cells = run.tier0_cells()[:2]
    _write(run, tmp_path, cells[0], labels[cells[0].name])
    todo, stale = run.plan_cells(cells, tmp_path, labels, force=False)
    assert todo == [cells[1]] and stale == {}
    todo, _ = run.plan_cells(cells, tmp_path, labels, force=True)
    assert todo == cells


def test_torn_cell_file_is_recomputed(run, labels, tmp_path):
    cell = run.tier0_cells()[0]
    run.cell_path(tmp_path, cell).write_text('{"cell": ')
    todo, stale = run.plan_cells([cell], tmp_path, labels, force=False)
    assert todo == [cell] and stale == {cell.name: ["unreadable"]}


def test_results_table_takes_valid_cells_only(run, labels, tmp_path):
    """The table is assembled from cells whose labels match, so one run's table never mixes
    code versions, even if the code changed while it ran; the others are named."""
    valid, stale, bare, absent = run.tier0_cells()[:4]
    _write(run, tmp_path, valid, labels[valid.name])
    _write(run, tmp_path, stale, dict(labels[stale.name], src_hash="old"))
    _write(run, tmp_path, bare, None)
    results, excluded = run.collect([valid, stale, bare, absent], tmp_path, labels)
    assert [r["cell"] for r in results] == [valid.name]
    assert excluded == {stale.name: ["src_hash"], bare.name: ["label"], absent.name: ["missing"]}


def test_peaks_read_from_any_label(run, labels, tmp_path):
    """A peak only orders and admits cells, so the scheduler reads it from stale and
    unlabelled cells too (PLAN, *Caches and reuse*, recorded peaks)."""
    a, b = run.tier0_cells()[:2]
    cells_dir = tmp_path / "old_run" / "cells"
    cells_dir.mkdir(parents=True)
    _write(run, cells_dir, a, None, peak=300.0)
    _write(run, cells_dir, b, dict(labels[b.name], src_hash="old"), peak=200.0)
    assert run.known_peaks(tmp_path) == {a.name: 300.0, b.name: 200.0}


def test_seed_streams_fixed(run):
    """Each cell's stream is the experiment seed's child at the cell's place in the fixed
    order, whichever cells a run chooses."""
    cells = run.tier0_cells()
    seeds = run.cell_seeds(cells)
    ref = np.random.SeedSequence(run.SEED).spawn(len(cells))
    for c, s in zip(cells, ref):
        assert seeds[c.name].spawn_key == s.spawn_key and seeds[c.name].entropy == run.SEED


class _Built:
    """A stand-in for a solver's result."""

    def __init__(self, **kw):
        self.__dict__.update(kw)


def test_build_record_keeps_convergence_and_cache_use(run, monkeypatch, tmp_path):
    """Every build of a cell is recorded (spec §6.1): its seconds, whether it came from the
    build cache, and for a solver's result whether it converged and how far it ended from
    the equalizer. Workers silence warnings, so this record is how an unconverged build
    reaches the table."""
    monkeypatch.setattr(buildcache, "EVENTS", [])
    monkeypatch.setenv(CACHE_ENV, str(tmp_path))
    builds: dict = {}
    res = run.record_build(builds, "p*_10N", lambda: _Built(converged=False, max_violation=0.0156, method="candidates",
                                                             rounds=0, prior="P"))
    assert res.prior == "P"
    rec = builds["p*_10N"]
    assert rec["converged"] is False and rec["max_violation"] == pytest.approx(0.0156)
    assert rec["method"] == "candidates" and rec["cache"] == "not cached" and rec["seconds"] >= 0

    def from_cache():
        buildcache.EVENTS.append({"kind": "pstar", "digest": "d", "hit": True, "seconds": 0.0})
        return _Built(converged=True, max_violation=0.0)

    run.record_build(builds, "p*", from_cache)
    assert builds["p*"]["cache"] == "hit" and builds["p*"]["converged"] is True
    run.record_build(builds, "p_U", lambda: object())
    assert set(builds["p_U"]) == {"seconds", "cache"}
    monkeypatch.setenv(CACHE_ENV, "")
    run.record_build(builds, "p_J", lambda: object())
    assert builds["p_J"]["cache"] == "off"


def test_build_cache_is_on_by_default(run):
    """The runner turns the build cache on, at `.cache/builds`, unless told otherwise; a hit is
    bit-identical to a fresh build (DD-B1), so the cell's label does not depend on it."""
    assert run.DEFAULT_BUILD_CACHE.endswith(os.path.join(".cache", "builds"))
    assert "build_cache" not in run.LABEL_VALIDITY


# --------------------------------------------------------------------------- tier 1 (PLAN.md)

def test_tier1_cells(run):
    """Tier 1 runs tier 0's 12 cells, the twins of both families' base cells at `D = 1`–4
    (`N = 4`), and the curvature cells (κ = ½, ¼ at `D = 2`–4): 26 cells, none twice."""
    names = [c.name for c in run.tier_cells(1)]
    assert len(names) == len(set(names)) == 26
    assert set(c.name for c in run.tier_cells(0)) <= set(names)
    for fam in ("exp_decay", "hypercone"):
        assert {f"{fam}/twin/D{D}" for D in (1, 2, 3, 4)} <= set(names)
    curv = sorted(n for n in names if "/curv" in n)
    assert curv == sorted(f"hypercone/curv{k}/D{D}" for k in ("0.5", "0.25") for D in (2, 3, 4))


def test_tier1_parts_split_it_by_dimension(run):
    """Tier 1 runs in two parts, each a night's run beside the suites (MB, 2026-11-30): 1a the
    cells at `D <= 3`, 1b those at `D = 4`. Together they are tier 1's cells, each once, in
    tier 1's order."""
    whole = [c.name for c in run.tier_cells(1)]
    a = [c.name for c in run.tier_cells(1, "1a")]
    b = [c.name for c in run.tier_cells(1, "1b")]
    assert not set(a) & set(b) and sorted(a + b) == sorted(whole)
    assert a == [n for n in whole if n in set(a)] and b == [n for n in whole if n in set(b)]
    assert all(c.D <= 3 for c in run.tier_cells(1, "1a")) and all(c.D == 4 for c in run.tier_cells(1, "1b"))
    assert (len(a), len(b)) == (19, 7)
    assert run.parse_tier("1a") == (1, "1a") and run.parse_tier("1b") == (1, "1b")
    assert run.parse_tier("0") == (0, None) and run.parse_tier("1") == (1, None)


def test_a_part_is_tier1_in_its_labels_and_streams(run):
    """A part is tier 1 restricted, not a tier of its own: its cells carry tier 1's label and
    seed streams, so either part's cells serve the other and a tier-1 run (PLAN.md, *Caches and
    reuse*), and no finished draw moves."""
    seeds = run.cell_seeds(run.all_cells())
    tier, part = run.parse_tier("1b")
    cell = run.tier_cells(tier, part)[0]
    assert run.cell_label(cell, seeds[cell.name], run.S_Q, tier=tier) == run.cell_label(cell, seeds[cell.name], run.S_Q, tier=1)


def test_a_parts_table_takes_every_matching_cell_of_the_tier(run, tmp_path):
    """After 1a and then 1b into one directory the table is tier 1's whole table. A cell of the
    other part not yet run (or run on other code) is pending, not a failure; a chosen cell left
    out is a failure, as before."""
    seeds = run.cell_seeds(run.all_cells())
    code = run.code_label()
    table = run.tier_cells(1)
    labels = {c.name: run.cell_label(c, seeds[c.name], run.S_Q, tier=1, code=code) for c in table}
    a, b = run.tier_cells(1, "1a"), run.tier_cells(1, "1b")
    for c in a[:-1] + b[:-1]:  # one cell of each part missing
        _write(run, tmp_path, c, labels[c.name])
    results, excluded, pending = run.assemble(table, b, tmp_path, labels)
    assert [r["cell"] for r in results] == [c.name for c in table if c not in (a[-1], b[-1])]
    assert excluded == {b[-1].name: ["missing"]} and pending == {a[-1].name: ["missing"]}


def test_tier0_streams_survive_into_tier1(run):
    """Tier 0's cells come first in the enumeration, so they keep the streams tier 0 used;
    tier 1's own cells follow, each with a stream of its own."""
    seeds = run.cell_seeds(run.all_cells())
    ref = np.random.SeedSequence(run.SEED).spawn(12)
    for c, s in zip(run.tier0_cells(), ref):
        assert seeds[c.name].spawn_key == s.spawn_key
    keys = [seeds[c.name].spawn_key for c in run.all_cells()]
    assert len(set(keys)) == len(keys)


def test_twins_share_the_effective_noise(run):
    """A twin keeps its base cell's `σ/√N` at `N = 4`, so `R_N` and `p*` are the same there
    (spec §2.1) and `r_N` differs (§5.4)."""
    for fam in ("exp_decay", "hypercone"):
        base, twin = run.model_args(run.Cell(fam, "base", 3)), run.model_args(run.Cell(fam, "twin", 3))
        assert twin["N"] == 4 and twin["sigma"] / 2 == pytest.approx(base["sigma"] / 1)
        assert {k: v for k, v in twin.items() if k not in ("sigma", "N")} == \
            {k: v for k, v in base.items() if k not in ("sigma", "N")}


def test_curvature_cells_follow_5_4(run):
    """Spec §5.4: `σ = 0.1`, `W = 5`, `φ = 0.05`, `N = 1`, curvature κ, `2 ≤ D ≤ 4`."""
    a = run.model_args(run.Cell("hypercone", "curv0.25", 3))
    assert a == {"family": "hypercone", "D": 3, "m": 26, "sigma": 0.1, "N": 1, "W": 5.0, "falloff": 0.05,
                 "curvature": 0.25}


def test_the_tier_is_in_the_label(run, labels):
    """A tier-0 cell file never stands for a tier-1 cell of the same name: the casts differ."""
    cell = run.tier0_cells()[0]
    seed = run.cell_seeds(run.all_cells())[cell.name]
    t0 = run.cell_label(cell, seed, run.S_Q, tier=0)
    t1 = run.cell_label(cell, seed, run.S_Q, tier=1)
    assert t0["args"]["tier"] == 0 and t1["args"]["tier"] == 1
    assert run.label_mismatch(t0, t1) == ["args"]


def test_cast_order(run):
    """Tier 1's cast keeps tier 0's priors first, in tier 0's order, so their own-world rows
    come first in `cell_rows`; the budget-conscious priors follow; `p_LN` and `p_LN^*` in
    exp-decay only."""
    assert run.cast_names(0, "exp_decay") == ["p*", "p_J", "p_U", "p_LN"]
    assert run.cast_names(0, "hypercone") == ["p*", "p_J", "p_U"]
    assert run.cast_names(1, "exp_decay") == ["p*", "p_J", "p_U", "p_LN", "p_lat", "p_proj", "p*_N/10", "p*_10N",
                                              "p_LN^*"]
    assert run.cast_names(1, "hypercone") == ["p*", "p_J", "p_U", "p_lat", "p_proj", "p*_N/10", "p*_10N"]


def test_peaks_are_read_per_tier(run, labels, tmp_path):
    """A tier-1 cell builds and scores more than the tier-0 cell of the same name, so the
    scheduler reads its expected peak from tier-1 runs only; an unlabelled file counts as
    tier 0."""
    a = run.tier0_cells()[0]
    d0, d1 = tmp_path / "t0" / "cells", tmp_path / "t1" / "cells"
    d0.mkdir(parents=True)
    d1.mkdir(parents=True)
    _write(run, d0, a, None, peak=300.0)
    lab1 = copy.deepcopy(labels[a.name])
    lab1["args"]["tier"] = 1
    _write(run, d1, a, lab1, peak=900.0)
    assert run.known_peaks(tmp_path, tier=0) == {a.name: 300.0}
    assert run.known_peaks(tmp_path, tier=1) == {a.name: 900.0}


def test_a_failing_cell_is_recorded_not_fatal(run):
    """A cell that raises is recorded with its error and the run goes on; the table then lacks
    it, and the run exits with status 1 (`collect`). One cell must not cost a long run the
    cells after it (the curvature cell's interior row, tier 1's smoke test, 2026-11-29)."""
    from concurrent.futures import Future

    ok, bad = Future(), Future()
    ok.set_result({"cell": "a"})
    bad.set_exception(ValueError("no interior nature with curvature on"))
    assert run.cell_result(ok) == ({"cell": "a"}, None)
    res, failure = run.cell_result(bad)
    assert res is None and failure.startswith("ValueError: no interior nature")


def test_curvature_cells_drop_the_interior_row(run):
    """Spec §5.4 (MB, 2026-11-29): the smooth-interior stress nature runs only with the
    curvature knob off, since its floor under the warp is not computed; the vertex nature only
    with it on. The base cones keep the interior row; tier 0's cells are unchanged."""
    from infomax.models import build_model
    from infomax.qfamily import cell_rows

    cast = {"p*": object(), "p_J": object()}
    curv = build_model("hypercone", 2, m=26, sigma=0.1, N=1, W=5.0, falloff=0.05, curvature=0.5)
    base = build_model("hypercone", 2, m=26, sigma=1.0, N=1, W=50.0)
    assert ("stress", "vertex") in cell_rows(curv, cast) and ("stress", "interior") not in cell_rows(curv, cast)
    assert ("stress", "interior") in cell_rows(base, cast) and ("stress", "vertex") not in cell_rows(base, cast)


def test_a_cell_records_its_warnings(run):
    """IR-3: a worker records the warnings a cell raises instead of discarding them, each
    distinct message once with its category and count."""
    import warnings

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        for _ in range(3):
            warnings.warn("solve stopped at the round cap", UserWarning)
        warnings.warn("overflow in exp", RuntimeWarning)
    assert run.warning_records(caught) == [
        {"category": "UserWarning", "message": "solve stopped at the round cap", "count": 3},
        {"category": "RuntimeWarning", "message": "overflow in exp", "count": 1}]


# --------------------------------------------------------------------------- the priors themselves

def test_a_cells_priors_are_saved_as_built(run, tmp_path):
    """Spec §6.1, `priors/<cell>.npz` (MB, 2026-11-30): a discrete prior's atoms and weights as
    built; a continuous prior's `PRIOR_DRAWS` draws, inside `Theta`, from the cell's fourth child
    stream, which leaves the cast, gap and row streams as they were; the cell's model and label
    beside them."""
    from infomax.models import build_model
    from infomax.pref import build_uniform
    from infomax.priors002 import DiscretePrior

    model = build_model("exp_decay", 2, m=26, sigma=0.1, N=1)
    atoms = np.array([[0.1, 0.4], [0.3, 0.9], [0.5, 0.6]])
    cast = {"p*": DiscretePrior("p*", atoms, np.array([0.5, 0.3, 0.2])), "p_U": build_uniform(model)}
    seed = np.random.SeedSequence(run.SEED, spawn_key=(5,))
    path = tmp_path / "exp_decay__base__D2.npz"
    run.save_priors(path, "exp_decay/base/D2", model, cast, seed, {"git_head": "abc"})
    meta, priors = run.load_priors(path)
    assert meta["cell"] == "exp_decay/base/D2" and meta["family"] == "exp_decay" and meta["D"] == 2
    assert meta["sigma_eff"] == pytest.approx(0.1) and meta["label"] == {"git_head": "abc"}
    st, w, kind = priors["p*"]
    assert kind == "atoms" and np.array_equal(st, atoms) and np.allclose(w, [0.5, 0.3, 0.2])
    st, w, kind = priors["p_U"]
    assert kind == "draws" and st.shape == (run.PRIOR_DRAWS, 2) and np.allclose(w, 1.0 / run.PRIOR_DRAWS)
    assert np.all(model.box.contains(st))
    again = build_uniform(model).sample(run.PRIOR_DRAWS, np.random.default_rng(seed.spawn(4)[3]))
    assert np.array_equal(st, again)
    fresh = np.random.SeedSequence(run.SEED, spawn_key=(5,))
    assert [s.spawn_key for s in fresh.spawn(3)] == [(5, 0), (5, 1), (5, 2)]


def test_priors_only_is_an_option(run):
    """`--priors-only` builds and saves a tier's casts without scoring them, so the priors of a
    finished table can be saved after the fact (spec §6.1)."""
    assert "--priors-only" in RUN_PY.read_text()
