"""The slow suite in two halves by dimension (PLAN.md of experiment 002, *The run order after a
code change*; MB, 2026-11-30): `pytest -m slow --dims 1-3` before tier 1a, `--dims 4-` before
tier 1b, so a fault at low dimension shows before the hour of `D >= 4` builds. Every slow case
declares the largest model dimension it builds (`@pytest.mark.dim`); under `--dims` one without
is an error, so no case falls out of both halves. Collection only, about 15 s.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from conftest import parse_dims

ROOT = Path(__file__).resolve().parents[1]


def _collect(*args: str) -> tuple[int, list[str]]:
    out = subprocess.run([sys.executable, "-m", "pytest", "-m", "slow", "--collect-only", "-q", "-p", "no:cacheprovider",
                          *args], cwd=ROOT, capture_output=True, text=True)
    return out.returncode, sorted(ln for ln in out.stdout.splitlines() if "::" in ln)


def test_dims_parse():
    assert parse_dims("1-3") == (1, 3) and parse_dims("4-") == (4, None) and parse_dims("4") == (4, 4)


def test_the_slow_cases_split_by_dimension():
    code, every = _collect()
    code_lo, lo = _collect("--dims", "1-3")
    code_hi, hi = _collect("--dims", "4-")
    assert code == code_lo == code_hi == 0
    assert every and not set(lo) & set(hi) and sorted(lo + hi) == every
    t9 = "tests/test_002_references.py::test_t9_am_prior_side_dominance"
    assert f"{t9}[3]" in lo and f"{t9}[4]" in hi
    assert "tests/test_002_scores.py::test_t8_floors_on_every_row[cheap]" in lo
    assert "tests/test_002_scores.py::test_t8_floors_on_every_row[cone]" in hi
    assert "tests/test_002_priors.py::test_t16b_two_sided_bound_at_the_cone_cell" in hi
