"""Experiment 002's tier-0 gate: one run's table against an earlier run's (PLAN.md, *Cost and run
order*, MB, 2026-11-30).

Tier 0 reruns first after a code change, before the suites, as a regression check. A cell's
draws are fixed by its seed stream and the runner's thread settings, so on unchanged code every
row repeats bit for bit, and a change to a prior moves its scores on the same draws: a move is
the prior's, not Monte-Carlo noise. A move is still measured in the row's Monte-Carlo errors,
the scale on which the report reads a gap.

Reported, and the exit status:

- 1, a hard failure: the two tables' rows differ; a build's certificate failed; a cell recorded
  a `RuntimeWarning` (or a subclass, such as scipy's `LinAlgWarning`; IR-3); a prior declared
  frozen (`--frozen`) moved in a row whose nature is not a moving prior; a cell declared
  identical (`--identical-cells`, shell patterns) moved in any field, the build records'
  wall-clock seconds and cache use aside;
- 2, to be read before the suites run: a score that moved by more than `--threshold` errors, or
  a build whose convergence flipped;
- 0 otherwise. Every run lists, per score and prior, how many rows moved and by how much, the
  number of rows that are bit-identical, and the other warnings (the round cap's among them).

Usage:
    uv run python experiments/002-foreign-q-prediction/compare.py OLD_DIR NEW_DIR [--threshold 3]
        [--frozen p_J,p_U,p_LN] [--identical-cells 'hypercone/*/D[123]']
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import sys
from pathlib import Path

SCORES: tuple[tuple[str, str, str], ...] = (("R_N", "R_mean", "R_mcse"), ("r_N", "r_mean", "r_mcse"))
HARD_WARNINGS: frozenset[str] = frozenset({"RuntimeWarning", "LinAlgWarning"})
"""Categories that fail the gate: numpy's and scipy's numerical warnings (IR-3)."""


TIMINGS: frozenset[str] = frozenset({"seconds", "cache"})
"""Fields of a row's build records that say how the run went, not what it computed: the
wall-clock seconds, which no rerun repeats, and whether a build came from the build cache,
whose hit is the build a fresh one returns, bit for bit (docs DD-B1). A cell declared identical
may differ in them (2026-11-30)."""


def _untimed(v):
    """`v` without the fields of `TIMINGS`, at any depth."""
    if isinstance(v, dict):
        return {k: _untimed(x) for k, x in v.items() if k not in TIMINGS}
    if isinstance(v, list):
        return [_untimed(x) for x in v]
    return v


def _load(d: Path) -> tuple[dict, dict, dict]:
    rows = json.loads((d / "results_table.json").read_text())
    prov = json.loads((d / "provenance.json").read_text())
    warns = {}
    for p in sorted((d / "cells").glob("*.json")):
        cell = json.loads(p.read_text())
        warns[cell["cell"]] = cell.get("warnings") or []
    keyed = {(r["seed_stream"]["cell"], r["seed_stream"]["row"], r["nature"]): r for r in rows}
    return keyed, prov, warns


def compare(old_dir: Path | str, new_dir: Path | str, *, threshold: float = 3.0,
            frozen_priors: tuple[str, ...] = (), identical_cells: tuple[str, ...] = ()) -> tuple[int, list[str]]:
    """The gate's exit status and its report, one line per finding (module docstring)."""
    old, old_prov, _ = _load(Path(old_dir))
    new, new_prov, new_warns = _load(Path(new_dir))
    hard, read, info = [], [], []
    if set(old) != set(new):
        hard.append(f"the rows differ: {len(set(old) - set(new))} only in the old run, {len(set(new) - set(old))} only in the new")
    common = sorted(set(old) & set(new))
    same = sum(old[k] == new[k] for k in common)
    same_untimed = sum(_untimed(old[k]) == _untimed(new[k]) for k in common)
    stats: dict = {}
    for k in common:
        a, b = old[k], new[k]
        cell, _, nature = k
        if any(fnmatch.fnmatch(cell, pat) for pat in identical_cells):
            moved = sorted(f for f in set(a) | set(b)
                           if (_untimed(a.get(f)) != _untimed(b.get(f)) if f == "builds" else a.get(f) != b.get(f)))
            if moved:
                hard.append(f"{cell}, nature {nature}: moved in a cell declared identical: {', '.join(moved)}")
        moving_nature = nature in (b.get("R_mean") or {}) and nature not in frozen_priors
        for score, mean, se in SCORES:
            ma, mb, sb = a.get(mean) or {}, b.get(mean) or {}, b.get(se) or {}
            for p in sorted(set(ma) & set(mb)):
                st = stats.setdefault((score, p), {"moved": 0, "rows": 0, "z": 0.0, "abs": 0.0})
                st["rows"] += 1
                d = mb[p] - ma[p]
                if d == 0:
                    continue
                st["moved"] += 1
                st["abs"] = max(st["abs"], abs(d))
                if p in frozen_priors and not moving_nature:
                    hard.append(f"{cell}, nature {nature}: the frozen prior {p}'s {score} moved by {d:+.3g}")
                e = float(sb.get(p) or 0.0)
                if e > 0:
                    z = abs(d) / e
                    st["z"] = max(st["z"], z)
                    if z > threshold:
                        read.append(f"{cell}, nature {nature}: {p}'s {score} moved by {d:+.3g} ({z:.1f} errors)")
                else:  # a score without an error (a prior at home): any move is read
                    read.append(f"{cell}, nature {nature}: {p}'s {score} moved by {d:+.3g}, where it has no error")
    for cell, rec in sorted((new_prov.get("cells") or {}).items()):
        olds = ((old_prov.get("cells") or {}).get(cell) or {}).get("builds") or {}
        for p, b in sorted((rec.get("builds") or {}).items()):
            cert = b.get("certificate")
            if cert is not None and not cert.get("passed"):
                hard.append(f"{cell}: {p}'s certificate failed ({cert})")
            ob = olds.get(p) or {}
            if "converged" in b and "converged" in ob and b["converged"] != ob["converged"]:
                read.append(f"{cell}: {p} converged {ob['converged']} -> {b['converged']} "
                            f"(violation {ob.get('max_violation', 0):.3g} -> {b.get('max_violation', 0):.3g})")
    for cell, ws in sorted(new_warns.items()):
        for w in ws:
            line = f"{cell}: {w['category']} x{w.get('count', 1)}: {w['message'][:140]}"
            (hard if w["category"] in HARD_WARNINGS else info).append(line)
    whole = len(common) == len(old) == len(new)
    info.insert(0, "every row bit-identical" if same == len(common) and whole
                else (f"every row bit-identical apart from its build records' timings and cache use ({same} bit-identical "
                      "as written)") if same_untimed == len(common) and whole
                else f"{same} of {len(common)} common rows bit-identical, {same_untimed} apart from timings and cache use")
    for (score, p), st in sorted(stats.items()):
        if st["moved"]:
            info.append(f"{score} {p}: moved in {st['moved']} of {st['rows']} rows, at most {st['z']:.1f} errors ({st['abs']:.3g})")
    code = 1 if hard else (2 if read else 0)
    lines = [f"tier-0 gate: {('FAIL' if code == 1 else 'READ BEFORE THE SUITES' if code == 2 else 'clean')}"]
    lines += [f"  HARD: {x}" for x in hard] + [f"  READ: {x}" for x in read] + [f"  {x}" for x in info]
    return code, lines


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("old", help="the earlier run's output directory (the last accepted tier 0)")
    ap.add_argument("new", help="this run's output directory")
    ap.add_argument("--threshold", type=float, default=3.0, help="a move beyond this many errors is read")
    ap.add_argument("--frozen", default="", help="comma-separated priors the change cannot move")
    ap.add_argument("--identical-cells", default="", help="comma-separated cell patterns the change cannot move")
    args = ap.parse_args()
    code, lines = compare(args.old, args.new, threshold=args.threshold,
                          frozen_priors=tuple(p for p in args.frozen.split(",") if p),
                          identical_cells=tuple(p for p in args.identical_cells.split(",") if p))
    print("\n".join(lines))
    sys.exit(code)


if __name__ == "__main__":
    main()
