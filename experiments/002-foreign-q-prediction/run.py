"""Experiment 002 runner: spec 002 (`specs/002-foreign-q-prediction.md`) §5.4 and §6, in the
priority tiers of `PLAN.md`. Tiers 0 and 1 (`--tier`), tier 1 also in two parts, 1a and 1b.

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

Tier 0 is §3.7's verdict on `R_N`. Its cast is `p*`, `p_J`, `p_U` and, in exp-decay, `p_LN`.
Its cells are the base cells of both families (exp-decay at `sigma = 0.1`, `N = 1`, the whole
manifold; the hypercone at `sigma = 1`, `N = 1`, `W = 50`, taper on, `phi = 1`, `kappa = 1`) and
the submodel agents of the `D_max = 26` cone at fall-off 0.5, which see the nested natures,
each at `D = 1`-4. Every row of a cell (`qfamily.cell_rows`) is scored on `R_N` alone, and §3.3's
split is skipped: it decomposes the mismatch of `r_N`, which tier 0 does not score (MB,
2026-11-28).

Cells run in worker processes, a fresh one per cell, scheduled under a memory budget (largest
expected peak first, each started when it fits; expected peaks come from earlier runs' records
under `output/`, an unmeasured cell counting as the heaviest measured one), each with a fixed
number of numba and BLAS threads
(`--threads`, recorded), so that the workers share the cores and the summation order does not
change with the number of workers. Each worker builds its own cast; no prior crosses a process
boundary. Determinism: the experiment seed `20260601` is split into one child stream per
cell, in the fixed order of `tier0_cells`, and each cell splits its stream into a cast stream,
a capacity-gap stream and one stream per row. The builders use fixed seeds and the per-point
marginals are seeded by the point, so results do not depend on the number of workers or the
order in which cells finish.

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
hash, this file's hash, the git head, the versions, the thread settings, the cell's arguments
(model, draws, seed stream), when it was made and how long it took. A run reuses a cell only
when the label's validity fields (`LABEL_VALIDITY`) equal the current ones, so a resumed run
skips the cells an interruption left finished, and recomputes every cell after any edit to
`src/infomax/` or to this file. An unlabelled, stale or unreadable cell is recomputed and
overwritten; `--force` recomputes every cell, and no flag reuses a stale one. The table takes
only cells whose labels match the run's, and the run exits with status 1 if any chosen cell
is left out. Recorded peaks, which only order the schedule, are read from any cell file.

Usage:
    uv run python experiments/002-foreign-q-prediction/run.py [--workers 0] [--mem-gb 0] [--S_q 500]
        [--threads 2] [--tier 0|1|1a|1b] [--cells exp_decay/base/D2,hypercone/base/D4] [--out DIR] [--force]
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
import hashlib  # noqa: E402
import json  # noqa: E402
import platform  # noqa: E402
import resource  # noqa: E402
import subprocess  # noqa: E402
import time  # noqa: E402
import warnings  # noqa: E402
from concurrent.futures import ProcessPoolExecutor, as_completed  # noqa: E402
from dataclasses import dataclass  # noqa: E402
from datetime import datetime  # noqa: E402
from importlib import metadata  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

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
PRIOR_DRAWS = 20000
"""Draws saved per continuous prior (spec §6.1, `priors/<cell>.npz`): enough to see its shape,
not to score with."""


@dataclass(frozen=True)
class Cell:
    family: str
    variant: str  # "base", or "nested" for the submodel agents of the D_max cone
    D: int

    @property
    def name(self) -> str:
        return f"{self.family}/{self.variant}/D{self.D}"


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


def all_cells() -> list[Cell]:
    """Every cell of the tiers written so far, tier 0's first: the enumeration that fixes the
    seed streams. Tier 0's cells keep the streams tier 0 ran with; each later tier's cells
    follow in lexicographic order. (Spec §5.4 asks for one lexicographic order over all cells;
    tier-major order keeps a finished tier's draws when a later tier is added.)"""
    return tier0_cells() + tier1_only_cells()


TIER_PARTS: dict[str, tuple[int, int, int]] = {"1a": (1, 1, 3), "1b": (1, 4, 4)}
"""Tier 1's parts (MB, 2026-11-30): the tier and the dimensions each runs."""


def parse_tier(arg: str) -> tuple[int, str | None]:
    """`--tier`'s value as the tier and the part (None for a whole tier)."""
    if arg in TIER_PARTS:
        return TIER_PARTS[arg][0], arg
    return int(arg), None


def tier_cells(tier: int, part: str | None = None) -> list[Cell]:
    """The cells a tier runs: each tier adds to the one before (PLAN.md); a part, those of its
    tier at the part's dimensions, in the tier's order."""
    if tier == 0:
        cells = tier0_cells()
    elif tier == 1:
        cells = all_cells()
    else:
        raise ValueError(f"tier {tier} is not written yet")
    if part is None:
        return cells
    t, lo, hi = TIER_PARTS[part]
    if t != tier:
        raise ValueError(f"part {part} is not a part of tier {tier}")
    return [c for c in cells if lo <= c.D <= hi]


def cell_seeds(cells: list[Cell]) -> dict[str, np.random.SeedSequence]:
    """One child stream of the experiment seed per cell, by the cell's place in `cells`."""
    return dict(zip((c.name for c in cells), np.random.SeedSequence(SEED).spawn(len(cells))))


def model_args(cell: Cell) -> dict:
    """`build_model`'s arguments for the cell; for a nested cell, those of the `D_max` cone
    and the agent's `submodel` dimension."""
    if cell.variant.startswith("curv"):
        return {"family": "hypercone", "D": cell.D, "m": 26, "sigma": 0.1, "N": 1, "W": 5.0, "falloff": 0.05,
                "curvature": float(cell.variant[len("curv"):])}
    if cell.variant == "nested":
        from infomax.qfamily import D_MAX

        return {"family": "hypercone", "D": D_MAX, "m": 26, "sigma": 1.0, "N": 1, "W": 50.0, "falloff": 0.5,
                "submodel": cell.D}
    if cell.variant not in ("base", "twin"):
        raise ValueError(f"unknown cell variant {cell.variant!r}")
    if cell.family == "exp_decay":
        args = {"family": "exp_decay", "D": cell.D, "m": 26, "sigma": 0.1, "N": 1}
    else:
        args = {"family": "hypercone", "D": cell.D, "m": 26, "sigma": 1.0, "N": 1, "W": 50.0}
    if cell.variant == "twin":  # the same σ/√N at N = 4 (spec §5.4)
        args["sigma"], args["N"] = 2 * args["sigma"], 4
    return args


def _models(cell: Cell):
    from infomax.models import build_model, submodel

    kw = model_args(cell)
    family, D, sub = kw.pop("family"), kw.pop("D"), kw.pop("submodel", None)
    model = build_model(family, D, **kw)
    return (model, None) if sub is None else (submodel(model, sub), model)


LABEL_VALIDITY: tuple[str, ...] = ("src_hash", "runner_hash", "packages", "threads", "args")
"""The label's fields a reused cell must match (PLAN, *Caches and reuse*). The rest (git head,
dirty flag, creation time, seconds) help a reader find the code; the two hashes decide whether
it is the same code."""


def _packages() -> dict:
    pkgs = {}
    for name in ("numpy", "scipy", "numba"):
        try:
            pkgs[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            pkgs[name] = None
    return pkgs


def code_label() -> dict:
    """The code and environment part of a cell's label, as this process sees them: the hash
    of every `src/infomax/*.py` (`buildcache.source_hash`, which sees uncommitted edits), the
    hash of this file (it fixes the cells, the cast and the rows), the git head and whether
    either is dirty, the versions, and the thread settings (they change the last bits of a
    sum)."""
    import numba

    from infomax.buildcache import THREAD_VARS, source_hash

    return {
        "src_hash": source_hash(),
        "runner_hash": hashlib.sha256(RUNNER.read_bytes()).hexdigest(),
        "git_head": _git("rev-parse", "HEAD"),
        "git_dirty": bool(_git("status", "--porcelain", "--", "src/infomax", str(RUNNER.relative_to(ROOT)))),
        "packages": _packages(),
        "threads": {**{v: os.environ.get(v, "") for v in THREAD_VARS}, "numba": int(numba.get_num_threads())},
        "build_cache": os.environ.get("INFOMAX_BUILD_CACHE", ""),
    }


def cell_label(cell: Cell, seed: np.random.SeedSequence, S_q: int, *, tier: int = 0, code: dict | None = None) -> dict:
    """A cell's label before it runs: `code_label()` (or `code`, computed once by the caller)
    and the cell's arguments, the tier among them, since a tier sets the cast and the scores.
    The worker adds `created` and `seconds`."""
    code = code_label() if code is None else code
    return {**code, "args": {"cell": cell.name, "tier": int(tier), "model": model_args(cell), "S_q": int(S_q),
                             "seed": {"entropy": int(seed.entropy), "spawn_key": [int(k) for k in seed.spawn_key]}}}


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


def record_build(builds: dict, name: str, build):
    """`build()`, with a record of it in `builds[name]` (spec §6.1): its seconds; whether it
    came from the build cache (`hit`, `miss`, `not cached` for a build the cache does not
    hold, `off`); and, for a solver's result, whether it converged, its largest remaining
    violation, its path and pool rounds. This record is how an unconverged build reaches the
    table; the warning it raised is also recorded with the cell (`run_cell`)."""
    from infomax import buildcache

    n0 = len(buildcache.EVENTS)
    start = time.perf_counter()
    res = build()
    events = buildcache.EVENTS[n0:]
    if buildcache.cache_dir() is None:
        use = "off"
    elif not events:
        use = "not cached"
    else:
        use = "hit" if all(e["hit"] for e in events) else "miss"
    rec = {"seconds": time.perf_counter() - start, "cache": use}
    for attr, cast in (("converged", bool), ("max_violation", float), ("method", str), ("rounds", int)):
        if hasattr(res, attr):
            rec[attr] = cast(getattr(res, attr))
    cert = getattr(res, "certificate", None)
    if cert is not None:  # spec §6.5: passed, since a failed one raises in the build
        rec["certificate"] = {k: cert[k] for k in ("passed", "gross", "worst_excess", "worst_se", "value_gap", "seconds")}
    builds[name] = rec
    return res


TIER0_CAST: tuple[str, ...] = ("p*", "p_J", "p_U", "p_LN")
TIER1_ADDED: tuple[str, ...] = ("p_lat", "p_proj", "p*_N/10", "p*_10N", "p_LN^*")
EXP_DECAY_ONLY: tuple[str, ...] = ("p_LN", "p_LN^*")
RESULT_BUILDS: tuple[str, ...] = ("p*", "p_lat", "p*_N/10", "p*_10N", "p_LN^*")
"""Builders that return a result holding the prior (`.prior`) rather than the prior itself."""


def cast_names(tier: int, family: str) -> list[str]:
    """A tier's cast in a cell of `family`, in order: tier 0's priors first, so their own
    worlds come first in `cell_rows`, then tier 1's budget-conscious ones (PLAN.md)."""
    names = list(TIER0_CAST) + (list(TIER1_ADDED) if tier >= 1 else [])
    return [n for n in names if family == "exp_decay" or n not in EXP_DECAY_ONLY]


def _cast(model, tier: int, builds: dict, cast_seed: np.random.SeedSequence) -> tuple[dict, dict]:
    """The cast and the builders' results, each build recorded in `builds`. `p_proj` and
    `p_LN^*` draw from children of the cell's cast stream; the other builders take no
    generator (fixed seeds)."""
    from infomax.jeffreys import build_jeffreys
    from infomax.plat import build_plat
    from infomax.plognormal import build_pln, build_pln_star
    from infomax.pproj import build_pproj
    from infomax.pref import build_uniform
    from infomax.pstar import build_pstar

    rng = dict(zip(("p_proj", "p_LN^*"), cast_seed.spawn(2)))
    builders = {
        "p*": lambda: build_pstar(model),
        "p_J": lambda: build_jeffreys(model),
        "p_U": lambda: build_uniform(model),
        "p_LN": lambda: build_pln(model),
        "p_lat": lambda: build_plat(model),
        "p_proj": lambda: build_pproj(model, np.random.default_rng(rng["p_proj"])),
        "p*_N/10": lambda: build_pstar(model, budget=model.N / 10),
        "p*_10N": lambda: build_pstar(model, budget=10 * model.N),
        "p_LN^*": lambda: build_pln_star(model, np.random.default_rng(rng["p_LN^*"])),
    }
    results = {n: record_build(builds, n, builders[n]) for n in cast_names(tier, model.family)}
    cast = {n: (r.prior if n in RESULT_BUILDS else r) for n, r in results.items()}
    return cast, results


def _pairs(d: dict) -> dict:
    """JSON-ready: tuple values to lists, tuple keys to 'a|b'."""
    out = {}
    for k, v in d.items():
        key = "|".join(k) if isinstance(k, tuple) else k
        out[key] = _pairs(v) if isinstance(v, dict) else (list(v) if isinstance(v, tuple) else v)
    return out


def warning_records(caught) -> list[dict]:
    """The warnings a cell raised, each distinct message once, with its category and count."""
    seen: dict = {}
    for w in caught:
        key = (w.category.__name__, str(w.message))
        seen[key] = seen.get(key, 0) + 1
    return [{"category": c, "message": m, "count": n} for (c, m), n in seen.items()]


def priors_path(priors_dir: Path | str, cell_name: str) -> Path:
    return Path(priors_dir) / (cell_name.replace("/", "__") + ".npz")


def save_priors(path: Path, cell_name: str, model, cast: dict, seed: np.random.SeedSequence, label: dict) -> dict:
    """Write a cell's cast as built to `path` (spec §6.1): a discrete prior's supported atoms and
    weights (`p*`, its copies, `p_lat`, `p_proj`'s cloud, a sampled Jeffreys), `PRIOR_DRAWS`
    draws of a continuous one. The draws come from the cell's fourth child stream, made from the
    seed's key without spawning, so the cast, gap and row streams stay as they were. Returns each
    prior's kind and size."""
    from infomax.priors002 import DiscretePrior

    rng = np.random.default_rng(np.random.SeedSequence(seed.entropy, spawn_key=(*seed.spawn_key, 3)))
    meta = {"cell": cell_name, "family": model.family, "D": int(model.D), "sigma": float(model.sigma),
            "N": int(model.N), "sigma_eff": float(model.sigma_eff),
            "box_low": [float(v) for v in np.atleast_1d(model.box.low)],
            "box_high": [float(v) for v in np.atleast_1d(model.box.high)], "ordered": bool(model.box.ordered),
            **{k: (float(getattr(model, k)) if getattr(model, k, None) is not None else None)
               for k in ("W", "taper", "falloff", "curvature")},
            "label": label, "priors": []}
    arrays = {}
    for i, (name, prior) in enumerate(cast.items()):
        if isinstance(prior, DiscretePrior):
            keep = prior.weights > 0
            st, w, kind = prior.atoms[keep], prior.weights[keep], "atoms"
        else:
            st, w, kind = prior.sample(PRIOR_DRAWS, rng), np.full(PRIOR_DRAWS, 1.0 / PRIOR_DRAWS), "draws"
        meta["priors"].append({"name": name, "kind": kind, "n": int(len(w))})
        arrays[f"states_{i}"] = np.asarray(st, dtype=float).reshape(len(w), -1)
        arrays[f"weights_{i}"] = np.asarray(w, dtype=float)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.stem + ".tmp.npz")
    np.savez_compressed(tmp, meta=np.array(json.dumps(meta, default=float)), **arrays)
    os.replace(tmp, path)  # never a half-written file
    return {e["name"]: (e["kind"], e["n"]) for e in meta["priors"]}


def load_priors(path: Path | str) -> tuple[dict, dict]:
    """`(meta, {name: (states, weights, kind)})` from a file `save_priors` wrote."""
    with np.load(path) as z:
        meta = json.loads(str(z["meta"]))
        return meta, {e["name"]: (z[f"states_{i}"], z[f"weights_{i}"], e["kind"]) for i, e in enumerate(meta["priors"])}


def priors_cell(cell: Cell, seed: np.random.SeedSequence, S_q: int, tier: int, priors_dir: str) -> dict:
    """`--priors-only`: build a cell's cast as `_run_cell` does and save it, without scoring."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        label = cell_label(cell, seed, S_q, tier=tier)
        start = time.perf_counter()
        cast_seed, _, _ = seed.spawn(3)
        model, _ = _models(cell)
        builds: dict = {}
        cast, _ = _cast(model, tier, builds, cast_seed)
        saved = save_priors(priors_path(priors_dir, cell.name), cell.name, model, cast, seed, label)
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return {"cell": cell.name, "seconds": time.perf_counter() - start, "priors": saved, "builds": builds,
            "peak_rss_mb": rss / 2**20 if sys.platform == "darwin" else rss / 2**10,
            "warnings": warning_records(caught)}


def run_cell(cell: Cell, seed: np.random.SeedSequence, S_q: int, tier: int = 0, priors_dir: str | None = None) -> dict:
    """One cell (`_run_cell`), with the warnings it raised recorded in its result's
    `warnings`, not discarded (IR-3)."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        out = _run_cell(cell, seed, S_q, tier, priors_dir)
    out["warnings"] = warning_records(caught)
    return out


def _run_cell(cell: Cell, seed: np.random.SeedSequence, S_q: int, tier: int = 0, priors_dir: str | None = None) -> dict:
    """One cell: build the tier's cast, score every row (`R_N` in tier 0; `R_N`, `r_N` and
    §3.3's split from tier 1), return its rows, timings and label. The label is taken here,
    before the package's modules load, so it names the code and the threads this worker
    computed with."""
    label = cell_label(cell, seed, S_q, tier=tier)
    from infomax.diagnostics import cap_marks, capacity_gap, row_inside_theta, row_summaries
    from infomax.qfamily import cell_rows
    from infomax.score import score_cell

    start = time.perf_counter()
    cast_seed, gap_seed, rows_seed = seed.spawn(3)
    model, model_max = _models(cell)
    builds: dict = {}
    cast, results = _cast(model, tier, builds, cast_seed)
    if priors_dir:
        save_priors(priors_path(priors_dir, cell.name), cell.name, model, cast, seed, label)
    pstar = results["p*"]
    with_r = tier >= 1  # r_N, and with it §3.3's split (MB, 2026-11-28)
    t_build = time.perf_counter() - start
    gap = capacity_gap(pstar, model, np.random.default_rng(gap_seed))
    names = {id(p): n for n, p in cast.items()}
    rows = cell_rows(model, cast)
    row_seeds = rows_seed.spawn(len(rows))
    out = []
    for k, row in enumerate(rows):
        nested = row[0] == "nested" and model.family == "hypercone"
        sc = score_cell(model, cast, row, S_q=S_q, rng=np.random.default_rng(row_seeds[k]),
                        scores=("R", "r") if with_r else ("R",), split=with_r,
                        nature_model=model_max if nested else None)
        own = names[id(row[1])] if row[0] == "own" else None
        summ = row_summaries(sc.draws_R, sc.draws_r if with_r else {}, own_prior=own)
        labels, cap_excess = cap_marks(sc.R_mean, sc.R_mcse, pstar.capacity, gap, inside=row_inside_theta(model, row))
        out.append({
            # key (§6.3)
            "model": model.family, "D": cell.D, "sigma": float(model.sigma), "N": int(model.N),
            "box": "full" if model.family == "exp_decay" else None,
            "W": float(model.W) if model.family == "hypercone" else None,
            "taper": float(model.taper), "falloff": float(model.falloff), "curvature": float(model.curvature),
            "nature": own if own is not None else f"{row[0]}:{row[1]}",
            "D_max": int(model_max.D) if nested else None,
            # scores
            "R_mean": sc.R_mean, "R_mcse": sc.R_mcse,
            "r_mean": sc.r_mean if with_r else None, "r_mcse": sc.r_mcse if with_r else None,
            # mismatches and marks
            "floor_R": sc.floor_R, "floor_r": sc.floor_r if with_r else None,
            "mismatch_R": sc.mismatch_R, "mismatch_R_mcse": sc.mismatch_R_mcse,
            "mismatch_r": sc.mismatch_r if with_r else None, "mismatch_r_mcse": sc.mismatch_r_mcse if with_r else None,
            "C_N": float(pstar.capacity), "capacity_gap": gap,
            "beyond_cap": labels, "pstar_cap_excess": cap_excess,
            "relatives_world": summ.relatives_world, "floor_sub": sc.floor_sub,
            # row summaries (R only in tier 0; R and r from tier 1)
            "gap_J": _pairs(summ.gap_J), "gap_pi": _pairs(summ.gap_pi), "gap_pair": _pairs(summ.gap_pair),
            "gap_budget": _pairs(summ.gap_budget), "gap_coarse": _pairs(summ.gap_coarse),
            "gap_fine": _pairs(summ.gap_fine), "gap_tune": _pairs(summ.gap_tune),
            # diagnostics: §3.3's split decomposes r_N's mismatch, so it comes with r_N (MB, 2026-11-28)
            "mean_shift": sc.mean_shift if with_r else None, "spread_mismatch": sc.spread_mismatch if with_r else None,
            "covered_J": None,
            "mass_bound_gap": None, "joint_width2": None, "breadth": None, "best_rival": None, "gap_rival": None,
            # prior side
            "I_pstar": float(pstar.capacity / np.log(2)), "pstar_n_atoms": int(np.sum(pstar.prior.weights > 0)),
            "pstar_method": getattr(pstar, "method", None),
            "I_plat": float(results["p_lat"].conditional_capacity / np.log(2)) if "p_lat" in results else None,
            "plat_support_size": int(np.sum(results["p_lat"].prior.weights > 0)) if "p_lat" in results else None,
            "I_pLNstar": float(results["p_LN^*"].information / np.log(2)) if "p_LN^*" in results else None,
            "pLNstar_theta_bar": float(results["p_LN^*"].theta_bar) if "p_LN^*" in results else None,
            "pLNstar_tau": float(results["p_LN^*"].tau) if "p_LN^*" in results else None,
            # warnings are silenced in the workers, so the solve's convergence is recorded (§6.1)
            "pstar_converged": bool(pstar.converged), "pstar_max_violation": float(pstar.max_violation),
            "builds": builds,
            # provenance
            "S_q": S_q, "seed_stream": {"cell": cell.name, "row": k}, "tier": tier,
        })
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss  # bytes on macOS
    seconds = time.perf_counter() - start
    label.update(created=datetime.now().astimezone().isoformat(timespec="seconds"), seconds=seconds)
    return {"cell": cell.name, "rows": out, "seconds": seconds, "build_seconds": t_build,
            "peak_rss_mb": rss / 2**20 if sys.platform == "darwin" else rss / 2**10, "pid": os.getpid(),
            "builds": builds, "label": label}


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def provenance(args, code: dict, timings: dict, wall: float) -> dict:
    """§6.1's provenance (`skills/manage-randomness.md`, rule 4). `code` is the run's
    `code_label()`, which every cell in the table matches; `timings` holds each cell's own
    git head and creation time, since a reused cell may come from an earlier commit with the
    same code."""
    return {
        "git_head": code["git_head"], "git_dirty": code["git_dirty"],
        "src_hash": code["src_hash"], "runner_hash": code["runner_hash"],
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
    fallback = max(peaks.values(), default=budget)
    expected = {c.name: peaks.get(c.name, fallback) for c in chosen}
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
    ap.add_argument("--tier", default="0", choices=("0", "1", *TIER_PARTS),
                    help="the tier to run, or a part of tier 1 (PLAN.md)")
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
          f"{_THREADS} threads per cell; src {code['src_hash'][:12]}, runner {code['runner_hash'][:12]}, "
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
    # an unmeasured cell counts as the heaviest measured one of its tier; with none measured,
    # as twice the heaviest of the tier before (a later tier builds and scores more), else as
    # the whole budget
    fallback = max(peaks.values(), default=min(budget, 2 * max(earlier.values(), default=budget)))
    expected = {c.name: peaks.get(c.name, fallback) for c in todo}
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
    for res in results:
        rows += res["rows"]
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
