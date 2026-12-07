"""Experiment 002 runner: spec 002 (`specs/002-foreign-q-prediction.md`) §5.4 and §6, in the
priority tiers of `PLAN.md`. Tiers 0, 1 and 2 (`--tier`), tier 1 also in two parts, 1a and
1b, and tier 2 in parts by content: 2a, then 2b in two, 2b-coarse and 2b-fine.

Tier 1 runs tier 0's cells and adds the twins of both families' base cells at `N = 4` (the
same `σ/√N`) and the curvature cells (κ = ½, ¼ at `D = 2`–4, spec §5.4). Its cast adds
`p_lat`, `p_proj`, `p*_{N/10}`, `p*_{10N}` and, in exp-decay, `p_LN^*`; it scores `r_N` as
well as `R_N`, with §3.3's split. Tier 0's cells come first in the enumeration of seed
streams, so they keep the draws tier 0 ran with. Tier 1 also runs in two parts by dimension,
each a night's run beside the suites (MB, 2026-11-30): `--tier 1a` the cells at `D <= 3`,
`--tier 1b` those at `D = 4`. A part is tier 1 restricted, with tier 1's cast, scores, labels
and seed streams, and writes to tier 1's directory: its table is every tier-1 cell there whose
label matches, so 1a and then 1b give tier 1's whole table, and a cell of the other part not
yet run is listed as pending, not as a failure.

Tier 2 asks whether the verdict survives the knobs, and adds `p_ref` (PLAN.md). It runs in
parts by content, each saying something new (MB, 2026-11-30); a part's new cells form a block
of their own in the enumeration of seed streams, after the earlier tiers' and parts', so a
later part moves no finished draw. 2a is budget against ordering (spec §3.5): tier 1's cells
rerun with `p_ref` added where it is new (`cell.cell_cast_names`), and the square cone at
fall-off `phi = 0.1`, `D = 2`-4, with tier 0's cast. `p_ref`'s own worlds come after tier 1's
rows, so tier 1's priors score tier 1's rows as in tier 1, bit for bit.

Tier 0 is §3.7's verdict on `R_N`. Its cast is `p*`, `p_J`, `p_U` and, in exp-decay, `p_LN`.
Its cells are the base cells of both families (exp-decay at `sigma = 0.1`, `N = 1`, the whole
manifold; the hypercone at `sigma = 1`, `N = 1`, `W = 50`, taper on, `phi = 1`, `kappa = 1`) and
the submodel agents of the `D_max = 26` cone at fall-off 0.5, which see the nested natures,
each at `D = 1`-4. Every row of a cell (`qfamily.cell_rows`) is scored on `R_N` alone, and §3.3's
split is skipped: it decomposes the mismatch of `r_N`, which tier 0 does not score (MB,
2026-11-28).

Cells run in worker processes, a fresh one per cell, scheduled under a memory budget (largest
expected peak first, each started when it fits; expected peaks come from earlier runs' records
under `output/`; a cell unmeasured in its tier expects twice its own peak in the tier before,
see `expected_peaks`), each with a fixed
number of numba and BLAS threads
(`--threads`, recorded), so that the workers share the cores and the summation order does not
change with the number of workers. Each worker builds its own cast; no prior crosses a process
boundary. Determinism: the experiment seed `20260601` is split into one child stream per
cell, in the fixed order of `tier0_cells`; what a cell does with its stream is in `cell.py`.

This file chooses the cells, schedules them, reuses and collects them. What a cell computes,
given the cell, its stream, its draws and its tier (the model, the cast, the seed split, the
scoring, the rows and the saved priors), is in `cell.py`, whose hash the label carries
(MB, 2026-11-30).

Output, under `--out` (default `experiments/002-foreign-q-prediction/output/tier0`):
`cells/<cell>.json`, written as each cell finishes; `results_table.json`, one row per cell and
nature with §6.3's fields for tier 0 (fields needing later tiers or extra computation are
null: the `r_N` scores, `mean_shift` and `spread_mismatch`, `covered_J`, `mass_bound_gap`,
`joint_width2`, the failure-map fields and the prior side other than `I_pstar`);
`provenance.json`; `priors/<cell>.npz`, each cell's cast as built (spec §6.1): a discrete
prior's atoms and weights, `PRIOR_DRAWS` draws of a continuous one from the cell's fourth child
stream, and the cell's model and label. `--priors-only` builds and saves a tier's casts without
scoring them, so that a finished table's priors can be saved after the fact; it writes nothing
else.

Reuse (`PLAN.md`, *Caches and reuse*). Each cell file carries a label: the package's source
hash, `cell.py`'s hash, the git head, the versions, the thread settings, the cell's arguments
(model, draws, seed stream), when it was made and how long it took. A run reuses a cell only
when the label's validity fields (`LABEL_VALIDITY`) equal the current ones, so a resumed run
skips the cells an interruption left finished, and recomputes every cell after any edit to
`src/infomax/` or to `cell.py`, and after none to this file. An unlabelled, stale or unreadable cell is recomputed and
overwritten; `--force` recomputes every cell, and no flag reuses a stale one. The table takes
only cells whose labels match the run's, and the run exits with status 1 if any chosen cell
is left out. Recorded peaks, which only order the schedule, are read from any cell file.

Usage:
    uv run python experiments/002-foreign-q-prediction/run.py [--workers 0] [--mem-gb 0] [--S_q 500]
        [--threads 2] [--tier 0|1|1a|1b|2|2a] [--cells exp_decay/base/D2,hypercone/base/D4] [--out DIR] [--force]
        [--priors-only]
"""
from __future__ import annotations

