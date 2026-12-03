"""Experiment 002's runner against stored rows: a change to the runner, or to the code it calls,
that moves any number of a cell fails here (PLAN.md, *The runner, the report and their tests*).

Two cheap cells per tier, 100 draws, run through `run.py` itself in a subprocess, so the thread
settings, and with them the last bits of every sum, are the runner's (2 threads). Every field
of every row must equal the stored one exactly; only the build records, which hold timings,
are left out. Tier 0's cells take seconds; tier 1's cast includes `p_lat`, about two minutes
on a cold build cache, so that case is slow, and so is tier 2's (tier 2a: exp-decay `D = 2`
with tier 1's cast and its three `p_ref`s, and a fall-off cell, about two and a half minutes).

The stored rows are regenerated only on purpose, when a change is meant to move the numbers,
as the AtomicPriors fixtures are (PLAN.md, *Caches and reuse*):

    uv run python experiments/002-foreign-q-prediction/run.py --tier T --cells CELLS --S_q 100 --out DIR

and `tests/fixtures/runner002/tierT_rows.json` set to `DIR/results_table.json`'s rows without
their `builds` field.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RUN_PY = ROOT / "experiments" / "002-foreign-q-prediction" / "run.py"
FIXTURES = ROOT / "tests" / "fixtures" / "runner002"
CASES = [
    pytest.param(0, "exp_decay/base/D2,hypercone/nested/D2", id="tier0"),
    pytest.param(1, "exp_decay/base/D1,hypercone/nested/D1", id="tier1", marks=[pytest.mark.slow, pytest.mark.dim(1)]),
    pytest.param(2, "exp_decay/base/D2,hypercone/falloff0.1/D2", id="tier2",
                 marks=[pytest.mark.slow, pytest.mark.dim(2)]),
]


def _strip(rows: list[dict]) -> dict:
    return {(r["seed_stream"]["cell"], r["nature"]): {k: v for k, v in r.items() if k != "builds"} for r in rows}


@pytest.mark.parametrize("tier,cells", CASES)
def test_rows_match_the_stored_rows(tier, cells, tmp_path):
    out = tmp_path / f"tier{tier}"
    subprocess.run([sys.executable, str(RUN_PY), "--tier", str(tier), "--cells", cells, "--S_q", "100",
                    "--workers", "2", "--out", str(out)], check=True, capture_output=True, text=True)
    new = _strip(json.loads((out / "results_table.json").read_text()))
    old = _strip(json.loads((FIXTURES / f"tier{tier}_rows.json").read_text()))
    assert sorted(new) == sorted(old)
    for key in old:
        moved = [f for f in old[key] if old[key][f] != new[key].get(f)]
        assert not moved, f"{key}: fields moved {moved}"
