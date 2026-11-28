"""Experiment 002's runner: cell outputs are reused only under a matching label.

`experiments/002-foreign-q-prediction/PLAN.md`, *Caches and reuse*: every cell file carries a
label saying what produced it, and a run reuses a cell only while the validity fields of its
label (source hash, runner hash, package versions, thread settings, the cell's arguments)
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
    the runner's own hash (the runner fixes the cast, the rows and the models), the git head,
    the versions, the thread settings and the cell's arguments; and it survives JSON."""
    cells = run.tier0_cells()
    lab = labels[cells[0].name]
    assert lab["src_hash"] == source_hash()
    assert lab["runner_hash"] == hashlib.sha256(RUN_PY.read_bytes()).hexdigest()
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


@pytest.mark.parametrize("field", ["src_hash", "runner_hash", "packages", "threads", "args"])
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