import os
import sys

# Thread counts must be set before numpy and numba load, in this process and so in the
# spawned workers, which inherit the environment.


def _argv_int(argv: list[str], flag: str, default: int) -> int:
    for i, a in enumerate(argv):
        if a.startswith(flag + "="):
            return int(a.split("=", 1)[1])
        if a == flag and i + 1 < len(argv):
            return int(argv[i + 1])
    return default


THREADS_DEFAULT = 2
"""Threads per worker, fixed whatever the number of workers. Parallel sums (numba's `prange`,
BLAS) add in an order that depends on the thread count, and a change from 8 to 4 threads
moved `C_N` by 4.5e-11 and the gaps to Jeffreys by up to 7.7e-4 relative (2026-11-26). With
the count fixed and recorded, results do not depend on how the cells are scheduled."""
_WORKERS = _argv_int(sys.argv[1:], "--workers", 0)  # 0: cores divided by threads
_THREADS = _argv_int(sys.argv[1:], "--threads", THREADS_DEFAULT)
for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMBA_NUM_THREADS"):
    os.environ[_var] = str(_THREADS)

DEFAULT_BUILD_CACHE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                                   ".cache", "builds")
"""The build cache (`infomax.buildcache`, docs DD-B1) the workers share, unless
`INFOMAX_BUILD_CACHE` says otherwise or `--no-build-cache` turns it off. A hit is the build a
fresh one would return, bit for bit, so no cell's result depends on it."""
if "--no-build-cache" in sys.argv[1:]:
    os.environ["INFOMAX_BUILD_CACHE"] = ""
else:
    os.environ.setdefault("INFOMAX_BUILD_CACHE", DEFAULT_BUILD_CACHE)

import argparse  # noqa: E402
import json  # noqa: E402
import platform  # noqa: E402
import time  # noqa: E402
from concurrent.futures import ProcessPoolExecutor  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

if str(Path(__file__).resolve().parent) not in sys.path:  # cell.py sits beside this file, also when loaded by path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from cell import (  # noqa: E402, F401  the cell's computation (cell.py), re-exported for the tests
    EXP_DECAY_ONLY, PRIOR_DRAWS, RESULT_BUILDS, TIER0_CAST, TIER1_ADDED, Cell, _cast, _git, _models, _packages, _pairs,
    _run_cell, cast_names, cell_cast_names, cell_label, code_label, load_priors, model_args, ordered_rows,
    pref_deltas, priors_cell, priors_path, record_build, run_cell, save_priors, warning_records,
)

