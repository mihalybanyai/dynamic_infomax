"""Experiment 002's tier-0 gate: `compare.py` against two runs' tables (PLAN.md, *Cost and run
order*, MB, 2026-11-30).

Tier 0 reruns before the suites as a regression check. A cell's draws are fixed by its seed
stream and the runner's threads, so with unchanged code every row repeats bit for bit, and a
change to a prior moves its scores on the same draws, not by Monte-Carlo noise. These tests pin
what the gate reports and how it exits: 0 clean, 2 a move to read before the suites (beyond the
threshold in Monte-Carlo errors, or a build's convergence flipped), 1 a hard failure (the rows
differ, a certificate failed, a frozen prior or cell moved at all, a `RuntimeWarning`). Seconds;
no cell is computed.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path

import pytest

COMPARE_PY = Path(__file__).resolve().parents[1] / "experiments" / "002-foreign-q-prediction" / "compare.py"


@pytest.fixture(scope="module")
def cmp():
    spec = importlib.util.spec_from_file_location("exp002_compare", COMPARE_PY)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _row(cell, nature, R, se=0.01):
    return {"seed_stream": {"cell": cell, "row": 0}, "nature": nature, "R_mean": dict(R),
            "R_mcse": {p: se for p in R}, "r_mean": None, "r_mcse": None, "C_N": 2.5}


def _run(tmp: Path, name: str, rows: list, builds: dict, warnings: dict | None = None) -> Path:
    d = tmp / name
    (d / "cells").mkdir(parents=True)
    (d / "results_table.json").write_text(json.dumps(rows))
    (d / "provenance.json").write_text(json.dumps({"cells": {c: {"builds": b} for c, b in builds.items()}}))
    for c in builds:
        (d / "cells" / (c.replace("/", "__") + ".json")).write_text(json.dumps({"cell": c, "warnings": (warnings or {}).get(c, [])}))
    return d


ROWS = [_row("hypercone/base/D3", "p_J", {"p*": 1.0, "p_J": 0.0, "p_U": 0.5}),
        _row("hypercone/base/D4", "p*", {"p*": 0.0, "p_J": 0.9, "p_U": 0.4}),
        _row("hypercone/base/D4", "p_U", {"p*": 0.7, "p_J": 0.8, "p_U": 0.0})]
BUILDS = {"hypercone/base/D3": {"p*": {"converged": True, "max_violation": 5e-4, "certificate": {"passed": True}}},
          "hypercone/base/D4": {"p*": {"converged": True, "max_violation": 8e-4, "certificate": {"passed": True}}}}


def _pair(tmp, change=None, builds_change=None, warnings=None):
    new_rows, new_builds = copy.deepcopy(ROWS), copy.deepcopy(BUILDS)
    if change:
        change(new_rows)
    if builds_change:
        builds_change(new_builds)
    return _run(tmp, "old", ROWS, BUILDS), _run(tmp, "new", new_rows, new_builds, warnings)


def test_unchanged_code_is_bit_identical(cmp, tmp_path):
    code, lines = cmp.compare(*_pair(tmp_path))
    assert code == 0 and any("bit-identical" in ln for ln in lines)


def test_a_move_beyond_the_threshold_is_to_be_read(cmp, tmp_path):
    def move(rows):
        rows[1]["R_mean"]["p_J"] += 0.05  # 5 errors, under the moving nature p*
    code, lines = cmp.compare(*_pair(tmp_path, move))
    assert code == 2
    assert any("hypercone/base/D4" in ln and "p_J" in ln and "5.0" in ln for ln in lines)


def test_a_small_move_is_listed_not_flagged(cmp, tmp_path):
    def move(rows):
        rows[1]["R_mean"]["p_J"] += 0.01
    code, lines = cmp.compare(*_pair(tmp_path, move))
    assert code == 0 and any("p_J" in ln and "1 of" in ln for ln in lines)


def test_a_frozen_prior_may_not_move_where_its_nature_does_not(cmp, tmp_path):
    def move(rows):
        rows[2]["R_mean"]["p_J"] += 1e-12  # nature p_U, frozen with p_J
    assert cmp.compare(*_pair(tmp_path, move), frozen_priors=("p_J", "p_U"))[0] == 1
    def move_under_p_star(rows):
        rows[1]["R_mean"]["p_J"] += 1e-12  # nature p*, which moves: allowed
    assert cmp.compare(*_pair(tmp_path / "b", move_under_p_star), frozen_priors=("p_J", "p_U"))[0] == 0


def test_an_identical_cell_may_not_move_at_all(cmp, tmp_path):
    def move(rows):
        rows[0]["C_N"] += 1e-15
    code, lines = cmp.compare(*_pair(tmp_path, move), identical_cells=("hypercone/*/D[123]",))
    assert code == 1 and any("hypercone/base/D3" in ln and "C_N" in ln for ln in lines)


def test_a_failed_certificate_or_a_runtime_warning_fails(cmp, tmp_path):
    def fail(builds):
        builds["hypercone/base/D4"]["p*"]["certificate"]["passed"] = False
    assert cmp.compare(*_pair(tmp_path, builds_change=fail))[0] == 1
    warn = {"hypercone/base/D3": [{"category": "RuntimeWarning", "message": "overflow", "count": 1}]}
    assert cmp.compare(*_pair(tmp_path / "b", warnings=warn))[0] == 1
    cap = {"hypercone/base/D3": [{"category": "UserWarning", "message": "solve_capacity stopped at the round cap", "count": 1}]}
    code, lines = cmp.compare(*_pair(tmp_path / "c", warnings=cap))
    assert code == 0 and any("round cap" in ln for ln in lines)


def test_a_convergence_flip_is_to_be_read(cmp, tmp_path):
    def flip(builds):
        builds["hypercone/base/D4"]["p*"]["converged"] = False
    code, lines = cmp.compare(*_pair(tmp_path, builds_change=flip))
    assert code == 2 and any("converged" in ln and "hypercone/base/D4" in ln for ln in lines)


def test_different_rows_fail(cmp, tmp_path):
    def drop(rows):
        rows.pop()
    assert cmp.compare(*_pair(tmp_path, drop))[0] == 1


def test_build_timings_do_not_count_as_a_move(cmp, tmp_path):
    """A cell declared identical may differ in its build records' wall-clock `seconds`, which no
    rerun repeats, and in whether a build came from the cache, which returns the same build; any
    other field of a build record still counts (2026-11-30)."""
    def timed(rows, secs):
        for r in rows:
            r["builds"] = {"p*": {"seconds": secs, "cache": "hit" if secs > 0.06 else "miss", "converged": True,
                                  "certificate": {"passed": True, "seconds": secs}}}
    old = copy.deepcopy(ROWS)
    timed(old, 0.05)
    new = copy.deepcopy(ROWS)
    timed(new, 0.07)
    o, n = _run(tmp_path, "old", old, BUILDS), _run(tmp_path, "new", new, BUILDS)
    assert cmp.compare(o, n, identical_cells=("hypercone/*",))[0] == 0
    new[0]["builds"]["p*"]["converged"] = False
    n2 = _run(tmp_path, "new2", new, BUILDS)
    assert cmp.compare(o, n2, identical_cells=("hypercone/*",))[0] == 1