RUNNER = Path(__file__).resolve()
ROOT = RUNNER.parents[2]
SEED = 20260601
"""The experiment seed (spec §5.4)."""
S_Q = 500
"""Draws per cell and nature (spec §5.4); raised to 2000 where a gap's sign is unresolved, in
a later tier."""
D_TIER0 = (1, 2, 3, 4)
CURVATURES = (0.5, 0.25)
"""Tier 1's curvature cells: κ = ½ (a 45° vertex) and ¼ (22.5°), spec §5.4."""
D_CURVATURE = (2, 3, 4)


def tier0_cells() -> list[Cell]:
    """Tier 0's cells in their fixed (lexicographic) order, which fixes their seed streams."""
    cells = [Cell("exp_decay", "base", D) for D in D_TIER0]
    cells += [Cell("hypercone", "base", D) for D in D_TIER0]
    cells += [Cell("hypercone", "nested", D) for D in D_TIER0]
    return sorted(cells, key=lambda c: (c.family, c.variant, c.D))


def tier1_only_cells() -> list[Cell]:
    """The cells tier 1 adds (PLAN.md): the twins of both families' base cells at `N = 4`,
    which keep `σ/√N` so that `r_N` differs from `R_N`'s budget, and the curvature cells for
    the vertex nature; in lexicographic order."""
    cells = [Cell(f, "twin", D) for f in ("exp_decay", "hypercone") for D in D_TIER0]
    cells += [Cell("hypercone", f"curv{k}", D) for k in CURVATURES for D in D_CURVATURE]
    return sorted(cells, key=lambda c: (c.family, c.variant, c.D))


FALLOFF_2A = (0.1,)
"""Tier 2a's fall-off cells: the square cone's base cell at `phi = 0.1`, where the
cross-section is jointly irrelevant (spec §3.5, §5.4)."""
D_FALLOFF = (2, 3, 4)
"""At `D = 1` the cone has no cross-section, and a fall-off cell would be the base cell."""


def tier2a_only_cells() -> list[Cell]:
    """The cells tier 2a adds (PLAN.md): the fall-off cells, in lexicographic order."""
    cells = [Cell("hypercone", f"falloff{phi:g}", D) for phi in FALLOFF_2A for D in D_FALLOFF]
    return sorted(cells, key=lambda c: (c.family, c.variant, c.D))


SIGMAS_2B: dict[str, tuple[float, ...]] = {"exp_decay": (0.05, 0.2, 0.4), "hypercone": (0.5, 2.0, 4.0)}
"""Tier 2b's noise cells at `N = 1` (spec §5.4), the base `σ` (0.1, 1) left out."""
NS_2B: tuple[int, ...] = (2, 4, 8)
"""Tier 2b's budget cells at the family's base `σ` (spec §5.4)."""
TAPERS_2B: tuple[float, ...] = (0.5, 0.0)
"""The cone's taper at onset and off (the constant cross-section), spec §5.4."""
FALLOFF_2B: tuple[float, ...] = (0.5,)
"""The square cone at fall-off ½ (MB, 2026-12-04): with 2a's 0.1, the knob's values of §5.4."""
NESTED_FALLOFF_2B: tuple[float, ...] = (0.1,)
"""The nested natures' `D_max` cone at fall-off 0.1; tier 0's nested cells are at ½."""


def tier2b_only_cells() -> list[Cell]:
    """The cells tier 2b adds (PLAN.md, *Tier 2 in parts*): the one-knob cells of spec §5.4,
    each its family's base cell with one knob moved, in lexicographic order. Taper and fall-off
    from `D = 2`, where the cone has a cross-section."""
    cells = [Cell(f, f"sigma{s:g}", D) for f, ss in SIGMAS_2B.items() for s in ss for D in D_TIER0]
    cells += [Cell(f, f"N{n}", D) for f in ("exp_decay", "hypercone") for n in NS_2B for D in D_TIER0]
    cells += [Cell("exp_decay", "matched", D) for D in D_TIER0]
    cells += [Cell("hypercone", f"taper{t:g}", D) for t in TAPERS_2B for D in D_FALLOFF]
    cells += [Cell("hypercone", f"falloff{phi:g}", D) for phi in FALLOFF_2B for D in D_FALLOFF]
    cells += [Cell("hypercone", f"nested_falloff{phi:g}", D) for phi in NESTED_FALLOFF_2B for D in D_TIER0]
    return sorted(cells, key=lambda c: (c.family, c.variant, c.D))


def _below_base_resolution(c: Cell) -> bool:
    """Whether a cell's `σ/√N` is below its family's base cell's: 2b's fine part."""
    a, b = model_args(c), model_args(Cell(c.family, "base", c.D))
    return a["sigma"] / a["N"] ** 0.5 < b["sigma"] / b["N"] ** 0.5


def all_cells() -> list[Cell]:
    """Every cell of the tiers written so far, tier 0's first: the enumeration that fixes the
    seed streams. Tier 0's cells keep the streams tier 0 ran with; each later tier's cells
    follow in lexicographic order, and within tier 2 each part's new cells as a block, in the
    parts' order. (Spec §5.4 asks for one lexicographic order over all cells; tier-major order
    keeps a finished tier's draws when a later tier is added.)"""
    return tier0_cells() + tier1_only_cells() + tier2a_only_cells() + tier2b_only_cells()


_TIER2A = frozenset(c.name for c in tier0_cells() + tier1_only_cells() + tier2a_only_cells())
_TIER2B = frozenset(c.name for c in tier2b_only_cells())

TIER_PARTS: dict[str, tuple[int, object]] = {
    "1a": (1, lambda c: c.D <= 3),
    "1b": (1, lambda c: c.D == 4),
    "2a": (2, lambda c: c.name in _TIER2A),
    "2b-coarse": (2, lambda c: c.name in _TIER2B and not _below_base_resolution(c)),
    "2b-fine": (2, lambda c: c.name in _TIER2B and _below_base_resolution(c)),
}
"""The parts of a tier: the tier and which of its cells each runs. Tier 1's by dimension (MB,
2026-11-30); tier 2's by content: 2a tier 1's cells and the fall-off cells at 0.1, 2b the
one-knob cells, coarse resolution first (MB, 2026-12-04)."""


def parse_tier(arg: str) -> tuple[int, str | None]:
    """`--tier`'s value as the tier and the part (None for a whole tier)."""
    if arg in TIER_PARTS:
        return TIER_PARTS[arg][0], arg
    return int(arg), None


def tier_cells(tier: int, part: str | None = None) -> list[Cell]:
    """The cells a tier runs: each tier adds to the one before (PLAN.md); a part, those of its
    tier it selects, in the tier's order."""
    if tier == 0:
        cells = tier0_cells()
    elif tier == 1:
        cells = tier0_cells() + tier1_only_cells()
    elif tier == 2:
        cells = all_cells()
    else:
        raise ValueError(f"tier {tier} is not written yet")
    if part is None:
        return cells
    t, selects = TIER_PARTS[part]
    if t != tier:
        raise ValueError(f"part {part} is not a part of tier {tier}")
    return [c for c in cells if selects(c)]


def cell_seeds(cells: list[Cell]) -> dict[str, np.random.SeedSequence]:
    """One child stream of the experiment seed per cell, by the cell's place in `cells`."""
    return dict(zip((c.name for c in cells), np.random.SeedSequence(SEED).spawn(len(cells))))


LABEL_VALIDITY: tuple[str, ...] = ("src_hash", "cell_hash", "packages", "threads", "args")
"""The label's fields a reused cell must match (PLAN, *Caches and reuse*). The rest (git head,
dirty flag, creation time, seconds) help a reader find the code; the two hashes decide whether
it is the same code."""


def label_mismatch(saved, current: dict) -> list[str]:
    """The validity fields on which `saved` differs from `current` (compared as JSON, as they
    are stored); `["label"]` when `saved` is no label."""
    if not isinstance(saved, dict):
        return ["label"]
    saved, current = json.loads(json.dumps(saved)), json.loads(json.dumps(current))
    return [f for f in LABEL_VALIDITY if saved.get(f) != current.get(f)]


def cell_path(cells_dir: Path, cell: Cell) -> Path:
    return cells_dir / f"{cell.name.replace('/', '__')}.json"


def _read_cell(cells_dir: Path, cell: Cell, label: dict) -> tuple[dict | None, list[str]]:
    """A cell's stored result and why it cannot be reused (empty when it can)."""
    path = cell_path(cells_dir, cell)
    if not path.exists():
        return None, ["missing"]
    try:
        res = json.loads(path.read_text())
    except (OSError, ValueError):
        return None, ["unreadable"]
    return res, label_mismatch(res.get("label") if isinstance(res, dict) else None, label)


def plan_cells(chosen: list[Cell], cells_dir: Path, labels: dict, force: bool) -> tuple[list[Cell], dict]:
    """The cells to compute: missing ones, and those whose stored label does not match
    `labels` (all of them under `force`). Returns them in `chosen`'s order, and for each stale
    or unreadable one the fields that failed."""
    todo, stale = [], {}
    for c in chosen:
        if force:
            todo.append(c)
            continue
        _, why = _read_cell(cells_dir, c, labels[c.name])
        if why:
            todo.append(c)
            if why != ["missing"]:
                stale[c.name] = why
    return todo, stale


def collect(chosen: list[Cell], cells_dir: Path, labels: dict) -> tuple[list[dict], dict]:
    """The stored results of the chosen cells whose labels match `labels`, in `chosen`'s
    order, and for every other chosen cell why it is left out."""
    results, excluded = [], {}
    for c in chosen:
        res, why = _read_cell(cells_dir, c, labels[c.name])
        if why:
            excluded[c.name] = why
        else:
            results.append(res)
    return results, excluded


def assemble(table: list[Cell], chosen: list[Cell], cells_dir: Path, labels: dict) -> tuple[list[dict], dict, dict]:
    """A run's table: the stored results of `table`'s cells whose labels match, in its order.
    Also, for each chosen cell left out, why (`excluded`: the run fails), and for each other
    cell of `table` left out, why (`pending`: a part not yet run, or run on other code)."""
    results, why = collect(table, cells_dir, labels)
    names = {c.name for c in chosen}
    return results, {k: v for k, v in why.items() if k in names}, {k: v for k, v in why.items() if k not in names}


def table_rows(res: dict, cell: Cell) -> list[dict]:
    """A stored cell's rows, with §6.3's `box` key taken from the cell's model. `cell.py`
    writes `"full"` for every exp-decay row, the window's box included (result red team, m9).
    An edit there makes every stored cell stale (its docstring), so the key is set here, where
    an edit invalidates nothing; move it into `cell.py` at that file's next substantive edit."""
    box = model_args(cell).get("box", "full")
    return [{**r, "box": box} if r["model"] == "exp_decay" else r for r in res["rows"]]


def provenance(args, code: dict, timings: dict, wall: float) -> dict:
    """§6.1's provenance (`skills/manage-randomness.md`, rule 4). `code` is the run's
    `code_label()`, which every cell in the table matches; `timings` holds each cell's own
    git head and creation time, since a reused cell may come from an earlier commit with the
    same code."""
    return {
        "git_head": code["git_head"], "git_dirty": code["git_dirty"],
        "src_hash": code["src_hash"], "cell_hash": code["cell_hash"],
        "src_tree": _git("rev-parse", "HEAD:src/infomax"),
        "spec_commit": _git("log", "-1", "--format=%H", "--", "specs/002-foreign-q-prediction.md"),
        "packages": code["packages"], "threads": code["threads"], "build_cache": code["build_cache"],
        "python": platform.python_version(), "platform": platform.platform(),
        "cpu_count": os.cpu_count(), "workers": args.workers or max(1, (os.cpu_count() or 1) // max(1, args.threads)),
        "threads_per_worker": _THREADS, "physical_memory_mb": physical_memory_mb(), "mem_gb": args.mem_gb,
        "seed": SEED, "S_q": args.S_q, "tier": parse_tier(args.tier)[0], "part": parse_tier(args.tier)[1],
        "wall_seconds": wall, "cells": timings,
    }


def cell_result(future) -> tuple[dict | None, str | None]:
    """A finished cell's result, or `None` and its error as one line: a failing cell is
    recorded and the run goes on, so one cell never costs a long run the cells after it."""
    try:
        return future.result(), None
    except Exception as e:  # the worker's traceback is lost across the process boundary
        return None, f"{type(e).__name__}: {e}"


def known_peaks(output_root: Path, tier: int = 0) -> dict:
    """Each cell's largest recorded peak memory (MB) over earlier runs of `tier` under
    `output_root` (`*/cells/*.json`): what the scheduler expects a cell to need. A later tier
    builds and scores more in a cell of the same name, so only its own runs count; a file
    without a tier in its label is tier 0's."""
    peaks: dict = {}
    for path in output_root.glob("*/cells/*.json"):
        try:
            res = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        lab = res.get("label") if isinstance(res.get("label"), dict) else {}
        if int((lab.get("args") or {}).get("tier", 0)) != tier:
            continue
        name, mb = res.get("cell"), res.get("peak_rss_mb")
        if name and mb:
            peaks[name] = max(peaks.get(name, 0.0), float(mb))
    return peaks


def expected_peaks(names: list[str], peaks: dict, earlier: dict, budget_mb: float) -> dict:
    """Each cell's expected peak (MB): its own in this tier; unmeasured, twice its own in the
    tier before (a later tier builds and scores more); measured in neither, the heaviest of this
    tier, else twice the heaviest of the tier before, else the whole budget, all capped at the
    budget. Twice the tier's heaviest for every cell ran tier 2a one cell at a time (2026-12-03)."""
    fallback = max(peaks.values(), default=min(budget_mb, 2 * max(earlier.values(), default=budget_mb)))
    return {n: peaks[n] if n in peaks else (min(budget_mb, 2 * earlier[n]) if n in earlier else fallback)
            for n in names}


def physical_memory_mb() -> float:
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**20
    except (ValueError, OSError, AttributeError):
        return 8192.0


def schedule(todo: list, expected: dict, budget_mb: float, workers: int, submit, wait_one) -> list:
    """Run `todo` under a memory budget: the cells start largest first, each as soon as its
    expected peak fits in what the running cells leave of `budget_mb` and fewer than `workers`
    run. A cell larger than the whole budget runs alone. `submit(cell)` returns a handle;
    `wait_one(handles)` blocks until one finishes and returns `(handle, result)`."""
    queue = sorted(todo, key=lambda c: -expected[c.name])
    running: dict = {}
    results = []
    while queue or running:
        used = sum(expected[c.name] for c in running.values())
        started = False
        for c in list(queue):
            if len(running) >= workers:
                break
            if used + expected[c.name] <= budget_mb or not running:
                running[submit(c)] = c
                used += expected[c.name]
                queue.remove(c)
                started = True
        if not started or len(running) >= workers or not queue:
            handle, res = wait_one(list(running))
            running.pop(handle)
            results.append(res)
    return results


def _priors_only(chosen: list[Cell], seeds: dict, args, tier: int, priors_dir: Path, out: Path) -> None:
    """`--priors-only`: every chosen cell's cast built and saved under `priors_dir`, scheduled as
    a run is; no cell file, table or provenance is written."""
    import multiprocessing as mp
    from concurrent.futures import FIRST_COMPLETED, wait

    workers = args.workers or max(1, (os.cpu_count() or 1) // max(1, args.threads))
    budget = args.mem_gb * 1024 if args.mem_gb else 0.75 * physical_memory_mb()
    peaks = known_peaks(out.parent, tier)
    earlier = known_peaks(out.parent, tier - 1) if tier > 0 else {}
    expected = expected_peaks([c.name for c in chosen], peaks, earlier, budget)
    print(f"priors only, tier {args.tier}: {len(chosen)} cells to {priors_dir}, up to {workers} at once within "
          f"{budget / 1024:.1f} GB", flush=True)
    pool = ProcessPoolExecutor(max_workers=workers, mp_context=mp.get_context("spawn"), max_tasks_per_child=1)
    submitted: dict = {}
    failed: list = []

    def submit(cell):
        h = pool.submit(priors_cell, cell, seeds[cell.name], args.S_q, tier, str(priors_dir))
        submitted[h] = cell.name
        return h

    def wait_one(handles):
        finished, _ = wait(handles, return_when=FIRST_COMPLETED)
        h = next(iter(finished))
        res, failure = cell_result(h)
        if failure is None:
            ws = sum(w.get("count", 1) for w in res["warnings"])
            print(f"{res['cell']}: {res['seconds']:.0f} s, " + ", ".join(f"{n} {k} {m}" for n, (k, m) in res["priors"].items())
                  + (f"; {ws} warnings" if ws else ""), flush=True)
            for w in res["warnings"]:
                print(f"  {w['category']} x{w.get('count', 1)}: {w['message'][:140]}", flush=True)
        else:
            failed.append(submitted[h])
            print(f"{submitted[h]}: FAILED, {failure}", flush=True)
        return h, res

    start = time.perf_counter()
    schedule(chosen, expected, budget, workers, submit, wait_one)
    pool.shutdown()
    print(f"saved {len(chosen) - len(failed)} of {len(chosen)} cells' priors in {time.perf_counter() - start:.0f} s",
          flush=True)
    if failed:
        sys.exit(1)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--workers", type=int, default=0, help="most cells at once; 0: cores divided by threads")
    ap.add_argument("--mem-gb", type=float, default=0.0,
                    help="memory budget for the running cells; 0: 75%% of physical memory")
    ap.add_argument("--threads", type=int, default=THREADS_DEFAULT, help="threads per worker (recorded)")
    ap.add_argument("--S_q", type=int, default=S_Q)
    ap.add_argument("--cells", default="", help="comma-separated cell names; default: all of tier 0")
    ap.add_argument("--tier", default="0", choices=("0", "1", "2", *TIER_PARTS),
                    help="the tier to run, or a part of tier 1 or 2 (PLAN.md)")
    ap.add_argument("--out", default="", help="output directory; default output/tier<TIER>")
    ap.add_argument("--force", action="store_true", help="recompute every chosen cell, even one whose label matches")
    ap.add_argument("--priors-only", action="store_true",
                    help="build and save the chosen cells' casts under priors/, without scoring (spec §6.1)")
    ap.add_argument("--no-build-cache", action="store_true",
                    help=f"build every prior afresh (default: the build cache at {DEFAULT_BUILD_CACHE})")
    args = ap.parse_args()
    tier, part = parse_tier(args.tier)
    out = Path(args.out or ROOT / f"experiments/002-foreign-q-prediction/output/tier{tier}")
    cells_dir = out / "cells"
    cells_dir.mkdir(parents=True, exist_ok=True)

    cells = tier_cells(tier, part)
    seeds = cell_seeds(all_cells())
    chosen = [c for c in cells if not args.cells or c.name in set(args.cells.split(","))]
    # a part's table is its whole tier's (the other part's cells reused when they match)
    table = tier_cells(tier) if part else chosen
    code = code_label()
    labels = {c.name: cell_label(c, seeds[c.name], args.S_q, tier=tier, code=code) for c in table}
    priors_dir = out / "priors"
    if args.priors_only:
        _priors_only(chosen, seeds, args, tier, priors_dir, out)
        return
    todo, stale = plan_cells(chosen, cells_dir, labels, args.force)
    print(f"tier {args.tier}: {len(chosen)} cells chosen, {len(todo)} to run, {len(chosen) - len(todo)} reused, "
          f"{_THREADS} threads per cell; src {code['src_hash'][:12]}, cell {code['cell_hash'][:12]}, "
          f"git {code['git_head'][:7]}{' (dirty)' if code['git_dirty'] else ''}", flush=True)
    for name, why in stale.items():
        print(f"  {name}: stored cell not reusable ({', '.join(why)}), recomputed", flush=True)

    start = time.perf_counter()
    import multiprocessing as mp
    from concurrent.futures import FIRST_COMPLETED, wait

    workers = args.workers or max(1, (os.cpu_count() or 1) // max(1, args.threads))
    budget = args.mem_gb * 1024 if args.mem_gb else 0.75 * physical_memory_mb()
    peaks = known_peaks(out.parent, tier)
    earlier = known_peaks(out.parent, tier - 1) if tier > 0 else {}
    expected = expected_peaks([c.name for c in todo], peaks, earlier, budget)
    print(f"scheduler: up to {workers} cells at once within {budget / 1024:.1f} GB; expected peaks "
          + ", ".join(f"{c.name} {expected[c.name] / 1024:.1f} GB" + ("" if c.name in peaks else " (unmeasured)") for c in todo),
          flush=True)
    # one fresh process per cell: a cell's peak memory is its own (a reused worker reports the
    # peak of its whole life), and no state carries from one cell to the next
    pool = ProcessPoolExecutor(max_workers=workers, mp_context=mp.get_context("spawn"), max_tasks_per_child=1)
    done_out: list = []

    submitted: dict = {}
    failures: dict = {}

    def submit(cell):
        h = pool.submit(run_cell, cell, seeds[cell.name], args.S_q, tier, str(priors_dir))
        submitted[h] = cell.name
        return h

    def wait_one(handles):
        finished, _ = wait(handles, return_when=FIRST_COMPLETED)
        h = next(iter(finished))
        res, failure = cell_result(h)
        if failure is None:
            _save(res)
        else:  # recorded, and the other cells go on; the run exits with status 1
            failures[submitted[h]] = failure
            print(f"{submitted[h]}: FAILED, {failure}", flush=True)
        return h, res

    def _save(res):
        path = cell_path(cells_dir, next(c for c in chosen if c.name == res["cell"]))
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(res, indent=1, default=float))
        os.replace(tmp, path)  # an interrupted write leaves the old file or the new one, never half
        print(f"{res['cell']}: {res['seconds']:.0f} s (build {res['build_seconds']:.0f} s), "
              f"{len(res['rows'])} rows, peak {res['peak_rss_mb']:.0f} MB", flush=True)
        done_out.append(res)

    schedule(todo, expected, budget, workers, submit, wait_one)
    pool.shutdown()
    wall = time.perf_counter() - start

    # the table takes only cells whose labels match this run's, so it never mixes code
    # versions, even if the code was edited while the run went on
    results, excluded, pending = assemble(table, chosen, cells_dir, labels)
    rows, timings = [], {}
    by_name = {c.name: c for c in table}
    for res in results:
        rows += table_rows(res, by_name[res["cell"]])
        timings[res["cell"]] = {**{k: res[k] for k in ("seconds", "build_seconds", "peak_rss_mb")},
                                **{k: res["label"][k] for k in ("git_head", "git_dirty", "created")},
                                "builds": res.get("builds")}
    (out / "results_table.json").write_text(json.dumps(rows, indent=1, default=float))
    prov = provenance(args, code, timings, wall)
    prov["excluded"] = excluded
    prov["pending"] = pending
    prov["failed"] = failures
    (out / "provenance.json").write_text(json.dumps(prov, indent=1))
    print(f"wrote {len(rows)} rows from {len(results)} cells to {out / 'results_table.json'} in {wall:.0f} s",
          flush=True)
    for name, why in pending.items():
        print(f"  pending (the other part): {name} ({', '.join(why)})", flush=True)
    if excluded:
        for name, why in excluded.items():
            print(f"  NOT IN THE TABLE: {name} ({', '.join(why)})", flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
