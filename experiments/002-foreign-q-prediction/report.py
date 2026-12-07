"""Experiment 002's report: `REPORT.md` from the runner's tables (spec §6.4), tiers 0 to 2.

Reads `results_table.json` and `provenance.json` from a run's output directory (by default
the highest tier run), and earlier runs of the same cells as checks
(`--check`). Writes `REPORT.md` and its figures beside this file. Items of §6.4 that the
tier does not fill are kept in place and marked with the tier that fills them.

Readings (PLAN.md): a gap is a lead beyond `Z_READ` Monte-Carlo errors (§3.7 fixes no
multiple; MB to confirm), widened by the remaining violation of every unconverged build it
involves (MB, 2026-11-29). Counts over rows are a scan; §3.7's verdict is read per group.

Usage:
    uv run python experiments/002-foreign-q-prediction/report.py [--table DIR] [--check DIR,DIR]
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from math import log, sqrt
from pathlib import Path

import numpy as np

from scipy.spatial import cKDTree

from infomax.diagnostics import beyond_cap
from infomax.models import build_model
from infomax.qfamily import FEW_RATES_WINDOW

HERE = Path(__file__).resolve().parent
G = "../../GLOSSARY.md"
Z_READ = 2.0
"""§3.7's "beyond Monte-Carlo error", read as more than two errors. §3.7 fixes no multiple;
this is Claude's reading, for MB to confirm."""
MC_ERROR_SCALE = 1.23
"""Every Monte-Carlo error is multiplied by this at load, before any reading or display
(`widen_errors`; result red team m4, MB 2026-12-07). The runner's errors run small: `p*`'s
excess over `C_N` in its 94 own worlds has z-scores spread 1.23 rather than 1 (CODEGEN_LOG,
tier 2a's gate), and differences between cells at equal `σ/√N` spread 0.92–1.25 (red team);
the larger measure is taken."""
W_CONE = 50.0
"""The cone's base width `W` in the base and nested cells (`run.py`)."""

ITEMS: list[tuple[str, str]] = [
    ("The A&M Fig. 5 reproduction, with the eye-test approval note", "tier 0"),
    ("The table of mismatches", "without `q̄` and the failure maps"),
    ("Along the rows: gaps and the exchange", ""),
    ("Across `D`: the nested natures", "one box, without the joint width"),
    ("The insurance reading and the tightness of the mass bound; the tails", "the tails; `covered_J` and `mass_bound_gap` are not computed by the runner yet"),
    ("The value of knowing the budget", "pending: tier 1 (`p*_{N/10}`, `p*_{10N}`, `p_LN^*`)"),
    ("Budget against ordering", "pending: tier 2 (`p_ref`)"),
    ("The two terms of §3.3 and the calibration histogram", "pending: with `r_N` (tier 1); tier 0 skips the split (MB, 2026-11-28)"),
    ("Test results", "pointer"),
    ("Notes", ""),
]
"""§6.4's ten items, in order, with what a tier-0 report holds of each; tier 1 fills 6 and 8."""

TIER1_FILLS = (6, 8)
TIER2_FILLS = (7,)

PRIOR_GROUPS: dict[str, tuple[str, ...]] = {
    "budget-conscious": ("p*", "p*_N/10", "p*_10N", "p_lat", "p_proj", "p_LN^*"),
    "Jeffreys": ("p_J",),
    "privileged information": ("p_U", "p_LN", "p_ref", "p_ref[slowest]", "p_ref[fastest]", "p_ref[stiffest]"),
}
"""The cast in three groups (MB, 2026-11-29): the budget-conscious priors, Jeffreys on its own,
and the privileged-information priors (spec §2.2). Every table and figure keeps this order."""
PRIOR_ORDER = tuple(p for g in PRIOR_GROUPS.values() for p in g)
PRIVILEGED = PRIOR_GROUPS["privileged information"]
CUT = {"R": 3.0, "r": 0.75}
"""Where the heat maps turn from blue to red (nats), near the 90th percentile of the
mismatches away from home in tier 1 (3.07 on `R_N`, 0.70 on `r_N`): below it a square-root
blue scale spreads the bulk, above it a log red scale holds the few large losses."""
PROTAGONISTS = ("p*", "p_lat", "p_proj", "p_LN^*")
RELATIVES = ("p*_N/10", "p*_10N", "p_lat", "p_proj", "p_LN^*")
PAIRS = (("p*", "p_lat"), ("p*", "p_proj"), ("p_lat", "p_proj"), ("p*", "p_LN^*"))
NOT_READ: frozenset = frozenset({("p_lat", "R")})
"""`(prior, score)` pairs the report neither shows nor reads; the table keeps them (spec §2.2,
MB, 2026-11-29). `p_lat` is read on `r_N` only: its criterion fixes where its mass goes but
hardly how little a disfavoured region keeps, so its `R_N` there is the solver's, not the
latent-information principle's, and its losses would set the `R_N` colour scale."""


SAMPLED_CLOUDS: frozenset = frozenset({"p_proj"})
"""Priors carried as a sampled cloud whose build noise, from seed to seed, is not in the
Monte-Carlo errors (spec §6.4 item 3). Between such a prior and another budget-conscious one a
gap is read beyond two errors plus that noise (`noise_margin`; MB, 2026-12-06). From 2026-11-30
no order was read at all, the gaps then being of the noise's size."""
TWIN_SAME: frozenset = frozenset({"p*", "p_J", "p_U", "p_LN", "p*_N/10", "p*_10N"})
"""Natures that are the same prior in a cell and its twin on `R_N` (spec §2.1), besides the
nested and stress natures: `p_lat` uses `σ` and `N` apart, and `p_proj` and `p_LN^*` are drawn
afresh per cell."""


def noise_margin(a: str, b: str, noise: float) -> float:
    """The margin, on top of two errors, beyond which a gap between `a` and `b` is read: `noise`,
    a sampled cloud's build noise, between it and another budget-conscious prior (spec §6.4
    item 3, MB, 2026-12-06); none otherwise."""
    bc = PRIOR_GROUPS["budget-conscious"]
    return noise if {a, b} & SAMPLED_CLOUDS and a in bc and b in bc else 0.0


def build_noise(rows: list[dict]) -> float:
    """`p_proj`'s build noise on `R_N`: the largest move of its gap to `p*` from a cell to its twin,
    which replicates the cell with a fresh cloud (`twin_moves`). The twins do not replicate on
    `r_N`, which takes the same margin: its gaps are far smaller."""
    return max((abs(m[3]) for m in twin_moves(rows)), default=0.0)


def twin_moves(rows: list[dict], pair: str = "p*|p_proj", S: str = "R") -> list[tuple]:
    """`(kind, D, nature, move, error)`: the change of `gap_pair[pair][S]` from a base cell to its
    twin, the two errors in quadrature, over the natures that are the same prior in both. On
    `R_N` the twin replicates its base cell with fresh draws and a fresh `p_proj` cloud, so a move
    beyond its errors is the clouds' build noise (spec §2.1, §6.4 item 3)."""
    by = {(cell_of(r), r["nature"]): r for r in rows}
    out = []
    for (cell, n), r in by.items():
        kind, Dtag = cell.rsplit("/", 1)
        if not kind.endswith("/base") or not (n in TWIN_SAME or ":" in n):
            continue
        t = by.get((kind[: -len("/base")] + "/twin/" + Dtag, n))
        gb = ((r.get("gap_pair") or {}).get(pair) or {}).get(S)
        gt = (((t or {}).get("gap_pair") or {}).get(pair) or {}).get(S)
        if gb and gt:
            out.append((kind, r["D"], n, gt[0] - gb[0], sqrt(gb[1] ** 2 + gt[1] ** 2)))
    return sorted(out)


def shown(p: str, S: str) -> bool:
    """Whether the report shows and reads prior `p` on score `S` (`NOT_READ`)."""
    return (p, S) not in NOT_READ
"""The protagonist pairs of §2.4 (`row_summaries`)."""

KINDS = {
    "exp_decay/base": "Exp-decay, base cell",
    "exp_decay/twin": "Exp-decay, twin cell (`N = 4`)",
    "hypercone/base": "Square cone, base cell",
    "hypercone/twin": "Square cone, twin cell (`N = 4`)",
    "hypercone/nested": "Cone at fall-off 0.5 (the nested natures' cells)",
    "hypercone/falloff0.1": "Square cone at fall-off 0.1",
    "hypercone/curv0.5": "Curvature cell, κ = ½",
    "hypercone/curv0.25": "Curvature cell, κ = ¼",
    "exp_decay/sigma0.05": "Exp-decay, `σ = 0.05`",
    "exp_decay/sigma0.2": "Exp-decay, `σ = 0.2`",
    "exp_decay/sigma0.4": "Exp-decay, `σ = 0.4`",
    "exp_decay/N2": "Exp-decay, `N = 2`",
    "exp_decay/N4": "Exp-decay, `N = 4`",
    "exp_decay/N8": "Exp-decay, `N = 8`",
    "exp_decay/matched": "Exp-decay in the window's box",
    "hypercone/sigma0.5": "Square cone, `σ = 0.5`",
    "hypercone/sigma2": "Square cone, `σ = 2`",
    "hypercone/sigma4": "Square cone, `σ = 4`",
    "hypercone/N2": "Square cone, `N = 2`",
    "hypercone/N4": "Square cone, `N = 4`",
    "hypercone/N8": "Square cone, `N = 8`",
    "hypercone/taper0.5": "Square cone, taper ½",
    "hypercone/taper0": "Square cone, taper 0 (constant cross-section)",
    "hypercone/falloff0.5": "Square cone at fall-off 0.5",
    "hypercone/nested_falloff0.1": "Cone at fall-off 0.1 (the nested natures' cells)",
}
TIER2B_KINDS: tuple[str, ...] = tuple(KINDS)[8:]
"""Tier 2b's one-knob kinds (PLAN, *Tier 2 in parts*): every kind after tiers 0–2a's eight. The per-kind figures and tables take
them, folded; the figures that read across kinds (`tails.png`) keep to the kinds before them
until MB chooses a view of the knobs (2026-12-06)."""
SHORT = {"exp_decay/base": "exp-decay", "exp_decay/twin": "exp-decay twin", "hypercone/base": "square cone",
         "hypercone/twin": "square-cone twin", "hypercone/nested": "fall-off cone",
         "hypercone/falloff0.1": "fall-off 0.1 cone", "hypercone/curv0.5": "curvature ½",
         "hypercone/curv0.25": "curvature ¼",
         "exp_decay/sigma0.05": "exp-decay σ = 0.05", "exp_decay/sigma0.2": "exp-decay σ = 0.2",
         "exp_decay/sigma0.4": "exp-decay σ = 0.4", "exp_decay/N2": "exp-decay N = 2", "exp_decay/N4": "exp-decay N = 4",
         "exp_decay/N8": "exp-decay N = 8", "exp_decay/matched": "exp-decay, window's box",
         "hypercone/sigma0.5": "square cone σ = 0.5", "hypercone/sigma2": "square cone σ = 2",
         "hypercone/sigma4": "square cone σ = 4", "hypercone/N2": "square cone N = 2", "hypercone/N4": "square cone N = 4",
         "hypercone/N8": "square cone N = 8", "hypercone/taper0.5": "square cone taper ½",
         "hypercone/taper0": "square cone taper 0", "hypercone/falloff0.5": "fall-off 0.5 cone",
         "hypercone/nested_falloff0.1": "fall-off cone at 0.1"}
MAIN_KINDS = ("exp_decay/base", "hypercone/base", "hypercone/nested")
NESTED_PANELS: tuple[tuple[str, str, str], ...] = (
    ("exp_decay/base", "nested:few_rates", "exp-decay, few rates"),
    ("exp_decay/matched", "nested:few_rates", "exp-decay, window's box, few rates"),
    ("hypercone/nested", "nested:thin", "cone, thin half"),
    ("hypercone/nested", "nested:thick", "cone, thick half"),
    ("hypercone/nested_falloff0.1", "nested:thin", "cone at φ = 0.1, thin half"),
    ("hypercone/nested_falloff0.1", "nested:thick", "cone at φ = 0.1, thick half"))
"""Item 4's tracks (§6.4): the nested natures in exp-decay in both boxes, and in the cones at
both fall-offs they run at (§5.4), with their panel titles."""
NESTED_HALVES = {"nested:thin": (0.0, W_CONE / 2), "nested:thick": (W_CONE / 2, W_CONE)}
SCORE_NAME = {"R": "`R_N`", "r": "`r_N`"}


# ----------------------------------------------------------------------------- readings

ERROR_FIELDS: tuple[str, ...] = ("R_mcse", "r_mcse", "mismatch_R_mcse", "mismatch_r_mcse")
"""A row's per-prior Monte-Carlo errors; the gaps (`gap_*`, `delta_R_pref`) carry theirs in
`[mean, error]` pairs."""


def _widen_pairs(v, k: float):
    """`v` with the error of every `[mean, error]` pair in it multiplied by `k`."""
    if v is None:
        return None
    if isinstance(v, list):
        m, se = v
        return [m, None if se is None else se * k]
    return {key: _widen_pairs(x, k) for key, x in v.items()}


def widen_errors(rows: list[dict], k: float = MC_ERROR_SCALE) -> list[dict]:
    """The rows with every Monte-Carlo error multiplied by `k` (`MC_ERROR_SCALE`); means are
    untouched, and so are the input rows. The beyond-the-cap labels, which the runner set at
    four unwidened errors, are recomputed with the widened ones: a label stays only if it
    still clears them (`infomax.diagnostics.beyond_cap`; widening can only remove labels)."""
    out = []
    for r in rows:
        w = dict(r)
        for f in ERROR_FIELDS:
            if r.get(f) is not None:
                w[f] = {p: None if se is None else se * k for p, se in r[f].items()}
        for f in r:
            if f.startswith("gap_") or f == "delta_R_pref":
                w[f] = _widen_pairs(r[f], k)
        if r.get("beyond_cap"):
            w["beyond_cap"] = {
                p: bool(lab) and beyond_cap(r["R_mean"][p], w["R_mcse"][p], r["C_N"], r["capacity_gap"],
                                            is_pstar=p == "p*")
                for p, lab in r["beyond_cap"].items()
            }
        out.append(w)
    return out


def read(m: float, se: float, extra: float = 0.0) -> str:
    """`ahead` (negative gap) or `behind` beyond `Z_READ` errors plus `extra` (the remaining
    violation of the unconverged builds the gap involves); `tie` otherwise."""
    if m < -(Z_READ * se + extra):
        return "ahead"
    if m > Z_READ * se + extra:
        return "behind"
    return "tie"


def verdict(m: float, se: float) -> str:
    """`read` with no unconverged build involved."""
    if se <= 0:
        return "tie"
    return read(m, se)


def escalate(m: float, se: float) -> bool:
    """§5.4: a gap whose error exceeds a tenth of its size gets more draws."""
    return se > abs(m) / 10


ACCEPT = 2e-3
"""The solver's acceptance on the equalizer beyond one dimension (spec §4.2, DD-S1), nats."""


def _unconverged(b: dict) -> bool:
    return b.get("converged") is False or float(b.get("max_violation", 0.0)) > ACCEPT


def violations(prov: dict) -> dict:
    """`(cell, prior) -> remaining violation` for every build that stopped unconverged, by its
    flag or by a violation above the solver's acceptance whatever the flag says."""
    return {(c, n): float(b["max_violation"]) for c, cell in prov.get("cells", {}).items()
            for n, b in (cell.get("builds") or {}).items() if "max_violation" in b and _unconverged(b)}


def suspect_builds(prov: dict) -> list[tuple[str, str, float]]:
    """Builds whose flag says converged while their violation exceeds the acceptance: a flag
    that contradicts its own record, which the report names first."""
    return sorted((c, n, float(b["max_violation"])) for c, cell in prov.get("cells", {}).items()
                  for n, b in (cell.get("builds") or {}).items()
                  if b.get("converged") is True and float(b.get("max_violation", 0.0)) > ACCEPT)


def mm(r: dict, S: str) -> tuple[dict, dict]:
    return r[f"mismatch_{S}"], r[f"mismatch_{S}_mcse"]


def exchange(world: dict, a: str, b: str, S: str = "R") -> tuple[float, float]:
    """§2.4's exchange in one cell: what `a` loses in `b`'s world minus what `b` loses in
    `a`'s. `world` maps a nature's name to its row."""
    (xa, sa), (yb, sb) = mm(world[b], S), mm(world[a], S)
    return xa[a] - yb[b], sqrt(sa[a] ** 2 + sb[b] ** 2)


def trend_gap(track: dict, a: str, b: str, S: str = "R") -> tuple[float, float]:
    """On one nested nature, `a`'s rise in mismatch from the smallest `D` to the largest
    minus `b`'s, with its error. `track` maps `D` to the row."""
    lo, hi = track[min(track)], track[max(track)]
    (ml, sl), (mh, sh) = mm(lo, S), mm(hi, S)
    m = (mh[a] - ml[a]) - (mh[b] - ml[b])
    return m, sqrt(sl[a] ** 2 + sl[b] ** 2 + sh[a] ** 2 + sh[b] ** 2)


def theta1_kl(a: float, b: float, D: int, W: float = W_CONE) -> float:
    """KL from a nature uniform on `[a, b]` in θ1 to Jeffreys' θ1-marginal `D θ1^{D-1} / W^D`
    on `[0, W]`: the relevant datum's share of Jeffreys' mismatch on the cone's nested natures,
    whose cross-section stays below the noise (the approximation of spec §9.5)."""
    def xlogx(t: float) -> float:
        return t * log(t) - t if t > 0 else 0.0

    e_log = (xlogx(b) - xlogx(a)) / (b - a)
    return -log(b - a) - log(D) - (D - 1) * e_log + D * log(W)


def cell_of(r: dict) -> str:
    return r["seed_stream"]["cell"]


def kind_of(r: dict) -> str:
    return cell_of(r).rsplit("/", 1)[0]


def band(r: dict) -> str:
    return "D=1" if r["D"] == 1 else "D≥2"


def group_of(r: dict) -> str:
    """§3.7's groups of rows: the round robin, with the worlds of `p*` and its relatives as a
    group of their own; the nested natures; the stress natures."""
    n = r["nature"]
    if n.startswith("nested:"):
        return n.split(":", 1)[1].replace("_", " ") + " (nested)"
    if n.startswith("stress:"):
        return n.split(":", 1)[1] + " (stress)"
    if n == "p*" or n in RELATIVES:
        return "worlds of p* and its relatives"
    return "round robin"


def _blank() -> dict:
    return {"ahead": 0, "tie": 0, "behind": 0}


def prior_readings(rows: list[dict], prior: str, S: str, viol: dict) -> dict:
    """`prior`'s gap to Jeffreys on score `S` in every row where neither is at home, read per
    `(cell kind, group, D band)`."""
    out: dict = defaultdict(_blank)
    for r in rows:
        g = (r.get("gap_J", {}).get(prior) or {}).get(S)
        if not g or r["nature"] == prior:
            continue
        out[(kind_of(r), group_of(r), band(r))][read(g[0], g[1], viol.get((cell_of(r), prior), 0.0))] += 1
    return out


TAIL_PRIORS: tuple[str, ...] = ("p*", "p_proj", "p_LN^*", "p_J", "p_U", "p_LN")
"""The priors of `tails.png` (spec §6.1): the mis-budgeted copies are in `budget_value.png`,
and `p_lat` is not shown on `R_N` (§2.2)."""
TAIL_PANELS: tuple[tuple[str, str | None], ...] = (
    ("exp_decay/base", "exp_decay/twin"), ("hypercone/base", "hypercone/twin"), ("hypercone/nested", None),
    ("hypercone/curv0.25", None), ("hypercone/curv0.5", None))
"""One panel per cell kind, its twin on the same panel: on `R_N` a twin replicates its base
cell (spec §2.1, §5.4)."""


def _outside_relatives(r: dict) -> bool:
    return group_of(r) != "worlds of p* and its relatives"


def tails(rows: list[dict]) -> dict:
    """`kind -> prior -> D -> (largest mismatch on R_N, its error, the nature)` over the rows
    outside the worlds of `p*` and its relatives and away from the prior's own world (spec
    §6.1, `tails.png`)."""
    out: dict = defaultdict(lambda: defaultdict(dict))
    for r in rows:
        if not _outside_relatives(r):
            continue
        ms, se = r.get("mismatch_R") or {}, r.get("mismatch_R_mcse") or {}
        for p in TAIL_PRIORS:
            v = ms.get(p)
            if v is None or r["nature"] == p:
                continue
            cur = out[kind_of(r)][p].get(r["D"])
            if cur is None or v > cur[0]:
                out[kind_of(r)][p][r["D"]] = (float(v), float(se.get(p) or 0.0), r["nature"])
    return {k: dict(v) for k, v in out.items()}


TAIL_GROUPS: tuple[str, ...] = ("round robin", "nested", "stress")
"""§3.7's groups of rows, as `tail_slopes` reads them: the relatives' worlds are left out."""


def tail_group(r: dict) -> str | None:
    """The row's group for `tail_slopes`: `None` in the worlds of `p*` and its relatives."""
    n = r["nature"]
    if n.startswith("nested:"):
        return "nested"
    if n.startswith("stress:"):
        return "stress"
    return "round robin" if _outside_relatives(r) else None


def tail_slopes(rows: list[dict], priors: tuple[str, ...] = ("p*", "p_J", "p_U"),
                Ds: tuple[int, ...] = (2, 3, 4)) -> dict:
    """`(cell kind, group) -> prior -> [(kind, slope, error, largest at the last D)]` (result
    red team F4). Per cell kind and group of natures, each prior's largest `R_N` mismatch at each
    of `Ds`, over the group's natures present at all of them (spec §2.4's fixed cast) and away
    from the prior's own world; its least-squares slope in `D`, which for three equally spaced
    `D` is `(y_last − y_first)/(D_last − D_first)`, in nats per added direction, with the error
    of those two values."""
    by: dict = defaultdict(dict)
    for r in rows:
        g = tail_group(r)
        if g is None or r["D"] not in Ds:
            continue
        ms, se = r.get("mismatch_R") or {}, r.get("mismatch_R_mcse") or {}
        for p in priors:
            if ms.get(p) is not None and r["nature"] != p:
                by[(kind_of(r), g, p)].setdefault(r["D"], {})[r["nature"]] = (float(ms[p]), float(se.get(p) or 0.0))
    out: dict = defaultdict(dict)
    for (kind, g, p), per_D in by.items():
        if set(per_D) != set(Ds):
            continue
        common = set.intersection(*(set(v) for v in per_D.values()))
        if not common:
            continue
        first, last = (max((per_D[D][n] for n in common), key=lambda x: x[0]) for D in (Ds[0], Ds[-1]))
        span = Ds[-1] - Ds[0]
        out[(kind, g)][p] = [(kind, (last[0] - first[0]) / span, sqrt(first[1] ** 2 + last[1] ** 2) / span, last[0])]
    return dict(out)


def _slope_cell(xs: list[tuple]) -> str:
    """`tail_slopes`' entries for one prior over a setting's cells: one cell's slope with its
    error and its largest mismatch at the last `D`, or the ranges over several cells."""
    if not xs:
        return "—"
    if len(xs) == 1:
        _, slope, err, top = xs[0]
        return f"{slope:+.2f} ± {err:.2f} ({top:.2f})"
    sl, tops = [x[1] for x in xs], [x[3] for x in xs]
    return f"{min(sl):+.2f} to {max(sl):+.2f} ({min(tops):.2f}–{max(tops):.2f})"


def jeffreys_minus_pstar(rows: list[dict], viol: dict | None = None) -> list[tuple]:
    """`(kind, D, nature, R_N(p_J) − R_N(p*), error, read)` in the rows where neither is at home,
    outside the worlds of `p*` and its relatives: positive where `p*` does better; `read` true
    beyond two errors plus `p*`'s remaining violation in the cell (§3.7)."""
    viol = viol or {}
    pts = []
    for r in rows:
        g = ((r.get("gap_J") or {}).get("p*") or {}).get("R")
        if not g or r["nature"] == "p_J" or not _outside_relatives(r):
            continue
        m, se = float(g[0]), float(g[1])
        pts.append((kind_of(r), r["D"], r["nature"], -m, se, read(m, se, viol.get((cell_of(r), "p*"), 0.0)) != "tie"))
    return pts


def pair_readings(rows: list[dict], a: str, b: str, S: str, viol: dict, margin: float = 0.0) -> dict:
    """`S(a) − S(b)` per `(cell kind, group, D band)`, where neither is at home, read beyond two
    errors plus the builds' violations and `margin` (`noise_margin`)."""
    out: dict = defaultdict(_blank)
    for r in rows:
        g = (r.get("gap_pair", {}).get(f"{a}|{b}") or {}).get(S)
        if not g or r["nature"] in (a, b):
            continue
        extra = viol.get((cell_of(r), a), 0.0) + viol.get((cell_of(r), b), 0.0) + margin
        out[(kind_of(r), group_of(r), band(r))][read(g[0], g[1], extra)] += 1
    return out


BUDGET_GAPS = {"gap_coarse": ("p*_N/10", "`p*` − `p*_{N/10}`"), "gap_fine": ("p*_10N", "`p*` − `p*_{10N}`")}


def budget_readings(rows: list[dict], key: str, S: str, viol: dict) -> dict:
    """`p*` against a mis-budgeted copy (`gap_coarse`, `gap_fine`) per `(cell kind, group, D
    band)`, outside the worlds of `p*` and its two copies."""
    other = BUDGET_GAPS[key][0]
    out: dict = defaultdict(_blank)
    for r in rows:
        g = (r.get(key) or {}).get(S)
        if not g or r["nature"] in ("p*", "p*_N/10", "p*_10N"):
            continue
        extra = viol.get((cell_of(r), "p*"), 0.0) + viol.get((cell_of(r), other), 0.0)
        out[(kind_of(r), group_of(r), band(r))][read(g[0], g[1], extra)] += 1
    return out


FALLOFF = {"hypercone/base": 1.0, "hypercone/twin": 1.0, "hypercone/nested": 0.5, "hypercone/falloff0.1": 0.1,
           **{k: 1.0 for k in TIER2B_KINDS if k.startswith(("hypercone/sigma", "hypercone/N", "hypercone/taper"))},
           "hypercone/falloff0.5": 0.5, "hypercone/nested_falloff0.1": 0.1}
"""The cones' fall-off `phi` per cell kind, against which a loss to `p_ref` is read (§3.7)."""


def pref_label(kind: str, ranking: str) -> str:
    """Item 7's `p_ref` column: the ranking in exp-decay; in the cones `= p_U` at the cone's
    fall-off, where it is read off `p_U`; elsewhere (the curvature cells) built."""
    if ranking != "p_ref":
        return f"{ranking} first"
    return f"`= p_U` (φ = {FALLOFF[kind]:g})" if kind in FALLOFF else "built"


def tier_label(prov: dict, rows: list[dict] | None = None) -> str:
    """The tier a table holds, by its parts. A table holds every part whose cells match the run's
    labels, whichever part's run assembled it, so tier 2's parts are read off its rows' kinds;
    without rows, the run's part (`2a`)."""
    if rows and int(prov.get("tier", 0)) == 2:
        return " and ".join(sorted({"2b" if kind_of(r) in TIER2B_KINDS else "2a" for r in rows}))
    return str(prov.get("part") or int(prov.get("tier", 0)))


def _pref_home(ranking: str, kind: str) -> tuple[str, ...]:
    """The worlds where the `p_ref` of ranking key `ranking` is at home in cell kind `kind`: its
    own, and in the cones with the curvature knob off (`FALLOFF`'s kinds), where `p_ref = p_U`
    and is read off it (§3.5), `p_U`'s too. The curvature cells build `p_ref`, so there `p_U`'s
    world is read like any other (result red team, F2)."""
    if ranking != "p_ref":
        return (f"p_ref[{ranking}]",)
    return ("p_ref", "p_U") if kind in FALLOFF else ("p_ref",)


def pref_readings(rows: list[dict], viol: dict) -> dict:
    """Item 7: `delta_R_pref = R_N(p*) - R_N(p_ref)` per `(cell kind, ranking, D)`, in every
    row where neither is at home (§3.5, §3.7), with `p*`'s remaining violation in the cell added
    to the errors (`p_ref`'s builds are quadratures, with none)."""
    out: dict = defaultdict(_blank)
    for r in rows:
        if r["nature"] == "p*":
            continue
        for ranking, g in (r.get("delta_R_pref") or {}).items():
            if r["nature"] in _pref_home(ranking, kind_of(r)):
                continue
            out[(kind_of(r), ranking, r["D"])][read(g[0], g[1], viol.get((cell_of(r), "p*"), 0.0))] += 1
    return out


def ranking_agreement(rows: list[dict], viol: dict) -> dict:
    """§3.7: in exp-decay, per row outside `p*`'s world and every compared `p_ref`'s, whether
    `p*` leads `p_ref` under all the cell's rankings, some, or none; per cell kind."""
    out: dict = defaultdict(lambda: {"all": 0, "some": 0, "none": 0})
    for r in rows:
        d = r.get("delta_R_pref") or {}
        if len(d) < 2 or r["nature"] == "p*" or any(r["nature"] in _pref_home(k, kind_of(r)) for k in d):
            continue
        extra = viol.get((cell_of(r), "p*"), 0.0)
        n = sum(read(g[0], g[1], extra) == "ahead" for g in d.values())
        out[kind_of(r)]["all" if n == len(d) else "none" if n == 0 else "some"] += 1
    return dict(out)


def pooled(rd: dict, b: str = "D≥2", relatives: bool | None = None) -> dict:
    """Readings summed over the cell kinds of tiers 0–2a in band `b`. 2b's kinds stay out: their
    cast holds `p*` but not the other protagonists, so pooling them would count `p*` over cells
    the others are not in; they are read per kind (item 10). `relatives` True keeps only the
    worlds of `p*` and its relatives, False every other group, None all (red team m1)."""
    c = Counter()
    for k, v in rd.items():
        in_rel = k[1] == "worlds of p* and its relatives"
        if k[2] == b and k[0] not in TIER2B_KINDS and (relatives is None or in_rel == relatives):
            c.update(v)
    return {"ahead": c["ahead"], "tie": c["tie"], "behind": c["behind"]}


def _abt(c: dict) -> str:
    return f"{c['ahead']} / {c['tie']} / {c['behind']}"


def best_away(row: dict) -> str:
    m = {p: v for p, v in row["mismatch_R"].items() if p != row["nature"]}
    return min(m, key=m.get)


# ----------------------------------------------------------------------------- helpers

def _priors(rows: list[dict], S: str | None = None) -> list[str]:
    """The cast present in `rows`, in `PRIOR_ORDER`; with a score `S`, those shown on it."""
    return [p for p in PRIOR_ORDER if (S is None or shown(p, S)) and any(p in r["mismatch_R"] for r in rows)]


def _vmax(rows: list[dict], S: str) -> float:
    """The largest mismatch away from home among the priors shown on `S`: the top of the
    colour scale."""
    return max(v for r in rows for p, v in r[f"mismatch_{S}"].items() if p != r["nature"] and shown(p, S))


def _scores(rows: list[dict]) -> list[str]:
    return ["R"] + (["r"] if any(r.get("r_mean") for r in rows) else [])


def _pm(m: float, se: float, nd: int = 2) -> str:
    """`m ± se`, with a third decimal on an error below 0.01 so that it does not print as 0."""
    return f"{m:.{nd}f} ± {se:.{nd if se >= 10 ** -nd else nd + 1}f}"


def _cells(rows: list[dict]) -> dict:
    """kind -> D -> nature -> row."""
    out: dict = defaultdict(lambda: defaultdict(dict))
    for r in rows:
        out[kind_of(r)][r["D"]][r["nature"]] = r
    return out


def nested_tracks(rows: list[dict]) -> dict:
    """Item 4: `(kind, nature) -> {D: row}` for each of `NESTED_PANELS` in the table, in its order."""
    cells = _cells(rows)
    out = {}
    for kind, nat, _ in NESTED_PANELS:
        track = {D: cells[kind][D][nat] for D in sorted(cells[kind]) if nat in cells[kind][D]} if kind in cells else {}
        if track:
            out[(kind, nat)] = track
    return out


def _kinds(rows: list[dict]) -> list[str]:
    """The table's cell kinds in `KINDS`' order. A kind with no entry there raises: the report
    would otherwise leave its cells out without a word, as it did 2b's (2026-12-06)."""
    present = {kind_of(r) for r in rows}
    unknown = sorted(present - KINDS.keys())
    if unknown:
        raise ValueError(f"cell kinds with no entry in report.KINDS: {unknown}")
    return [k for k in KINDS if k in present]


def _slug(kind: str) -> str:
    return kind.replace("/", "_").replace(".", "")


def heatmap_file(kind: str, S: str, part: str = "") -> str:
    """The heat map's file name, with its part when the map is split (`heatmap_parts`); the
    score is spelt out, since `r` and `R` name one file on a case-insensitive file system
    (macOS)."""
    return f"mismatch_{'cumulative' if S == 'R' else 'one_step'}_{_slug(kind)}{'_' + part if part else ''}.png"


PANEL_COLUMNS: float = 30.0
"""Heat-map columns across one figure: a map takes this over a panel's width in panels a row
(one to four), so a figure of eleven priors shows two panels a row, not four."""
MAX_PANEL_ROWS: int = 3
"""A heat map with more rows of panels than this is split into one figure per group of
natures, so each reads at page width (MB, 2026-12-03)."""
HEATMAP_PARTS: tuple[tuple[str, str], ...] = (
    ("relatives", "Worlds of `p*` and its relatives"), ("round_robin", "The other priors' worlds"),
    ("other", "Nested and stress natures"))


def _heatmap_columns(priors: list[str]) -> tuple[list[float], float]:
    """Each prior's column position in a panel, with a gap between groups, and the width."""
    xs, x, prev = [], 0.0, None
    for p in priors:
        g = next(k for k, v in PRIOR_GROUPS.items() if p in v)
        if prev is not None and g != prev:
            x += 0.35
        xs.append(x)
        x += 1.0
        prev = g
    return xs, xs[-1] + 1.0


def heatmap_parts(natures: list[str], priors: list[str]) -> list[tuple[str, str, list[str], int]]:
    """A heat map's figures: `(part, caption, natures, panels a row)`, one part named `""` when
    the map fits in `MAX_PANEL_ROWS` rows of panels, else one per group of natures
    (`HEATMAP_PARTS`, after §3.7's groups)."""
    ncol = max(1, min(4, int(PANEL_COLUMNS // _heatmap_columns(priors)[1])))
    order = _nature_order(set(natures))
    if -(-len(order) // ncol) <= MAX_PANEL_ROWS:
        return [("", "", order, min(ncol, len(order)))]

    def part(n: str) -> str:
        g = group_of({"nature": n})
        return "relatives" if g == "worlds of p* and its relatives" else ("round_robin" if g == "round robin" else "other")

    out = []
    for slug, caption in HEATMAP_PARTS:
        ns = [n for n in order if part(n) == slug]
        if ns:
            out.append((slug, caption, ns, min(ncol, len(ns))))
    return out


def _cells_provenance(prov: dict) -> str:
    """A sentence on where the cells were computed, when that differs from the run's head: a
    reused cell may come from an earlier commit, or uncommitted code, with the same source
    and cell hashes (its label says so)."""
    heads = {(c.get("git_head", "")[:7], bool(c.get("git_dirty"))) for c in prov.get("cells", {}).values()}
    if heads == {(prov["git_head"][:7], bool(prov["git_dirty"]))}:
        return ""
    where = ", ".join(f"`{h}`" + (" with uncommitted changes" if d else "") for h, d in sorted(heads))
    return (f" Its cells were computed at {where}, under the same source and cell hashes as `{prov['git_head'][:7]}`, "
            "so the code is the same (`run.py`, *Reuse*).")


def pending_items_markdown(tier: int = 0) -> str:
    def why(s: str) -> str:
        s = s[len("pending: "):]
        return s[0].upper() + s[1:]

    return "\n".join(f"## {k}. {t}\n\nPending. {why(s)}.\n" for k, (t, s) in enumerate(ITEMS, 1)
                     if s.startswith("pending") and not (tier >= 1 and k in TIER1_FILLS)
                     and not (tier >= 2 and k in TIER2_FILLS))


def _nature_order(natures: set) -> list[str]:
    own = [p for p in PRIOR_ORDER if p in natures]
    return own + sorted(n for n in natures if n not in own)


def _nature_title(n: str) -> str:
    if ":" in n:
        kind, name = n.split(":", 1)
        return f"{name.replace('_', ' ')} ({kind})"
    return f"{n}'s world"


STYLE = {"p*": ("#1d4e9e", "o", "-"), "p_proj": ("#3d9be9", "P", "-"), "p_lat": ("#8e44c9", "v", "-"),
         "p_LN^*": ("#d14f9a", "X", "-"), "p_J": ("#eb6834", "s", "-"), "p_U": ("#1baf7a", "^", "--"),
         "p_LN": ("#0a6e3a", "D", "--")}
"""Colour, marker and line style per prior: a hue family per group (cool hues for the
budget-conscious priors, orange for Jeffreys, greens for the privileged ones), checked with
the dataviz validator over all pairs (normal-vision floor 15.7; colour-blind separation 7.0, in
the band that needs the secondary encodings: a marker per prior, a line style per group)."""


def _plt():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    return plt


def _tidy(ax) -> None:
    ax.grid(axis="y", color="#e1e0d9", linewidth=1)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)


# ----------------------------------------------------------------------------- figures

def _cell_colour(v: float, S: str, vmax: float, plt):
    """Blue on a square-root scale up to `CUT[S]`, red on a log scale above it."""
    from matplotlib.colors import LogNorm, PowerNorm

    cut = CUT[S]
    if v <= cut:
        x = PowerNorm(0.5, vmin=0.0, vmax=cut)(max(v, 0.0))
        return plt.get_cmap("Blues")(0.05 + 0.8 * float(x)), float(x) > 0.6
    x = LogNorm(vmin=cut, vmax=max(vmax, cut * 1.01))(v)
    return plt.get_cmap("Reds")(0.35 + 0.6 * float(x)), float(x) > 0.35


def kind_heatmap_parts(rows: list[dict], kind: str, S: str) -> list[tuple[str, str, list[str], int]]:
    """`heatmap_parts` for one cell kind and score of the table."""
    natures = sorted({r["nature"] for r in rows if kind_of(r) == kind})
    return heatmap_parts(natures, _priors([r for r in rows if kind_of(r) == kind], S))


def figure_mismatch_by_nature(rows: list[dict], path: Path, kind: str, S: str = "R",
                              natures: list[str] | None = None, ncol: int | None = None, caption: str = "") -> None:
    """Item 2's heat maps for one cell kind and score, one per nature (`natures`, by default
    all; `ncol` panels a row, by default `heatmap_parts`'): the agent's `D` in rows,
    priors in columns in their three groups. Below `CUT[S]` the mismatch is blue on a
    square-root scale; above it, red on a log scale. Home cells are grey. Outlines: orange, the
    lowest mismatch away from home; yellow, within two errors of it (the errors combined as
    if independent, which overstates them under common random numbers); green, the best prior
    without privileged information, where a privileged one is the lowest. † marks a mismatch
    beyond the cap."""
    plt = _plt()
    from matplotlib.colors import LogNorm, PowerNorm
    from matplotlib.patches import Rectangle

    cells = _cells(rows)
    vmax = _vmax(rows, S)
    Ds = sorted(cells[kind])
    ps = _priors([r for r in rows if kind_of(r) == kind], S)
    if natures is None:
        natures = _nature_order({n for D in cells[kind] for n in cells[kind][D]})
    if ncol is None:
        ncol = heatmap_parts(natures, ps)[0][3]
    xs, width = _heatmap_columns(ps)
    nrow = -(-len(natures) // ncol)
    fig, axes = plt.subplots(nrow, ncol, figsize=(0.55 * width * ncol + 1.6, 0.42 * len(Ds) * nrow + 1.0 * nrow),
                             squeeze=False, constrained_layout=True)
    for j, ax in enumerate(axes.flat):
        if j >= len(natures):
            ax.axis("off")
            continue
        nat = natures[j]
        ax.set_xlim(-0.5, width - 0.5)
        ax.set_ylim(len(Ds) - 0.5, -0.5)
        for a, D in enumerate(Ds):
            r = cells[kind][D].get(nat)
            if r is None:
                continue
            vals, ses = mm(r, S)
            away = {p: vals[p] for p in ps if p != nat and p in vals}
            best = min(away, key=away.get) if away else None
            close = {p for p in away if p != best and away[p] - away[best] <= Z_READ * sqrt(ses[p] ** 2 + ses[best] ** 2)}
            deploy = None
            if best in PRIVILEGED:
                dep = {p: v for p, v in away.items() if p not in PRIVILEGED}
                deploy = min(dep, key=dep.get) if dep else None
            for xb, p in zip(xs, ps):
                if p not in vals:
                    continue
                if p == nat:
                    ax.add_patch(Rectangle((xb - 0.5, a - 0.5), 1, 1, facecolor="#e1e0d9", edgecolor="white", lw=2))
                    ax.text(xb, a, "home", ha="center", va="center", fontsize=6.5, color="#52514e")
                    continue
                v = vals[p]
                colour, dark = _cell_colour(v, S, vmax, plt)
                ax.add_patch(Rectangle((xb - 0.5, a - 0.5), 1, 1, facecolor=colour, edgecolor="white", lw=2))
                dagger = "†" if S == "R" and (r.get("beyond_cap") or {}).get(p) else ""
                ax.text(xb, a, f"{v:.2f}{dagger}", ha="center", va="center", fontsize=6.5,
                        color="white" if dark else "#0b0b0b")
                edge = "#eb6834" if p == best else ("#1f9e3a" if p == deploy else ("#f2c200" if p in close else None))
                if edge:
                    ax.add_patch(Rectangle((xb - 0.42, a - 0.42), 0.84, 0.84, fill=False, edgecolor=edge, lw=1.8))
        ax.set_xticks(xs, ps, fontsize=7, rotation=45)
        ax.set_yticks(range(len(Ds)), [f"D={D}" for D in Ds], fontsize=7)
        ax.tick_params(length=0)
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.set_title(_nature_title(nat), fontsize=8.5)
    blue = plt.cm.ScalarMappable(norm=PowerNorm(0.5, vmin=0.0, vmax=CUT[S]), cmap=plt.get_cmap("Blues"))
    cb1 = fig.colorbar(blue, ax=axes, shrink=0.45, pad=0.01, aspect=18)
    cb1.set_label(f"≤ {CUT[S]:g} nats", fontsize=7.5)
    cb1.ax.tick_params(labelsize=7)
    if vmax > CUT[S]:
        red = plt.cm.ScalarMappable(norm=LogNorm(vmin=CUT[S], vmax=vmax), cmap=plt.get_cmap("Reds"))
        cb2 = fig.colorbar(red, ax=axes, shrink=0.45, pad=0.01, aspect=18)
        cb2.set_label(f"> {CUT[S]:g} nats (log)", fontsize=7.5)
        cb2.ax.tick_params(labelsize=7)
    part = f" ({caption.replace('`', '').lower()})" if caption else ""
    fig.suptitle(f"{SHORT[kind]}{part}: mismatch on {S}_N.  Outlines: orange best away from home, yellow within two "
                 "errors of it, green best without privileged information", fontsize=8.5)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=140)
    plt.close(fig)


def figure_mismatch_vs_D(rows: list[dict], path: Path) -> None:
    """§6.1's `mismatch_vs_D.png`: each prior's mismatch against the agent's `D` on every
    track of `NESTED_PANELS`, one block of panels per score, two errors as bars; on the cone's natures,
    Jeffreys' `R_N` loss from θ1 alone, dashed. The mis-budgeted copies of `p*` are in the
    budget figure."""
    plt = _plt()
    tracks = nested_tracks(rows)
    titles = {(k, n): t for k, n, t in NESTED_PANELS}
    Ss = _scores(rows)
    ncol = max(1, min(3, len(tracks)))
    per = max(1, -(-len(tracks) // ncol))  # rows of panels per score
    fig, axes = plt.subplots(per * len(Ss), ncol, figsize=(3.7 * ncol, 3.4 * per * len(Ss)), squeeze=False,
                             constrained_layout=True)
    for i, S in enumerate(Ss):
        for j in range(len(tracks), per * ncol):
            axes[i * per + j // ncol][j % ncol].set_visible(False)
        for j, ((kind, nat), trk) in enumerate(tracks.items()):
            ax, title = axes[i * per + j // ncol][j % ncol], titles[(kind, nat)]
            Ds = sorted(trk)
            track = [trk[D] for D in Ds]
            series = [p for p in _priors(track, S) if p in STYLE]
            for k, p in enumerate(series):
                c, mk, ls = STYLE[p]
                dx = 0.07 * (k - (len(series) - 1) / 2)  # dodge, so that coinciding points stay visible
                ax.errorbar([D + dx for D in Ds], [r[f"mismatch_{S}"][p] for r in track],
                            yerr=[2 * r[f"mismatch_{S}_mcse"][p] for r in track], color=c, marker=mk, markersize=5,
                            linewidth=1.6, linestyle=ls, capsize=2, label=p, alpha=0.95)
            if S == "R" and nat in NESTED_HALVES:
                a, b = NESTED_HALVES[nat]
                ax.plot(Ds, [theta1_kl(a, b, D) for D in Ds], color=STYLE["p_J"][0], linestyle=":", linewidth=1.4,
                        label="p_J from θ1 alone")
            ax.set_title(f"{title}: {S}_N", fontsize=10)
            ax.set_xlabel("agent's D")
            ax.set_xticks(Ds)
            _tidy(ax)
        for k in range(per):
            axes[i * per + k][0].set_ylabel(f"mismatch on {S}_N (nats)")
    handles, labels = [], []
    for ax in axes.flat:
        for h, lab in zip(*ax.get_legend_handles_labels()):
            if lab not in labels:
                handles.append(h)
                labels.append(lab)
    fig.legend(handles, labels, loc="outside upper center", ncol=len(labels), frameon=False, fontsize=9)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=140)
    plt.close(fig)


def figure_budget_value(rows: list[dict], path: Path) -> None:
    """§6.1's `budget_value.png`: `p*`'s gaps to `p*_{N/10}`, to `p*_{10N}` and to Jeffreys
    (the budget taken as infinite) against `D`, one panel per cell kind and score: the mean
    over the cell's rows outside the worlds of `p*` and its relatives and of Jeffreys, which §3's
    table counts apart (result red team m1), two errors as bars. Below zero, `p*` does better."""
    plt = _plt()
    kinds = [k for k in ("exp_decay/base", "exp_decay/twin", "hypercone/base", "hypercone/twin", "hypercone/nested")
             if any(kind_of(r) == k for r in rows)]
    Ss = _scores(rows)
    lines = [("gap_coarse", None, "p* − p*_{N/10}", "#6fb6f0"), ("gap_fine", None, "p* − p*_{10N}", "#1d4e9e"),
             ("gap_J", "p*", "p* − p_J", "#eb6834")]
    """The copies of `p*` in two blues of the budget-conscious family, Jeffreys in its orange
    (validator: all pairs pass)."""
    fig, axes = plt.subplots(len(Ss), len(kinds), figsize=(2.6 * len(kinds) + 0.6, 3.0 * len(Ss)), squeeze=False,
                             constrained_layout=True)
    for i, S in enumerate(Ss):
        for j, kind in enumerate(kinds):
            ax = axes[i][j]
            ax.axhline(0, color="#c3c2b7", linewidth=1)
            by_D = defaultdict(list)
            for r in rows:
                if kind_of(r) == kind and r["nature"] != "p_J" and _outside_relatives(r):
                    by_D[r["D"]].append(r)
            Ds = sorted(by_D)
            for key, sub, label, color in lines:
                xs, ys, es = [], [], []
                for D in Ds:
                    gs = [((r.get(key) or {}).get(sub) or {}).get(S) if sub else (r.get(key) or {}).get(S) for r in by_D[D]]
                    gs = [g for g in gs if g]
                    if gs:  # a D with no gap is left out of the line, not drawn as a NaN (IR-3)
                        xs.append(D)
                        ys.append(sum(g[0] for g in gs) / len(gs))
                        es.append(2 * sqrt(sum(g[1] ** 2 for g in gs)) / len(gs))
                mk = {"gap_coarse": "v", "gap_fine": "^", "gap_J": "s"}[key]
                ax.errorbar(xs, ys, yerr=es, color=color, marker=mk, markersize=4.5, linewidth=1.6, capsize=2, label=label)
            ax.set_title(f"{SHORT[kind]}: {S}_N", fontsize=9)
            ax.set_xticks(Ds)
            ax.set_xlabel("D")
            _tidy(ax)
        axes[i][0].set_ylabel("mean gap (nats)")
    h, lab = axes[0][0].get_legend_handles_labels()
    fig.legend(h, lab, loc="outside upper center", ncol=3, frameon=False, fontsize=9)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=140)
    plt.close(fig)


KIND_MARKER = {"exp_decay": "o", "hypercone/base": "s", "hypercone/twin": "s", "hypercone/nested": "D",
               "hypercone/curv0.25": "^", "hypercone/curv0.5": "v"}
"""The tails figure's first panel: one colour (`p*`'s), the cell kind by marker, twins with
their base cell (on `R_N` they replicate it)."""


def _kind_marker(kind: str) -> str:
    return KIND_MARKER.get(kind, KIND_MARKER.get(kind.split("/")[0], "o"))


def tail_panels(t: dict) -> list[tuple[str, str | None]]:
    """`tails.png`'s panels after the first: `TAIL_PANELS` in the table, then every other kind
    but a twin (drawn on its base cell's panel) and 2b's one-knob kinds (`TIER2B_KINDS`)."""
    named = {x for pr in TAIL_PANELS for x in pr}
    return [(b, tw) for b, tw in TAIL_PANELS if b in t] + [
        (k, k.replace("/base", "/twin")) for k in sorted(t)
        if k not in named and "/twin" not in k and k not in TIER2B_KINDS]


def figure_tails(rows: list[dict], path: Path, viol: dict | None = None) -> None:
    """§6.1's `tails.png`: Jeffreys' `R_N` minus `p*`'s against `D` in the rows outside the
    relatives' worlds, filled where read; then, one panel per cell kind, each prior's largest
    mismatch there against `D`, two errors as bars, the twin's as open markers."""
    plt = _plt()
    t = {k: v for k, v in tails(rows).items() if k not in TIER2B_KINDS}
    panels = tail_panels(t)
    ncol = 3
    nrow = (len(panels) + 1 + ncol - 1) // ncol
    fig, axes = plt.subplots(nrow, ncol, figsize=(3.7 * ncol, 3.1 * nrow), squeeze=False, constrained_layout=True)
    flat = list(axes.flat)
    ax = flat[0]
    ax.axhline(0, color="#c3c2b7", linewidth=1)
    pts = [p for p in jeffreys_minus_pstar(rows, viol) if p[0] not in TIER2B_KINDS]
    kinds = sorted({k for k, *_ in pts})
    blue = STYLE["p*"][0]
    for i, kind in enumerate(kinds):
        dx = 0.09 * (i - (len(kinds) - 1) / 2)
        sel = [p for p in pts if p[0] == kind]
        for filled in (True, False):
            s = [p for p in sel if p[5] == filled]
            if s:
                ax.scatter([p[1] + dx for p in s], [p[3] for p in s], marker=_kind_marker(kind), s=26,
                           facecolor=blue if filled else "white", edgecolor=blue, linewidth=1.1, zorder=3)
    Ds_all = sorted({p[1] for p in pts})
    ax.set_xticks(Ds_all)
    ax.set_xlabel("agent's D")
    ax.set_ylabel("p_J's R_N − p*'s (nats)")
    ax.set_title("Jeffreys minus p*: above 0, p* does better", fontsize=9)
    _tidy(ax)
    from matplotlib.lines import Line2D
    seen = []
    for kind in kinds:
        base = kind.replace("/twin", "/base")
        lab = SHORT.get(base, base)
        if lab not in [s.get_label() for s in seen]:
            seen.append(Line2D([], [], marker=_kind_marker(kind), linestyle="", color=blue, markersize=5, label=lab))
    seen.append(Line2D([], [], marker="o", linestyle="", markerfacecolor="white", markeredgecolor=blue, markersize=5,
                       label="tie (within 2 errors)"))
    ax.legend(handles=seen, fontsize=7, frameon=False, loc="upper left")
    ymax = max(v[0] + 2 * v[1] for k in t.values() for p in k.values() for v in p.values())
    for ax, (kind, twin) in zip(flat[1:], panels):
        series = [p for p in TAIL_PRIORS if p in t[kind]]
        for j, p in enumerate(series):
            c, mk, ls = STYLE[p]
            dx = 0.06 * (j - (len(series) - 1) / 2)
            Ds = sorted(t[kind][p])
            ax.errorbar([D + dx for D in Ds], [t[kind][p][D][0] for D in Ds], yerr=[2 * t[kind][p][D][1] for D in Ds],
                        color=c, marker=mk, markersize=5, linewidth=1.6, linestyle=ls, capsize=0, label=p)
            if twin and twin in t and p in t[twin]:
                Dt = sorted(t[twin][p])
                ax.scatter([D + dx + 0.03 for D in Dt], [t[twin][p][D][0] for D in Dt], marker=mk, s=30,
                           facecolor="white", edgecolor=c, linewidth=1.1, zorder=3)
        ax.set_ylim(0, ymax * 1.05)
        ax.set_xticks(sorted({D for p in series for D in t[kind][p]}))
        ax.set_xlabel("agent's D")
        ax.set_title(SHORT.get(kind, kind) + (" (open: twin)" if twin and twin in t else ""), fontsize=9)
        _tidy(ax)
    for i in range(1, len(panels) + 1):
        if i == 1 or i % ncol == 0:
            flat[i].set_ylabel("largest mismatch on R_N (nats)")
    for ax in flat[len(panels) + 1:]:
        ax.set_visible(False)
    handles, labels = [], []
    for ax in flat[1:len(panels) + 1]:
        for h, lab in zip(*ax.get_legend_handles_labels()):
            if lab not in labels:
                handles.append(h)
                labels.append(lab)
    fig.legend(handles, labels, loc="outside upper center", ncol=len(labels), frameon=False, fontsize=9)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=140)
    plt.close(fig)


# ---- the summary's practical reading (MB, 2026-12-06)

PRACTICAL_RHO: float = 0.2
PRACTICAL_FLOOR: float = 0.05
"""The summary's practical reading (MB, 2026-12-06: close calls are ties, since a practical
algorithm's approximation errors would swamp them). A gap counts when it exceeds two Monte-Carlo
errors plus any unconverged build's violation, a fifth of the larger of the two losses, and
0.05 nats; otherwise it is a tie. The fraction scales with the loss; the floor keeps hundredths
of a nat ties. On `r_N` the floor, not the fraction, makes the ties: in 208 of its 245 readings
against Jeffreys both losses are under 0.25 nats, where a fifth of the larger is below the floor
(result red team F5). Both values are Claude's, confirmed by MB (2026-12-06)."""
READINGS_SPEC: str = "d633428"
"""The spec commit whose rules the readings follow (result red team m10): §3.7's few-rates
reading (red team F1), on top of §6.4's rule for `p_proj` (`4f8d098`). Later commits to the
spec change no rule: MB's review of §2–§6 and the removal of the red marking."""
READING_GUIDE: str = (
    "**Reading guide** (details in spec 002).\n\n"
    "- *Models.* Exp-decay predicts data as a sum of `D` decaying exponentials, one rate per parameter; the cone is a "
    "synthetic model whose cross-section narrows toward a tip, its directions falling off in width "
    "([§4.1](../../specs/002-foreign-q-prediction.md#41-model-families)).\n"
    "- *Cells.* A cell is one model at one `D` with its knobs set: the noise `σ` and the number of observations `N`, "
    "the window's box in exp-decay, and the fall-off, taper and curvature of the cone; a cell kind is one setting of "
    "the knobs across `D` ([§5.4](../../specs/002-foreign-q-prediction.md#54-sweep-design)).\n"
    "- *Natures.* A nature is the law that draws the true parameters: each candidate prior's own world (the round "
    "robin), with the worlds of `p*` and its relatives, built from its construction, read apart; the nested natures, "
    "which leave some of the agent's directions unused (few rates in exp-decay, the cone's thin or thick half); and the "
    "stress natures ([§2.3](../../specs/002-foreign-q-prediction.md#23-the-natures)).\n"
    "- *Scores.* `R_N` is the log loss of predicting all `N` observations, `p*`'s home score, and `r_N` that of "
    "predicting one more after `N`; a mismatch is a prior's loss in excess of nature's own prior's "
    "([§2.1](../../specs/002-foreign-q-prediction.md#21-the-scores-cumulative-and-one-step-held-out-log-loss)).\n"
    "- *Rows.* A row is one nature in one cell, and counts are over rows: a setting repeated by a twin cell, or by "
    "another cell at the same `σ/√N`, counts once per repeat.\n"
    "- *Readings.* A gap between two priors counts beyond its widened Monte-Carlo errors, a fifth of the larger loss "
    "and 0.05 nats, and is a tie otherwise; *beyond the cap* marks a loss above `C_N`, the most `p*` can lose "
    "([§3.7](../../specs/002-foreign-q-prediction.md#37-falsification)).\n"
)
"""The report's objects, one sentence each, for a reader who has not read the spec (red team m2)."""
SUMMARY_MD: str = "SUMMARY.md"
"""The summary's prose, beside the report: Claude's reading of one table, stamped with it."""
SUMMARY_SETTINGS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Exp-decay, finer than base (`σ/√N` = 0.035–0.07)",
     ("exp_decay/N8", "exp_decay/N4", "exp_decay/sigma0.05", "exp_decay/N2")),
    ("Exp-decay, base (`σ/√N` = 0.1)", ("exp_decay/base", "exp_decay/twin")),
    ("Exp-decay, coarser (`σ/√N` = 0.2, 0.4)", ("exp_decay/sigma0.2", "exp_decay/sigma0.4")),
    ("Exp-decay, the window's box", ("exp_decay/matched",)),
    ("Square cone, every `σ/√N` (0.35–4)", ("hypercone/base", "hypercone/twin", "hypercone/sigma0.5", "hypercone/sigma2",
                                           "hypercone/sigma4", "hypercone/N2", "hypercone/N4", "hypercone/N8")),
    ("Fall-off cones (`φ` = ½, 0.1)", ("hypercone/falloff0.5", "hypercone/falloff0.1", "hypercone/nested",
                                       "hypercone/nested_falloff0.1")),
    ("Square cone, taper ½", ("hypercone/taper0.5",)),
    ("Square cone, taper 0 (Jeffreys is the uniform)", ("hypercone/taper0",)),
    ("Curvature cells (`κ` = ½, ¼)", ("hypercone/curv0.5", "hypercone/curv0.25")),
)
"""The summary's rows: settings that read alike, pooled."""
SUMMARY_RIVALS: tuple[tuple[str, str, str], ...] = (
    ("p_J", "R", "Jeffreys"), ("p_U", "R", "the uniform: the frame"), ("p_ref", "R", "`p_ref`: the ordering"),
    ("p_J", "r", "Jeffreys, on `r_N`"))
SEPARATION: tuple[tuple[str, str], ...] = (
    ("p_proj", "R"), ("p_proj", "r"), ("p_LN^*", "R"), ("p_LN^*", "r"), ("p_lat", "r"), ("p*_10N", "R"), ("p*_N/10", "R"))
SEPARATION_FAMILIES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("exp-decay", ("exp_decay/base", "exp_decay/twin")),
    ("square and fall-off cones", ("hypercone/base", "hypercone/twin", "hypercone/nested")),
    ("curvature cells", ("hypercone/curv0.5", "hypercone/curv0.25")))
"""The cells whose cast holds the other budget-conscious priors: tier 1's."""


def practical(m: float, se: float, stake: float, extra: float = 0.0, floor: float = PRACTICAL_FLOOR) -> str:
    """The summary's reading of a gap `m ± se` (negative: the first prior does better), with
    `stake` the larger of the two losses (`PRACTICAL_RHO`, `PRACTICAL_FLOOR`)."""
    t = max(Z_READ * se + extra, PRACTICAL_RHO * stake, floor)
    return "ahead" if m < -t else "behind" if m > t else "tie"


def _summary_rows(rows: list[dict], kinds: tuple[str, ...]) -> list[dict]:
    return [r for r in rows if kind_of(r) in kinds and r["D"] >= 2 and group_of(r) != "worlds of p* and its relatives"]


def summary_readings(r: dict, rival: str, S: str, viol: dict, floor: float = PRACTICAL_FLOOR,
                     margin: float = 0.0) -> list[str]:
    """`p*` against `rival` in row `r`, practically read: Jeffreys through `gap_J`; `p_ref` once
    per ranking through `delta_R_pref` (`R_N` only), read off `p_U` in the cones; any other prior
    through `gap_pair`, or the difference of mismatches with the errors in quadrature
    (conservative: the draws are shared). None where either prior is at home."""
    mm, se, n = r[f"mismatch_{S}"], r[f"mismatch_{S}_mcse"], r["nature"]
    extra = viol.get((cell_of(r), "p*"), 0.0) + margin
    if n == "p*" or "p*" not in mm:
        return []
    if rival == "p_ref":
        out = []
        for key, g in ((r.get("delta_R_pref") or {}).items() if S == "R" else ()):
            q = f"p_ref[{key}]" if key != "p_ref" else ("p_ref" if "p_ref" in mm else "p_U")
            if n not in _pref_home(key, kind_of(r)):
                out.append(practical(g[0], g[1], max(mm["p*"], mm.get(q, 0.0)), extra, floor))
        return out
    if n == rival or rival not in mm:
        return []
    g = ((r.get("gap_J") or {}).get("p*") or {}).get(S) if rival == "p_J" else \
        ((r.get("gap_pair") or {}).get(f"p*|{rival}") or {}).get(S)
    if not g:
        g = (mm["p*"] - mm[rival], sqrt(se["p*"] ** 2 + se[rival] ** 2))
    extra += viol.get((cell_of(r), rival), 0.0)
    return [practical(g[0], g[1], max(mm["p*"], mm[rival]), extra, floor)]


def summary_counts(rows: list[dict], kinds: tuple[str, ...], rival: str, viol: dict, S: str = "R",
                   floor: float = PRACTICAL_FLOOR, margin: float = 0.0) -> dict:
    """`p*` against `rival` over a setting's rows at `D ≥ 2`, outside the worlds of `p*` and its
    relatives (a lead there is built in, §3.7): ahead / tie / behind, practically read."""
    c = Counter(x for r in _summary_rows(rows, kinds) for x in summary_readings(r, rival, S, viol, floor, margin))
    return {"ahead": c["ahead"], "tie": c["tie"], "behind": c["behind"]}


def summary_prose(text: str, rows: list[dict], prov: dict) -> str:
    """`SUMMARY.md`'s prose, under a warning when the table it was written against (its stamp:
    rows, cells, source hash) is not this one: the prose is a reading of numbers, not computed."""
    import re

    m = re.match(r"<!-- summary of: rows=(\d+) cells=(\d+) src=(\w+) -->\n?", text)
    now = (len(rows), len({cell_of(r) for r in rows}), str(prov.get("src_hash", ""))[:12])
    body = text[m.end():] if m else text
    if m and (int(m[1]), int(m[2]), m[3]) == now:
        return body
    was = f"{m[1]} rows in {m[2]} cells, source `{m[3]}`" if m else "no stamp"
    return (f"> **This summary was written against another table** ({was}); this one has {now[0]} rows in {now[1]} "
            f"cells, source `{now[2]}`. Read it against the tables below, which are computed.\n\n" + body)


CAP_PRIORS: tuple[str, ...] = ("p*", "p_proj", "p*_10N", "p_LN^*", "p_U", "p_J", "p_LN")
"""The priors of the summary's capacity table: `p*`, the budget-conscious priors closest to it,
and the priors that know neither the budget nor `p*`'s construction."""
CODIM_KINDS: tuple[str, ...] = ("exp_decay/N8", "exp_decay/N4", "exp_decay/sigma0.05", "exp_decay/N2", "exp_decay/base")
"""The exp-decay cells at base resolution or finer (`σ/√N` = 0.035–0.1), on which the few-rates
slopes are fitted: the twin repeats the base cell, the window's box has other faces, and coarser
cells lie outside the small-noise regime the heuristic assumes."""
CODIM_PRIORS: tuple[str, ...] = ("p*", "p_LN", "p_U", "p_J")
FACE_DIM_KIND: str = "exp_decay/base"
FACE_DIM_PRIORS: tuple[str, ...] = ("p*_N/10", "p*", "p*_10N", "p_proj", "p_U", "p_J")
"""`p_lat` is left out: it is read on `r_N` only (`NOT_READ`)."""


def cap_family(kind: str) -> str:
    return "curvature cells" if kind.startswith("hypercone/curv") else "cones" if kind.startswith("hypercone") else "exp-decay"


def cap_readings(rows: list[dict]) -> dict:
    """`(family, prior) -> {n, beyond, largest}`: over rows at `D ≥ 2` outside the worlds of `p*`
    and its relatives and away from the prior's own world, the number of rows, those §3.7 labels
    beyond the cap, and the largest `R_N − C_N` as `(value, nature, kind, D)`. The cone's nested
    natures lie outside `Θ` and carry no label (§3.7), but their `R_N − C_N` counts for the largest."""
    out: dict = {}
    for r in rows:
        if r["D"] < 2 or not _outside_relatives(r) or r.get("C_N") is None:
            continue
        for p in CAP_PRIORS:
            if p not in (r.get("R_mean") or {}) or r["nature"] == p:
                continue
            c = out.setdefault((cap_family(kind_of(r)), p), {"n": 0, "beyond": 0, "largest": None})
            c["n"] += 1
            c["beyond"] += bool((r.get("beyond_cap") or {}).get(p))
            x = float(r["R_mean"][p] - r["C_N"])
            if c["largest"] is None or x > c["largest"][0]:
                c["largest"] = (x, r["nature"], kind_of(r), r["D"])
    return out


def codimension_prediction(D: int) -> tuple[float, float]:
    """The heuristic's slopes on the few-rates nature, per e-fold of `σ/√N` (the summary's
    footnote): `(D−1)/2` for a prior with positive density where the rates coincide, and
    `(D−1)(D+2)/4` for Jeffreys, whose density vanishes there as the product of the rate gaps."""
    return ((D - 1) / 2, (D - 1) * (D + 2) / 4)


def codimension_slopes(rows: list[dict]) -> dict:
    """`D -> prior -> (slope, error)`: the few-rates loss on `R_N` fitted by least squares against
    `ln(1/(σ/√N))` over `CODIM_KINDS`; the error propagates the Monte-Carlo errors alone."""
    out: dict = {}
    for D in sorted({r["D"] for r in rows}):
        sel = [r for r in rows if r["D"] == D and r["nature"] == "nested:few_rates" and kind_of(r) in CODIM_KINDS]
        if len(sel) < 3:
            continue
        x = np.log([sqrt(r["N"]) / r["sigma"] for r in sel])
        dx = x - x.mean()
        sxx = float(np.sum(dx ** 2))
        priors = [p for p in sel[0]["mismatch_R"] if all(p in r["mismatch_R"] for r in sel)]
        out[D] = {}
        for p in priors:
            y = np.array([r["mismatch_R"][p] for r in sel])
            se = np.array([r["mismatch_R_mcse"][p] for r in sel])
            out[D][p] = (float(np.sum(dx * (y - y.mean())) / sxx), float(np.sqrt(np.sum(dx ** 2 * se ** 2)) / sxx))
    return out


def face_dimension(meta: dict, states: np.ndarray) -> np.ndarray:
    """Each state's face dimension: `D` less the constraints of `Θ` it meets, within `FACE_TOL`
    of a coordinate's range. In an ordered box the constraints are the gaps
    `θ_1 − low, θ_2 − θ_1, …, high − θ_D` (in exp-decay a rate at an edge, or rates coinciding);
    otherwise each coordinate at a bound."""
    st = np.atleast_2d(np.asarray(states, dtype=float))
    lo, hi = np.asarray(meta["box_low"], dtype=float), np.asarray(meta["box_high"], dtype=float)
    width = hi - lo
    D = st.shape[1]
    if meta.get("ordered"):
        ends = (np.full((st.shape[0], 1), lo[0]), st, np.full((st.shape[0], 1), hi[-1]))
        active = (np.diff(np.concatenate(ends, axis=1), axis=1) / width[0] <= FACE_TOL).sum(axis=1)
    else:
        active = (((st - lo) / width <= FACE_TOL) | ((hi - st) / width <= FACE_TOL)).sum(axis=1)
    return np.clip(D - active, 0, D)


def face_dimension_mass(meta: dict, states: np.ndarray, weights: np.ndarray) -> np.ndarray:
    """A prior's mass by face dimension, `0` (vertices) to `D` (the bulk)."""
    st = np.atleast_2d(np.asarray(states, dtype=float))
    w = np.asarray(weights, dtype=float)
    return np.bincount(face_dimension(meta, st), weights=w, minlength=st.shape[1] + 1) / w.sum()


def _nature_plain(n: str) -> str:
    return n.split(":", 1)[1].replace("_", " ") if ":" in n else f"{n}'s world"


def _signed(x: float) -> str:
    return f"{x:+.2f}"


def mechanisms_markdown(rows: list[dict], face_dims: dict | None = None) -> str:
    """The summary's mechanism tables: how far each prior goes beyond the capacity; the few-rates
    slopes against the heuristic's; and, in exp-decay, where the budget-conscious priors put their
    mass on `Θ`'s faces beside what they lose."""
    L = []
    cap = cap_readings(rows)
    fams = [f for f in ("exp-decay", "cones", "curvature cells") if any(k[0] == f for k in cap)]
    L.append("**How far each prior goes beyond the capacity `C_N`** (`D ≥ 2`, outside the worlds of `p*` and its "
             "relatives and away from the prior's own; rows spec §3.7 labels beyond the cap, of the rows read, and the "
             "largest `R_N − C_N` in nats; `p*` is never labelled, and the cone's nested natures lie outside `Θ` and "
             "carry no label).\n")
    L.append("| prior | " + " | ".join(fams) + " |")
    L.append("|---|" + "---|" * len(fams))
    for p in CAP_PRIORS:
        cells = []
        for f in fams:
            c = cap.get((f, p))
            if not c:
                cells.append("—")
                continue
            x, n_, k_, D_ = c["largest"]
            lead = "" if p == "p*" else f"{c['beyond']} of {c['n']}; "
            cells.append(f"{lead}largest {_signed(x)} ({_nature_plain(n_)}, {SHORT.get(k_, k_)}, `D = {D_}`)")
        if any(x != "—" for x in cells):
            L.append(f"| `{p}` | " + " | ".join(cells) + " |")
    L.append("")
    sl = codimension_slopes(rows)
    if sl:
        Ds = sorted(sl)
        L.append("**The few-rates nature: how fast each prior's loss grows as the resolution sharpens** (nats per e-fold "
                 "of `1/(σ/√N)`, fitted over the exp-decay cells at `σ/√N` = 0.035–0.1, errors from Monte Carlo alone; "
                 "the predicted slopes are the heuristic's).\n")
        L.append("| prior | " + " | ".join(f"`D = {D}`" for D in Ds) + " |")
        L.append("|---|" + "---|" * len(Ds))
        for p in CODIM_PRIORS:
            if all(p in sl[D] for D in Ds):
                L.append(f"| `{p}` | " + " | ".join(_pm(*sl[D][p]) for D in Ds) + " |")
        L.append("| predicted, positive density, `(D−1)/2` | " + " | ".join(f"{codimension_prediction(D)[0]:.2f}" for D in Ds) + " |")
        L.append("| predicted, Jeffreys, `(D−1)(D+2)/4` | " + " | ".join(f"{codimension_prediction(D)[1]:.2f}" for D in Ds) + " |")
        L.append("")
    fd = (face_dims or {}).get(FACE_DIM_KIND)
    if fd:
        Ds = sorted(D for D in fd if D >= 2)
        L.append(f"**Where the mass sits, and what it costs** ({SHORT[FACE_DIM_KIND]}, base cell; per prior at "
                 f"`D` = {', '.join(map(str, Ds))}: its mean face dimension, 0 at a vertex and `D` in the bulk; its mean "
                 "loss on `R_N` over the round robin's worlds, away from its own; its loss on few rates).\n")
        L.append("| prior | mean face dimension | mean loss, round robin | loss, few rates |")
        L.append("|---|---|---|---|")
        by_D = {D: {r["nature"]: r for r in rows if kind_of(r) == FACE_DIM_KIND and r["D"] == D} for D in Ds}
        for p in FACE_DIM_PRIORS:
            if not all(p in fd[D] for D in Ds):
                continue
            dims, rr, few = [], [], []
            for D in Ds:
                dims.append(f"{float(np.dot(np.arange(D + 1), fd[D][p])):.2f}")
                losses = [r["mismatch_R"][p] for n, r in by_D[D].items()
                          if group_of(r) == "round robin" and n != p and p in r["mismatch_R"]]
                rr.append(f"{np.mean(losses):.2f}" if losses else "—")
                fr = (by_D[D].get("nested:few_rates") or {}).get("mismatch_R", {}).get(p)
                few.append(f"{fr:.2f}" if fr is not None else "—")
            L.append(f"| `{p}` | " + " | ".join(" / ".join(v) for v in (dims, rr, few)) + " |")
        L.append("")
    return "\n".join(L)


def summary_markdown(rows: list[dict], prov: dict, viol: dict, text: str, face_dims: dict | None = None) -> str:
    """The report's opening summary: the prose, then the computed tables it rests on."""
    L = ["## Summary\n", summary_prose(text, rows, prov).strip() + "\n"]
    present = {kind_of(r) for r in rows}
    L.append("The tables below are a coarse summary of the prose above: its trends and "
             "magnitudes carry the reading, and a count over rows is not a prevalence (result red team F5).\n")
    L.append(f"**Where `p*` stands** (`R_N` unless named; `D ≥ 2`, outside the worlds of `p*` and its relatives; "
             f"ahead / tie / behind, a gap counting beyond two errors, a fifth of the larger loss and "
             f"{PRACTICAL_FLOOR:g} nats; against `p_ref`, each ranking counted, and in the cones `p_ref = p_U` "
             "except in the curvature cells, which build it (red team F2)).\n")
    L.append("| setting | " + " | ".join(lab for _, _, lab in SUMMARY_RIVALS) + " |")
    L.append("|---|" + "---|" * len(SUMMARY_RIVALS))
    for label, kinds in SUMMARY_SETTINGS:
        if not present & set(kinds):
            continue
        cells = [summary_counts(rows, kinds, q, viol, S) for q, S, _ in SUMMARY_RIVALS]
        L.append(f"| {label} | " + " | ".join(_abt(c) if sum(c.values()) else "—" for c in cells) + " |")
    L.append("")
    noise = build_noise(rows)
    L.append(f"**`p*` against the other budget-conscious priors** (tier 1's cells, where the cast holds them; as above; "
             f"against `p_proj` beyond its build noise as well, the twins' largest move, {noise:.2f} nats, spec §6.4 "
             "item 3; `p_lat` is read on `r_N` only).\n")
    L.append("| rival | " + " | ".join(f for f, _ in SEPARATION_FAMILIES) + " |")
    L.append("|---|" + "---|" * len(SEPARATION_FAMILIES))
    for q, S in SEPARATION:
        cells = [summary_counts(rows, kinds, q, viol, S, margin=noise_margin("p*", q, noise))
                 for _, kinds in SEPARATION_FAMILIES]
        if any(sum(c.values()) for c in cells):
            L.append(f"| `{q}`, {SCORE_NAME[S]} | " + " | ".join(_abt(c) if sum(c.values()) else "—" for c in cells) + " |")
    L.append("")
    L.append(mechanisms_markdown(rows, face_dims))
    return "\n".join(L)


# ---- tier 2b across its knobs (§2.4: the table read per model, `σ` and `N`; §5.4's knobs)

SHAPE_SERIES: tuple[tuple[str, str, tuple[tuple[str, str], ...]], ...] = (
    ("exp_decay", "box", (("exp_decay/base", "whole manifold"), ("exp_decay/matched", "window's range"))),
    ("hypercone", "taper", (("hypercone/base", "1"), ("hypercone/taper0.5", "½"), ("hypercone/taper0", "0"))),
    ("hypercone", "fall-off", (("hypercone/base", "1"), ("hypercone/falloff0.5", "½"),
                               ("hypercone/falloff0.1", "0.1"))))
"""§5.4's knobs other than resolution, each from its family's base cell, in the knob's order."""
KNOB_DS: tuple[int, ...] = (2, 4)
"""The knob figures' `D`: the smallest at which every OQ-8 ranking exists, and the largest run
(MB, 2026-12-06); `D = 1` and 3 are in the tables."""
NATURE_STYLE = {"nested:few_rates": ("#3c3c3c", "d", "-."), "stress:interior": ("#3c3c3c", "d", "-.")}
"""The knob figures draw a line per nature: a prior's world in that prior's style, the nested and
stress natures (never in one panel together) in a neutral grey."""
RANKING_ORDER: tuple[str, ...] = ("slowest", "fastest", "stiffest", "p_ref")


def _nature_style(n: str) -> tuple[str, str, str]:
    return STYLE.get(n) or COPY_STYLE.get(n) or NATURE_STYLE.get(n, ("#3c3c3c", "d", "-."))


def _moves(variant: str, knob: str) -> bool:
    return variant.startswith("sigma") if knob == "sigma" else variant.startswith("N") and variant[1:].isdigit()


def resolution_series(rows: list[dict], family: str) -> dict[str, list[tuple[float, str]]]:
    """§2.4's reading per `σ` and `N`: per knob, the family's cells that move it alone from the
    base cell, base included, as `(σ/√N, kind)` in increasing `σ/√N`. `R_N` depends on `σ/√N`
    alone (§2.1), so both knobs share the axis. The twin, a replicate of the base cell, is in
    neither."""
    res = {kind_of(r): r["sigma"] / sqrt(r["N"]) for r in rows if kind_of(r).split("/", 1)[0] == family}
    return {knob: sorted((x, k) for k, x in res.items()
                         if k.split("/", 1)[1] == "base" or _moves(k.split("/", 1)[1], knob))
            for knob in ("sigma", "N")}


def knob_lines(rows: list[dict], kinds: list[str], D: int, reading: str) -> dict[str, list]:
    """Per nature, `(mean, error)` in each of `kinds` at `D`, in their order (`None` for a kind with
    no cell at `D`), for the natures present in every cell there where neither compared prior is
    at home. `reading` "J" is `p*`'s gap to Jeffreys on `R_N`, §3.7's verdict; a ranking is
    `δR(p*, p_ref)` under it (item 7)."""
    present, by = set(), defaultdict(dict)
    for r in rows:
        k = kind_of(r)
        if r["D"] != D or k not in kinds:
            continue
        present.add(k)
        n = r["nature"]
        if reading == "J":
            g = None if n in ("p*", "p_J") else ((r.get("gap_J") or {}).get("p*") or {}).get("R")
        else:
            g = None if n == "p*" or n in _pref_home(reading, k) else (r.get("delta_R_pref") or {}).get(reading)
        if g:
            by[n][k] = (g[0], g[1])
    return {n: [by[n].get(k) for k in kinds] for n in _nature_order(set(by))
            if present and all(k in by[n] for k in present)}


def knob_label(kind: str) -> str:
    """A one-knob cell by the knob it moves: `σ = 0.2`, `N = 4`, or base."""
    v = kind.split("/", 1)[1]
    if v == "base":
        return "base"
    return f"σ = {v[len('sigma'):]}" if v.startswith("sigma") else f"N = {v[1:]}" if _moves(v, "N") else v


def _rankings(rows: list[dict], family: str, D: int) -> list[str]:
    have = {g for r in rows if r["D"] == D and kind_of(r).split("/", 1)[0] == family
            for g in (r.get("delta_R_pref") or {})}
    return [g for g in RANKING_ORDER if g in have]


def _reading_title(family: str, D: int, reading: str) -> str:
    fam = "exp-decay" if family == "exp_decay" else "cone"
    if reading == "J":
        return f"{fam}, D = {D}: p* − p_J"
    return f"{fam}, D = {D}: p* − p_ref" + (" (= p_U)" if reading == "p_ref" else f", {reading} first")


def _draw_line(ax, xs, vals, n, open_marker=False, label=None):
    c, mk, ls = _nature_style(n)
    pts = [(x, v) for x, v in zip(xs, vals) if v is not None]
    if not pts:
        return
    ax.errorbar([x for x, _ in pts], [v[0] for _, v in pts], yerr=[2 * v[1] for _, v in pts], color=c, marker=mk,
                markersize=5, linestyle=ls, linewidth=1.0 if open_marker else 1.6, capsize=0,
                markerfacecolor="white" if open_marker else c, alpha=0.85 if open_marker else 0.95, label=label)


def _knob_figure(groups: list[list], ncol: int, path: Path, draw, extra_handles=()) -> None:
    """Panel groups laid out in rows of `ncol`, each group from a new row; `draw(ax, spec)`."""
    plt = _plt()
    layout = [g[i:i + ncol] for g in groups for i in range(0, len(g), ncol)]
    fig, axes = plt.subplots(len(layout), ncol, figsize=(3.6 * ncol, 3.0 * len(layout)), squeeze=False,
                             constrained_layout=True)
    for i, row in enumerate(layout):
        for j in range(ncol):
            ax = axes[i][j]
            if j >= len(row):
                ax.set_visible(False)
                continue
            ax.axhline(0, color="#c3c2b7", linewidth=1)
            draw(ax, row[j])
            _tidy(ax)
        axes[i][0].set_ylabel("gap on R_N (nats)")
    handles, labels = list(extra_handles), [h.get_label() for h in extra_handles]
    for ax in axes.flat:
        for h, lab in zip(*ax.get_legend_handles_labels()):
            if lab not in labels:
                handles.append(h)
                labels.append(lab)
    fig.legend(handles, labels, loc="outside upper center", ncol=min(len(labels), 6), frameon=False, fontsize=8)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=130)
    plt.close(fig)


def figure_knobs_resolution(rows: list[dict], path: Path) -> None:
    """`knobs_resolution.png`: `p*` against Jeffreys (first row) and against `p_ref` (then one row
    per `D`), against `σ/√N` at `D` in `KNOB_DS`, one line per nature; the `σ` cells filled, the
    `N` cells open, the base cell's `σ/√N` dotted."""
    from matplotlib.lines import Line2D

    fams = [f for f in ("exp_decay", "hypercone") if any(kind_of(r).startswith(f + "/") for r in rows)]
    groups = [[(f, D, "J") for f in fams for D in KNOB_DS]]
    groups += [[(f, D, g) for f in fams for g in _rankings(rows, f, D)] for D in KNOB_DS]

    def draw(ax, spec):
        family, D, reading = spec
        ser = resolution_series(rows, family)
        base = next((x for x, k in ser["sigma"] if k.endswith("/base")), None)
        if base is not None:
            ax.axvline(base, color="#8a8a8a", linestyle=":", linewidth=1)
        for knob, open_ in (("sigma", False), ("N", True)):
            kinds = [k for _, k in ser[knob]]
            for j, (n, vals) in enumerate(knob_lines(rows, kinds, D, reading).items()):
                xs = [x * (1 + 0.025 * (j - 1)) for x, _ in ser[knob]]
                _draw_line(ax, xs, vals, n, open_marker=open_, label=None if open_ else _nature_title(n))
        ax.set_xscale("log")
        from matplotlib.ticker import FixedLocator, NullLocator

        xs_all = sorted({x for ser_k in ser.values() for x, _ in ser_k})
        ax.xaxis.set_major_locator(FixedLocator(xs_all))
        ax.xaxis.set_minor_locator(NullLocator())
        ax.set_xticklabels([f"{x:.2g}" for x in xs_all], fontsize=7)
        ax.set_xlabel("σ/√N")
        ax.set_title(_reading_title(family, D, reading), fontsize=9)

    keys = [Line2D([], [], color="#3c3c3c", marker="o", linestyle="-", label="σ cells (N = 1)"),
            Line2D([], [], color="#3c3c3c", marker="o", markerfacecolor="white", linestyle="-", linewidth=1.0,
                   label="N cells (base σ)")]
    _knob_figure(groups, 4, path, draw, keys)


def figure_knobs_shape(rows: list[dict], path: Path) -> None:
    """`knobs_shape.png`: the same readings across exp-decay's box and the cone's taper and
    fall-off (`SHAPE_SERIES`), the base cell first, a row of panels per knob (exp-decay's box:
    the gap to Jeffreys, then `p_ref` per ranking at each `D`)."""
    present = {kind_of(r) for r in rows}
    groups = []  # a row per knob; exp-decay's box takes a row per D for its rankings
    for s in [s for s in SHAPE_SERIES if sum(k in present for k, _ in s[2]) > 1]:
        if s[0] == "exp_decay":
            groups += [[(s, D, "J") for D in KNOB_DS]] + [[(s, D, g) for g in _rankings(rows, s[0], D)] for D in KNOB_DS]
        else:
            groups.append([(s, D, "J") for D in KNOB_DS] + [(s, D, g) for D in KNOB_DS for g in _rankings(rows, s[0], D)])

    def draw(ax, spec):
        (family, knob, cells), D, reading = spec
        kinds = [k for k, _ in cells]
        lines = knob_lines(rows, kinds, D, reading)
        for j, (n, vals) in enumerate(lines.items()):
            dx = 0.04 * (j - (len(lines) - 1) / 2)
            _draw_line(ax, [i + dx for i in range(len(kinds))], vals, n, label=_nature_title(n))
        ax.set_xticks(range(len(kinds)), [lab for _, lab in cells], fontsize=8)
        ax.set_xlim(-0.4, len(kinds) - 0.6)
        ax.set_xlabel(knob)
        ax.set_title(_reading_title(family, D, reading), fontsize=9)

    _knob_figure(groups, 4, path, draw)


MAX_DOTS = 2000
"""A discrete prior with more atoms than this (`p_proj`'s cloud, a sampled Jeffreys) is drawn
as shading, like draws: as dots it would fill the panel."""
PRIORS_DRAWN: tuple[str, ...] = ("p*", "p*_N/10", "p*_10N", "p_lat", "p_proj", "p_LN^*", "p_J", "p_U", "p_LN",
                                 "p_ref", "p_ref[slowest]", "p_ref[fastest]", "p_ref[stiffest]")
"""The priors figure's order: the cast's three groups (`PRIOR_GROUPS`), `p*`'s copies beside it."""
COPY_STYLE = {"p*_N/10": ("#1d4e9e", "v", ":"), "p*_10N": ("#1d4e9e", "^", "--"),
              "p_ref": ("#1baf7a", "h", ":"), "p_ref[slowest]": ("#1baf7a", "<", ":"),
              "p_ref[fastest]": ("#1baf7a", ">", ":"), "p_ref[stiffest]": ("#1baf7a", "*", ":")}
"""Priors drawn in another's hue, told apart by marker and line style and named in every
panel's title: the mis-budgeted copies of `p*` in `p*`'s blue, as in the budget figure, and
`p_ref` in `p_U`'s green, which it equals in the cones (§3.5). No eighth hue passes the
palette's checks beside the seven (dataviz validator, all pairs: normal-vision floor below
15 for every green tried)."""


def face_distance(xi: np.ndarray) -> np.ndarray:
    """Exp-decay: each state's distance in `xi` to the nearest face of the ordered cube,
    `min(xi_1, xi_2 - xi_1, ..., 1 - xi_D)`: zero for a rate at an edge or two coinciding rates."""
    xi = np.atleast_2d(np.asarray(xi, dtype=float))
    gaps = np.diff(np.concatenate([np.zeros((xi.shape[0], 1)), xi, np.ones((xi.shape[0], 1))], axis=1), axis=1)
    return gaps.min(axis=1)


FACE_TOL = 1e-6
"""A state lies on a face of `Theta` within this fraction of a coordinate's range: the
candidate sets and the box-constrained fits put states on faces exactly, and `p_proj`'s fits
of two coinciding rates agree to about 1e-9."""


def face_mass(meta: dict, states: np.ndarray, weights: np.ndarray) -> float:
    """The mass a prior puts on a face of `Theta`: a coordinate at a bound, or, in an ordered
    box, two coordinates equal (spec §6.1, `priors_<kind>.png`)."""
    st = np.atleast_2d(np.asarray(states, dtype=float))
    lo, hi = np.asarray(meta["box_low"], dtype=float), np.asarray(meta["box_high"], dtype=float)
    width = hi - lo
    d = np.minimum((st - lo) / width, (hi - st) / width).min(axis=1)
    if meta.get("ordered") and st.shape[1] > 1:
        d = np.minimum(d, (np.diff(st, axis=1) / width[1:]).min(axis=1))
    w = np.asarray(weights, dtype=float)
    return float(w[d <= FACE_TOL].sum() / w.sum())


def prior_axis(meta: dict, states: np.ndarray) -> np.ndarray:
    """The axis of the priors figure's cumulative panels (spec §6.1): `theta_1` in the cones; in
    exp-decay `xi` itself at `D = 1` and the distance to the nearest face beyond."""
    states = np.atleast_2d(np.asarray(states, dtype=float))
    if meta["family"] == "hypercone" or meta["D"] == 1:
        return states[:, 0]
    return face_distance(states)


def read_priors(path: Path | str) -> tuple[dict, dict]:
    """`(meta, {name: (states, weights, kind)})` from a cell's `priors/<cell>.npz` (the runner's
    `save_priors`)."""
    with np.load(path) as z:
        meta = json.loads(str(z["meta"]))
        return meta, {e["name"]: (z[f"states_{i}"], z[f"weights_{i}"], e["kind"]) for i, e in enumerate(meta["priors"])}


FEW_RATES_KINDS: tuple[str, ...] = ("exp_decay/base", "exp_decay/matched")
"""The cell kinds whose few-rates trend §4 reads beside the mass near the nature's support."""


def few_rates_support_mass(meta: dict, states: np.ndarray, weights: np.ndarray) -> float:
    """A prior's mass whose predictions lie within one noise unit (`sigma_eff`) of the few-rates
    nature's support: the line of coinciding rates at decay times 1 to 5 (spec §3.7, `d633428`;
    result red team F1). Atoms on the line count, and so does a continuous prior's mass near it.
    The line is a polyline of 4001 points, whose step in the data space is far below `sigma_eff`."""
    a = meta["label"]["args"]["model"]
    model = build_model("exp_decay", int(meta["D"]), m=int(a["m"]), sigma=float(a["sigma"]), N=int(a["N"]))
    xi = np.exp(-np.exp(-np.linspace(*FEW_RATES_WINDOW, 4001)))
    line = model.y(np.repeat(xi[:, None], model.D, axis=1))
    # No distance bound is passed, so every distance is finite; checked all the same (IR-3).
    dist, _ = cKDTree(line).query(model.y(np.atleast_2d(np.asarray(states, dtype=float))))
    if not np.all(np.isfinite(dist)):
        raise ValueError("non-finite distance to the few-rates support")
    w = np.asarray(weights, dtype=float)
    return float(w[dist <= model.sigma_eff].sum() / w.sum())


def priors_files(priors_dir: Path, kind: str) -> dict:
    """`D -> path` of a cell kind's saved priors."""
    out = {}
    for path in sorted(Path(priors_dir).glob(kind.replace("/", "__") + "__D*.npz")):
        out[int(path.stem.rsplit("__D", 1)[1])] = path
    return out


def _prior_style(p: str) -> tuple[str, str, str]:
    return STYLE.get(p) or COPY_STYLE.get(p) or ("#6b6a63", "o", "-")



def _priors_file(kind: str) -> str:
    return f"priors_{_slug(kind)}.png"


MAP_COLS: int = 6
"""At most this many priors' maps a row in the priors figure (MB, 2026-12-03: twelve in one row
were unreadable)."""


def map_grid(n: int) -> tuple[int, int]:
    """Rows and columns for `n` maps: at most `MAP_COLS` a row, the rows as even as they can be."""
    rows = max(1, -(-n // MAP_COLS))
    return rows, -(-n // rows)


def figure_priors(priors_dir: Path, kind: str, path: Path) -> None:
    """§6.1's `priors_<kind>.png`: at `D = 2` every prior over `Theta`, atoms as dots sized by
    weight (a cloud of more than `MAX_DOTS` as shading), draws as shading in the prior's hue; below, at the other `D`, each prior's cumulative
    distribution along `prior_axis`."""
    from matplotlib.colors import LinearSegmentedColormap, PowerNorm

    plt = _plt()
    files = priors_files(priors_dir, kind)
    loaded = {D: read_priors(f) for D, f in files.items()}
    seen = [p for p in PRIORS_DRAWN if any(p in pr for _, pr in loaded.values())]
    map_D = 2 if 2 in loaded else None
    cdf_Ds = [D for D in sorted(loaded) if D != map_D]
    n_map = len([p for p in seen if map_D and p in loaded[map_D][1]])
    m_rows, m_cols = map_grid(n_map)
    map_h = 2.7 * m_rows if map_D else 0.0
    fig = plt.figure(figsize=(max(2.1 * max(m_cols, 1), 3.4 * max(len(cdf_Ds), 1)), map_h + (2.9 if cdf_Ds else 0.0)),
                     constrained_layout=True)
    subs = fig.subfigures(2, 1, height_ratios=[map_h, 2.9]) if map_D and cdf_Ds else [fig]
    if map_D:
        meta, pr = loaded[map_D]
        names = [p for p in seen if p in pr]
        grid = subs[0].subplots(m_rows, m_cols, squeeze=False)
        for ax in grid.flat[len(names):]:
            ax.axis("off")
        axes = grid.flat[:len(names)]
        lo, hi = meta["box_low"], meta["box_high"]
        for ax, p in zip(axes, names):
            st, w, k = pr[p]
            c = _prior_style(p)[0]
            if k == "atoms" and len(w) <= MAX_DOTS:
                ax.scatter(st[:, 0], st[:, 1], s=3 + 120 * w / w.max(), color=c, alpha=0.8, linewidth=0)
            else:
                cmap = LinearSegmentedColormap.from_list(p, ["#ffffff", c])
                ax.hist2d(st[:, 0], st[:, 1], bins=40, range=[[lo[0], hi[0]], [lo[1], hi[1]]], weights=w, cmap=cmap,
                          norm=PowerNorm(0.4))  # concentrated mass (a cloud on a face) keeps the rest visible
            if meta.get("ordered"):
                ax.plot([lo[0], hi[0]], [lo[1], hi[1]], color="#c3c2b7", linewidth=0.8)
            ax.set_xlim(lo[0], hi[0])
            ax.set_ylim(lo[1], hi[1])
            ax.set_title(f"{p} ({len(w)} {k})", fontsize=8)
            ax.tick_params(labelsize=7)
        xl, yl = ("θ1", "θ2") if meta["family"] == "hypercone" else ("ξ1", "ξ2")
        axes[0].set_xlabel(xl, fontsize=8)
        axes[0].set_ylabel(yl, fontsize=8)
        subs[0].suptitle(f"{SHORT.get(kind, kind)}, D = 2: each prior over Θ", fontsize=9)
    if cdf_Ds:
        axes = subs[-1].subplots(1, len(cdf_Ds), squeeze=False)[0]
        for ax, D in zip(axes, cdf_Ds):
            meta, pr = loaded[D]
            for p in seen:
                if p not in pr:
                    continue
                st, w, _ = pr[p]
                x = prior_axis(meta, st)
                o = np.argsort(x, kind="stable")
                c, mk, ls = _prior_style(p)
                # p_ref's rankings share p_U's hue and a line style (COPY_STYLE), so only a marker
                # tells them apart along the line
                marks = {"marker": mk, "markevery": 0.1, "markersize": 4} if p in COPY_STYLE else {}
                ax.step(np.concatenate([[x[o][0]], x[o]]), np.concatenate([[0.0], np.cumsum(w[o]) / w.sum()]),
                        where="post", color=c, linestyle=ls, linewidth=1.4, label=p, **marks)
            if meta["family"] == "hypercone":
                ax.set_xlabel("θ1 (the relevant axis)", fontsize=8)
            else:
                ax.set_xlabel("ξ" if D == 1 else "distance in ξ to the nearest face", fontsize=8)
            ax.set_title(f"D = {D}", fontsize=9)
            ax.set_ylim(0, 1)
            lo_x, hi_x = ax.get_xlim()
            ax.set_xlim(min(lo_x, 0.0) - 0.02 * (hi_x - lo_x), hi_x)  # a jump at zero (mass on a face) stays visible
            ax.tick_params(labelsize=7)
            _tidy(ax)
        axes[0].set_ylabel("cumulative mass", fontsize=8)
        h, lab = axes[-1].get_legend_handles_labels()
        subs[-1].legend(h, lab, loc="outside right center", frameon=False, fontsize=8)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=140)
    plt.close(fig)


# ----------------------------------------------------------------------------- the report

def _identity_check(rows: list[dict], ref: list[dict]) -> tuple[int, int]:
    """Rows shared with an earlier run of the same cells and draws whose `R` agrees exactly on
    every prior both scored, out of the rows shared."""
    by = {(cell_of(r), r["nature"]): r for r in ref}
    shared = same = 0
    for r in rows:
        o = by.get((cell_of(r), r["nature"]))
        if o is None or o["S_q"] != r["S_q"]:
            continue
        shared += 1
        common = set(o["R_mean"]) & set(r["R_mean"])
        same += all(o["R_mean"][p] == r["R_mean"][p] for p in common)
    return same, shared


def _reading_check(rows: list[dict], ref: list[dict]) -> tuple[int, int, list[str]]:
    by = {(cell_of(r), r["nature"]): r for r in ref}
    both = agree = 0
    flips = []
    for r in rows:
        o = by.get((cell_of(r), r["nature"]))
        if o is None or r["nature"] in ("p*", "p_J") or "p*" not in r["gap_J"] or "p*" not in o["gap_J"]:
            continue
        v1, v0 = verdict(*r["gap_J"]["p*"]["R"]), verdict(*o["gap_J"]["p*"]["R"])
        if v1 != "tie" and v0 != "tie":
            both += 1
            agree += v1 == v0
            if v1 != v0:
                flips.append(f"{cell_of(r)} {r['nature']}")
    return agree, both, flips


def build_report(rows: list[dict], prov: dict, table_dir: str, checks: dict | None = None,
                 priors: dict | None = None, face_dims: dict | None = None, support: dict | None = None) -> str:
    """REPORT.md's text. `priors`: per cell kind drawn, `D -> prior -> mass on a face of Theta`;
    `face_dims`: the same, `D -> prior -> mass by face dimension` (`face_dimension_mass`);
    `support`: per kind of `FEW_RATES_KINDS`, `D -> prior -> mass near the few-rates nature's
    support` (`few_rates_support_mass`)."""
    cells = _cells(rows)
    tier = int(prov.get("tier", 0))
    S_q = rows[0]["S_q"]
    Ss = _scores(rows)
    kinds = _kinds(rows)
    viol = violations(prov)
    prots = [p for p in PROTAGONISTS if any(p in r["mismatch_R"] for r in rows)]
    L: list[str] = []
    w = L.append

    # ---- headline
    rd = {(p, S): prior_readings(rows, p, S, viol) for p in prots for S in Ss}
    w(f"# Experiment 002 — report (partial: tier {tier_label(prov, rows)})\n")
    w(f"**Status.** Partial: tier {tier_label(prov, rows)} of [`PLAN.md`](PLAN.md) at {S_q} draws per row: {len(rows)} rows in "
      f"{len({cell_of(r) for r in rows})} cells, scored on " + " and ".join(SCORE_NAME[S] for S in Ss) + ". Generated "
      f"by `report.py` from `{table_dir}` (git `{prov['git_head'][:7]}`{', dirty' if prov['git_dirty'] else ''}, "
      f"source hash `{prov['src_hash'][:12]}`, seed {prov['seed']}; its cells took "
      f"{sum(c['seconds'] for c in prov['cells'].values()) / 3600:.1f} h of compute); the tables are gitignored, "
      "and the run regenerates them." + _cells_provenance(prov) + pending_markdown(prov)
      + f" The readings follow spec 002 at <span style=\"color: red\">`{READINGS_SPEC}`, which reads the few-rates "
      "trend beside the mass near the nature's support (§3.7), on top of `4f8d098`'s rule for `p_proj` (§6.4)</span>; "
      f"`provenance.json` names `{prov['spec_commit'][:7]}`, the spec's last commit when the table was collected "
      "(result red team m10)." + "\n")
    w(READING_GUIDE)
    summary = HERE / SUMMARY_MD
    if summary.exists():  # the summary replaces the scan of claims (MB, 2026-12-06)
        w(summary_markdown(rows, prov, viol, summary.read_text(), face_dims))
    else:
        claims = [f"`{p}` in {pooled(rd[(p, 'R')])['ahead']} of {sum(pooled(rd[(p, 'R')]).values())} rows"
                  for p in prots if shown(p, "R")]
        w("**Claims** (a scan of rows at `D ≥ 2` where neither prior is at home; the verdict per group is in item 10). "
          f"On `R_N` the budget-conscious priors beat [Jeffreys]({G}#jeffreys-prior) as follows: " + "; ".join(claims) + ".")
    if tier >= 1 and "p_proj" in prots and not summary.exists():
        gaps = sorted(abs(g[0]) for r in rows if r["D"] >= 2 and r["nature"] not in ("p*", "p_proj")
                      for g in [((r.get("gap_pair") or {}).get("p*|p_proj") or {}).get("R")] if g)
        mv = twin_moves(rows)
        beyond = [m for m in mv if abs(m[3]) > Z_READ * m[4]]
        fine = pooled(budget_readings(rows, "gap_fine", "R", viol))
        coarse = pooled(budget_readings(rows, "gap_coarse", "R", viol))
        if gaps and mv:
            big = max(mv, key=lambda m: abs(m[3]))
            w(f"Head to head, `p_proj` and `p*` are read beyond `p_proj`'s build noise (spec §6.4, item 3). Their gap on `R_N` has median size {gaps[len(gaps) // 2]:.2f} nats at `D ≥ 2`. "
              f"Between a cell and its twin, which replicate each other on `R_N` with a fresh `p_proj` cloud, the same "
              f"gap moves beyond two errors in {len(beyond)} of {len(mv)} natures, by up to {abs(big[3]):.2f} nats "
              f"({abs(big[3]) / big[4]:.1f} errors; {_nature_title(big[2])}, {SHORT.get(big[0], big[0])} `D = {big[1]}`).")
        w(f"`p*` beats the prior built for a tenth of the budget in {coarse['ahead']} of {sum(coarse.values())} rows, "
          f"and loses to the one built for ten times it in {fine['behind']} of {sum(fine.values())} (item 6).")
    w("")
    w(f"**To decide (MB).** Whether §3.7's \"beyond Monte-Carlo error\" means two errors, as read here (`Z_READ = {Z_READ}`).\n")
    w("Mismatches are `D_KL(m_q‖m_π)` in nats on `R_N` (spec (2.1.2)) and the posterior-predictive mismatch on `r_N` "
      "((2.1.6)), each with one Monte-Carlo error"
      f", widened by {MC_ERROR_SCALE:g}, the measured spread of z-scores "
      "(`MC_ERROR_SCALE`; result red team m4); within a row a difference of mismatches is a difference of scores. "
      "A gap involving a build that stopped unconverged counts only beyond two errors plus that build's remaining "
      f"violation (PLAN, *Tier 1's settings*). `D = 1` is the control: no direction lies below the noise, so no "
      f"[co-volume]({G}#co-volume) separates the priors.\n")

    # ---- 1
    w(f"## 1. {ITEMS[0][0]}\n")
    w("`I/log 2` and `max_θ b/log 2` against `D` in exp-decay, for `p*`, `p_J` and `p_LN`, from the eye test: "
      "[`tests/figures/002_foreign_q_prediction/eyetest_am_fig5.png`](../../tests/figures/002_foreign_q_prediction/eyetest_am_fig5.png), "
      "approved by MB (2026-11-27); the rows at `D = 5, 7, 11` are reused under a pin (PLAN, *Caches and reuse*). "
      "The curves of `p_LN^*` and `p_proj` need `I` and `B` for them, which the runner does not compute yet.\n")

    # ---- 2
    w(f"## 2. {ITEMS[1][0]}\n")
    w(f"One map per [nature]({G}#nature): the agent's `D` in rows, priors in columns in three groups, the "
      "budget-conscious priors, Jeffreys, and the privileged-information priors. Below a cut near the 90th "
      f"percentile ({CUT['R']:g} nats on `R_N`, {CUT['r']:g} on `r_N`) the mismatch is blue on a square-root scale; "
      "above it, red on a log scale. `home` marks the prior the nature equals. Outlines: orange, the lowest mismatch "
      "away from home in the row; yellow, within two errors of it; green, the best prior without privileged "
      "information where a privileged one is the lowest. † marks a mismatch beyond the cap (spec §3.7: `p*` wins "
      "that cell by theorem, and its size is the finding); the hypercone's nested natures lie outside the agent's "
      "`Θ` and carry none. `q̄`, the reference for the column summaries (§2.5), and the failure maps join later. "
      "`p_lat` is shown on `r_N` only, the score it is built for: on `R_N` its losses where it keeps little mass are "
      "set by the solver, not by its criterion (spec §2.2), and the table keeps them.\n")
    fold = [k for k in kinds if k in TIER2B_KINDS]  # last in `KINDS`, so one block at the end
    for kind in kinds:
        if fold and kind == fold[0]:
            w(f"<details><summary>Tier 2b's one-knob cells ({len(fold)} kinds)</summary>\n")
        main = kind in MAIN_KINDS
        if not main:
            w(f"<details><summary>{KINDS[kind]}</summary>\n")
        for S in Ss:
            if S == "r" and main:
                w(f"<details><summary>{KINDS[kind]}, on `r_N`</summary>\n")
            for slug, caption, _, _ in kind_heatmap_parts(rows, kind, S):
                if caption:
                    w(f"*{caption}.*\n")
                w(f"![{KINDS[kind]}{', ' + caption.replace('`', '').lower() if caption else ''}, mismatch on {S}_N]"
                  f"(figures/{heatmap_file(kind, S, slug)})\n")
            if S == "r" and main:
                w("</details>\n")
        if not main:
            w("</details>\n")
    if fold:
        w("</details>\n")
    w("<details><summary>Tables of mismatches</summary>\n")
    for kind in kinds:
        for S in Ss:
            ps = _priors([r for r in rows if kind_of(r) == kind], S)
            w(f"**{KINDS[kind]}, {SCORE_NAME[S]}.**\n")
            w("| `D` | nature | " + " | ".join(f"`{p}`" for p in ps) + " | `C_N` |")
            w("|---|---|" + "---|" * len(ps) + "---|")
            for D in sorted(cells[kind]):
                for nat, r in cells[kind][D].items():
                    vals, ses = mm(r, S)
                    out = []
                    for p in ps:
                        if p == nat:
                            out.append("home")
                        elif p in vals:
                            dag = "†" if S == "R" and (r.get("beyond_cap") or {}).get(p) else ""
                            out.append(_pm(vals[p], ses[p]) + dag)
                        else:
                            out.append("—")
                    w(f"| {D} | {nat} | " + " | ".join(out) + f" | {r['C_N']:.2f} |")
            w("")
    w("</details>\n")
    if priors:
        w("**The priors each cell built** (spec §6.1, `priors/` beside the table). At `D = 2`, every prior over `Θ`: "
          "atoms as dots sized by weight, draws as shading. Below, at the other `D`, each prior's cumulative mass "
          "along the direction of the co-volume gradient: `θ1` in the cones, and in exp-decay `ξ` at `D = 1` and "
          "beyond it the distance in `ξ` to the nearest face of the ordered cube, an edge rate or two coinciding "
          "rates (zero on a face). The twins share their base cells' `σ/√N` and are not drawn.\n")
        w(f"Beside each figure, each prior's mass on a face of `Θ`: a coordinate at a bound (within {FACE_TOL:g} of its "
          "range) or, in exp-decay, two coinciding rates.\n")
        fold = [k for k in priors if k in TIER2B_KINDS]
        for kind, faces in priors.items():
            if fold and kind == fold[0]:
                w(f"<details><summary>The priors of tier 2b's one-knob cells ({len(fold)} kinds)</summary>\n")
            w(f"![The priors of the {SHORT.get(kind, kind)} cells](figures/{_priors_file(kind)})\n")
            ps = [p for p in PRIORS_DRAWN if any(p in f for f in faces.values())]
            w(f"*{SHORT.get(kind, kind)}: mass on a face of `Θ`.*\n")
            w("| `D` | " + " | ".join(f"`{p}`" for p in ps) + " |")
            w("|---|" + "---|" * len(ps))
            for D in sorted(faces):
                w(f"| {D} | " + " | ".join(f"{faces[D][p]:.2f}" if p in faces[D] else "—" for p in ps) + " |")
            w("")
        if fold:
            w("</details>\n")

    # ---- 3
    w(f"## 3. {ITEMS[2][0]}\n")
    w("Each budget-conscious prior's gap to Jeffreys, `Δ^J = S(π) − S(p_J)`, counted by reading over rows at `D ≥ 2` "
      "where neither is at home: ahead / tie / behind. The worlds of `p*` and its "
      "relatives, where a lead is built in (spec §3.7), are counted apart from the other rows (result red team "
      "m1). Per group and cell kind in item 10.\n")
    w("| prior | " + " | ".join(f"{SCORE_NAME[S]}: {where}" for S in Ss
                                 for where in ("other rows", "relatives' worlds")) + " |")
    w("|---|" + "---|" * (2 * len(Ss)))
    for p in prots:
        w(f"| `{p}` | " + " | ".join(_abt(pooled(rd[(p, S)], relatives=rel)) if shown(p, S) else "not read"
                                     for S in Ss for rel in (False, True)) + " |")
    w("")
    if tier >= 1:
        w("**Whose lead is it** (spec §3.4, §3.6 point 2): the pairwise gaps, `S(first) − S(second)`, ahead meaning "
          "the first does better.\n")
        w("| pair | " + " | ".join(f"{SCORE_NAME[S]}: ahead / tie / behind" for S in Ss) + " |")
        w("|---|" + "---|" * len(Ss))
        noise = build_noise(rows)
        for a, b in PAIRS:
            if a in prots and b in prots:
                w(f"| `{a}` vs `{b}` | " + " | ".join(
                    _abt(pooled(pair_readings(rows, a, b, S, viol, noise_margin(a, b, noise))))
                    if shown(a, S) and shown(b, S) else "not read" for S in Ss) + " |")
        w("")
        if any(noise_margin(a, b, noise) for a, b in PAIRS if a in prots and b in prots):
            w(f"`p_proj` is a sampled cloud whose build noise is not in the errors: {noise:.2f} nats on `R_N`, the largest "
              "move of its gap to `p*` from a cell to its twin. Between it and another budget-conscious prior a gap is "
              "read beyond two errors plus that noise (spec §6.4, item 3; MB, 2026-12-06).\n")
    w("**The exchange** (spec §2.4): what the first prior loses in the second's world minus what the second loses in "
      "the first's; negative, the first loses less away. Cells at `D ≥ 2` by reading.\n")
    xpairs = [(a, b) for a, b in (("p*", "p_J"), ("p*", "p_U"), ("p*", "p_proj"), ("p*", "p_lat"), ("p_proj", "p_J"))
              if a in _priors(rows) and b in _priors(rows)]
    w("| pair | " + " | ".join(f"{SCORE_NAME[S]}" for S in Ss) + " |")
    w("|---|" + "---|" * len(Ss))
    for a, b in xpairs:
        cols = []
        for S in Ss:
            if not (shown(a, S) and shown(b, S)):
                cols.append("not read")
                continue
            margin = 2 * noise_margin(a, b, build_noise(rows))  # the cloud enters both terms
            c = Counter()
            for kind in kinds:
                for D in sorted(cells[kind]):
                    world = cells[kind][D]
                    if D >= 2 and a in world and b in world:
                        e, se = exchange(world, a, b, S)
                        extra = viol.get((f"{kind}/D{D}", a), 0.0) + viol.get((f"{kind}/D{D}", b), 0.0) + margin
                        c[read(e, se, extra)] += 1
            cols.append(_abt({"ahead": c["ahead"], "tie": c["tie"], "behind": c["behind"]}))
        w(f"| `{a}` vs `{b}` | " + " | ".join(cols) + " |")
    w("")
    w("<details><summary>Every row: gaps to Jeffreys and to the best privileged-information prior</summary>\n")
    w(f"`Δ^pi`, the gap to the best privileged-information prior other than the row's own (`p_U`, `p_LN`; spec §2.4, "
      f"[deployable prior]({G}#deployable-prior)). ‡: a gap §5.4 would rerun at more draws.\n")
    for S in Ss:
        pS = [p for p in prots if shown(p, S)]
        w(f"**{SCORE_NAME[S]}.**\n")
        w("| cell | nature | " + " | ".join(f"`Δ^J({p})`" for p in pS) + " | `Δ^pi(p*)` |")
        w("|---|---|" + "---|" * (len(pS) + 1))
        for kind in kinds:
            for D in sorted(cells[kind]):
                for nat, r in cells[kind][D].items():
                    out = []
                    for p in pS:
                        g = (r["gap_J"].get(p) or {}).get(S)
                        if not g or nat == p:
                            out.append("—")
                        else:
                            v = read(g[0], g[1], viol.get((cell_of(r), p), 0.0))
                            out.append(f"{_pm(*g)} {v}{'‡' if escalate(*g) else ''}")
                    gpi = (r["gap_pi"].get("p*") or {}).get(S)
                    out.append(f"{_pm(*gpi)} {verdict(*gpi)}" if gpi and nat != "p*" else "—")
                    w(f"| {kind}/D{D} | {nat} | " + " | ".join(out) + " |")
        w("")
    w("</details>\n")

    # ---- 4
    w(f"## 4. {ITEMS[3][0]}\n")
    w("![Mismatch against D on the nested natures](figures/mismatch_vs_D.png)\n")
    w("Each prior's mismatch on a nature fixed once, as the agent frees more directions (spec §2.3). The cast is the "
      "same at every `D` within a tier, so the full-cast and fixed-cast trends coincide. The submodel's own floor "
      "(`floor_sub`) is at most 0.03 nats in the cone. On the cone's natures, Jeffreys' `R_N` loss from θ1 alone "
      "(dashed) is the KL from the nature's θ1 law to Jeffreys' θ1-marginal `D θ1^{D−1}/W^D` (spec §9.5's "
      "approximation).\n")
    tracks = nested_tracks(rows)
    titles = {(k, n): t for k, n, t in NESTED_PANELS}
    support = support or {}

    def near(kind: str, p: str) -> str:
        by_D = support.get(kind) or {}
        return " → ".join(f"{by_D[D][p]:.2f}" if by_D[D][p] >= 0.01 else f"{by_D[D][p]:.3f}"
                          for D in sorted(by_D) if p in by_D[D]) or "—"

    jeff = near("exp_decay/base", "p_J")
    w("**Trend** (spec §3.7): each prior's rise in mismatch from `D = 1` to 4 minus Jeffreys'; *supported* where it "
      "rises less beyond two errors. In the cones the level counts too (item 10). <span style=\"color: red\">On few "
      "rates the trend, like the "
      "level, follows where each prior puts its mass: the nature lies on the line of coinciding rates, where `p*` keeps "
      "atoms and Jeffreys' density vanishes. So those rows give, beside the trend, the prior's mass within one noise "
      "unit of the nature's support, the line at decay times 1 to 5, at `D` = 1 → 4"
      + (f" (Jeffreys': {jeff})" if jeff != "—" else "") + ". They read as the insurance against directions the "
      "nature does not use, not as transfer to natures off that line. In the window's box every coordinate lies in "
      "the window, so the trend there is the measured lean toward the line, labelled *edge lean*, not a lead (spec §3.7 "
      "as of `d633428`; result red team F1).</span>\n")
    w("| track | prior | " + " | ".join(SCORE_NAME[S] for S in Ss) + " | mass near the support, `D` = 1 → 4 |")
    w("|---|---|" + "---|" * (len(Ss) + 1))
    for (kind, nat), track in tracks.items():
        few = nat == "nested:few_rates"
        for p in [p for p in prots if p in track[min(track)]["mismatch_R"]]:
            out = []
            for S in Ss:
                if not shown(p, S):
                    out.append("not read")
                    continue
                m, se = trend_gap(track, p, "p_J", S)
                v = read(m, se)
                label = ("edge lean" if few and kind == "exp_decay/matched" else
                         "supported" if v == "ahead" else ("refuted" if v == "behind" else "tie"))
                out.append(f"{_pm(m, se)} {label}")
            w(f"| {titles[(kind, nat)]} | `{p}` | " + " | ".join(out) + f" | {near(kind, p) if few else '—'} |")
    w("")
    w("<details><summary>The nested natures' mismatches</summary>\n")
    for (kind, nat), track in tracks.items():
        for S in Ss:
            ps = [p for p in _priors(list(track.values()), S) if p in STYLE]
            w(f"**{titles[(kind, nat)]}, {SCORE_NAME[S]}.**\n")
            extra_col = S == "R" and nat in NESTED_HALVES
            w("| `D` | " + " | ".join(f"`{p}`" for p in ps) + (" | `p_J`, θ1 alone" if extra_col else "") + " | `floor_sub` |")
            w("|---|" + "---|" * (len(ps) + 1 + int(extra_col)))
            for D, r in track.items():
                vals, ses = mm(r, S)
                th = f" | {theta1_kl(*NESTED_HALVES[nat], D):.2f}" if extra_col else ""
                fs = f"{r['floor_sub']:.4f}" if r.get("floor_sub") is not None else "—"
                w(f"| {D} | " + " | ".join(_pm(vals[p], ses[p]) for p in ps) + th + f" | {fs} |")
            w("")
    w("</details>\n")

    # ---- 5
    w(f"## 5. {ITEMS[4][0]}\n")
    w("![The tails: Jeffreys minus p*, and each prior's largest loss against D](figures/tails.png)\n")
    w("How much a prior loses where it loses, on `R_N`, and how fast that grows with `D` (spec §3.6, points 1 and 4). "
      "First panel: Jeffreys' `R_N` minus `p*`'s in every row where neither is at home, outside the worlds of `p*` and "
      "its relatives, filled where it reads beyond two errors; above zero, `p*` does better. The other panels: each "
      "prior's largest mismatch over those rows against `D`, two errors as bars, the twin cell's as open markers (on "
      "`R_N` a twin replicates its base cell, spec §2.1). Over a few natures the largest mismatch is a lower bound on a "
      "prior's worst case; for `p*`, (3.1.1) also bounds it above, by `C_N` minus the row's floor, on rows inside the "
      "agent's `Θ`, which the cone's nested natures are not.\n")
    tl = tails(rows)
    tps = [p for p in TAIL_PRIORS if any(p in tl[k] for k, _ in TAIL_PANELS if k in tl)]
    w("**Largest mismatch, first `D` → last, with the nature at the last.**\n")
    w("| cell | " + " | ".join(f"`{p}`" for p in tps) + " |")
    w("|---|" + "---|" * len(tps))
    for kind, _ in TAIL_PANELS:
        if kind not in tl:
            continue
        Ds = sorted({D for p in tl[kind].values() for D in p})
        out = []
        for p in tps:
            v = tl[kind].get(p)
            if not v:
                out.append("—")
                continue
            a, b = v[min(v)], v[max(v)]
            out.append(f"{a[0]:.2f} → {b[0]:.2f} ({_nature_title(b[2])})")
        w(f"| {SHORT[kind]}, `D` = {Ds[0]}–{Ds[-1]} | " + " | ".join(out) + " |")
    w("")
    ts = tail_slopes(rows)
    w("**Each prior's largest mismatch by group of natures, and how fast it grows** (result "
      "red team F4): the slope from `D = 2` to 4 in nats per added direction, and in brackets the largest mismatch at "
      "`D = 4`. Over the natures present at every `D` in a cell, away from the prior's own world and outside the worlds "
      "of `p*` and its relatives; a range where a setting pools several cells.\n")
    w("| setting | group | `p*` | Jeffreys | the uniform |")
    w("|---|---|---|---|---|")
    for label, kinds in SUMMARY_SETTINGS:
        for g in TAIL_GROUPS:
            cells = {p: [x for k in kinds for x in ts.get((k, g), {}).get(p, [])] for p in ("p*", "p_J", "p_U")}
            if any(cells.values()):
                w(f"| {label} | {g} | " + " | ".join(_slope_cell(cells[p]) for p in ("p*", "p_J", "p_U")) + " |")
    w("")
    jp = jeffreys_minus_pstar(rows, viol)
    w("**Jeffreys against `p*` in those rows**, read beyond two errors, every cell kind:\n")
    w("| `D` | rows | `p*` ahead: rows, median lead, largest | `p*` behind: rows, each deficit |")
    w("|---|---|---|---|")
    for D in sorted({p[1] for p in jp}):
        sel = [p for p in jp if p[1] == D]
        ah = sorted(p[3] for p in sel if p[5] and p[3] > 0)
        be = sorted(-p[3] for p in sel if p[5] and p[3] < 0)
        a_txt = f"{len(ah)}, {ah[len(ah) // 2]:.2f}, {ah[-1]:.2f}" if ah else "0"
        b_txt = f"{len(be)}: " + ", ".join(f"{x:.2f}" for x in be) if be else "0"
        w(f"| {D} | {len(sel)} | {a_txt} | {b_txt} |")
    w("")
    w("The insurance figure and the mass bound are pending: `covered_J` and `mass_bound_gap` are not computed by the "
      "runner yet.\n")

    # ---- 6 (tier 1)
    if tier >= 1:
        w(f"## 6. {ITEMS[5][0]}\n")
        w("![p*'s gaps to its mis-budgeted copies and to Jeffreys](figures/budget_value.png)\n")
        w("`p*` against its copies built for a tenth and for ten times the budget (spec §2.2), and against Jeffreys, "
          "the budget taken as infinite. Ahead: `p*`, built for the true budget, does better. Rows outside the worlds "
          "of `p*` and its two copies; the figure draws only the rows outside the worlds of "
          "`p*` and all its relatives, which §3 counts apart (result red team m1).\n")
        w("| gap | " + " | ".join(f"{SCORE_NAME[S]}: `D ≥ 2`" for S in Ss) + " | " + " | ".join(
            f"{SCORE_NAME[S]}: `D = 1`" for S in Ss) + " |")
        w("|---|" + "---|" * (2 * len(Ss)))
        for key, (other, label) in BUDGET_GAPS.items():
            rds = {S: budget_readings(rows, key, S, viol) for S in Ss}
            w(f"| {label} | " + " | ".join(_abt(pooled(rds[S])) for S in Ss) + " | "
              + " | ".join(_abt(pooled(rds[S], "D=1")) for S in Ss) + " |")
        tune = {S: Counter() for S in Ss}
        for r in rows:
            for S in Ss:
                g = (r.get("gap_tune") or {}).get(S)
                if g and r["D"] >= 2 and r["nature"] not in ("p_LN", "p_LN^*"):
                    tune[S][read(g[0], g[1])] += 1
        if any(sum(c.values()) for c in tune.values()):
            w("| `p_LN^*` − `p_LN` (exp-decay) | " + " | ".join(
                _abt({"ahead": tune[S]["ahead"], "tie": tune[S]["tie"], "behind": tune[S]["behind"]}) for S in Ss)
              + " | " + " | ".join("—" for _ in Ss) + " |")
        w("")
        w("Per cell kind and group:\n")
        w("| cell kind | group | `p*` − `p*_{N/10}` | `p*` − `p*_{10N}` |")
        w("|---|---|---|---|")
        rc, rf = budget_readings(rows, "gap_coarse", "R", viol), budget_readings(rows, "gap_fine", "R", viol)
        for key in sorted(k for k in set(rc) | set(rf) if k[2] == "D≥2"):
            w(f"| {SHORT[key[0]]} | {key[1]} | {_abt(rc.get(key, _blank()))} | {_abt(rf.get(key, _blank()))} |")
        w("\n(On `R_N`, `D ≥ 2`.)\n")

    # ---- 7 (tier 2)
    if tier >= 2:
        w(f"## 7. {ITEMS[6][0]}\n")
        w("`p*` against the [reference prior]({G}#reference-prior) `p_ref`, which ranks the parameters by interest "
          "instead of using the budget (spec §3.5): `δR = R_N(p*) − R_N(p_ref)`, ahead when negative. In the cones "
          "`p_ref = p_U`, the control where ranking is free: a tie or a loss is the expected result there, read "
          "against the fall-off `φ`, since in the square cone part of a loss is `p*`'s own tilt (§3.7). In the "
          "curvature cells `p_ref` is built. In exp-decay there is one `p_ref` per OQ-8 ranking: slowest rate first, "
          "fastest first, and at `D = 2` stiffest first. Rows where neither prior is at home; ahead / tie / behind, "
          "and the median `δR` over the rows at `D ≥ 2`.\n".replace("{G}", G))
        prd = pref_readings(rows, viol)
        Ds = sorted({k[2] for k in prd})
        w("| cell kind | `p_ref` | " + " | ".join(f"`D = {D}`" for D in Ds) + " | median `δR`, `D ≥ 2` |")
        w("|---|---|" + "---|" * (len(Ds) + 1))
        order = [k for k in KINDS if any(x[0] == k for x in prd)]
        for kind in order:
            for ranking in [x for x in ("slowest", "fastest", "stiffest", "p_ref") if any(k[:2] == (kind, x) for k in prd)]:
                vals = [g[0] for r in rows if kind_of(r) == kind and r["D"] >= 2 and r["nature"] != "p*"
                        and r["nature"] not in _pref_home(ranking, kind)
                        for g in [(r.get("delta_R_pref") or {}).get(ranking)] if g]
                label = pref_label(kind, ranking)
                counts = " | ".join(_abt(prd[(kind, ranking, D)]) if (kind, ranking, D) in prd else "—" for D in Ds)
                median = f"{np.median(vals):+.2f}" if vals else "—"
                w(f"| {SHORT[kind]} | {label} | {counts} | {median} |")
        w("")
        agree = ranking_agreement(rows, viol)
        for kind, c in agree.items():
            w(f"In {SHORT[kind]}, over the rows outside every compared prior's world, `p*` leads `p_ref` under every "
              f"ranking in {c['all']}, under some in {c['some']} and under none in {c['none']} (§3.7: a lead under only "
              "some rankings is reported as such).\n")
        if any(k in TIER2B_KINDS for k in kinds):
            w("Across tier 2b's knobs, `δR(p*, p_ref)` is drawn per nature in item 10's knob figures, below the gap "
              "to Jeffreys.\n")

    # ---- 8 (tier 1)
    if tier >= 1 and any(r.get("mean_shift") for r in rows):
        w(f"## 8. {ITEMS[7][0]}\n")
        w("§3.3's split of the one-step mismatch into the mean shift (where the predictive is centred) and the spread "
          "mismatch (how wide it is), each prior's terms averaged over the cell's rows where it is away. §3.3's "
          "`[guess]` is that the mean shift dominates Jeffreys' mismatch at large `D`. The calibration histogram is "
          "not computed yet.\n")
        sp = [p for p in ("p*", "p_J", "p_proj", "p_lat") if p in _priors(rows)]
        w("| cell | " + " | ".join(f"`{p}`: shift / spread" for p in sp) + " |")
        w("|---|" + "---|" * len(sp))
        for kind in [k for k in kinds if k in MAIN_KINDS]:
            for D in sorted(cells[kind]):
                out = []
                for p in sp:
                    a = [r["mean_shift"][p] for r in cells[kind][D].values()
                         if r.get("mean_shift") and p in r["mean_shift"] and r["nature"] != p]
                    b = [r["spread_mismatch"][p] for r in cells[kind][D].values()
                         if r.get("spread_mismatch") and p in r["spread_mismatch"] and r["nature"] != p]
                    out.append(f"{sum(a) / len(a):.3f} / {sum(b) / len(b):.3f}" if a and b else "—")
                w(f"| {kind}/D{D} | " + " | ".join(out) + " |")
        w("")

    # ---- pending
    w(pending_items_markdown(tier))

    # ---- 9
    w(f"## 9. {ITEMS[8][0]}\n")
    w("Test status per test, with the commit it last passed at: [`CODEGEN_LOG.md`](CODEGEN_LOG.md), *Test status*. "
      "The fast suite passed, 278 tests, on the code of `2c88065` (2026-11-28); the runner's tier 1 is pinned by "
      "`tests/test_002_runner.py` and `tests/test_002_runner_rows.py` (PLAN, *The runner, the report and their tests*). "
      "The last full fast and slow pass was on the source of `8d6f7aa`; the source behind "
      "these numbers (`69db1ec73125`) had targeted tests and bit-identity gates only, since its fast suite was "
      "stopped unfinished (CODEGEN_LOG, 2026-12-04; result red team m8).\n")

    # ---- 10
    w(f"## 10. {ITEMS[9][0]}\n")
    w("<span style=\"color: red\">**The result red team** ([`redteam-result.md`](redteam-result.md), 2026-12-06). Its "
      "one high-severity finding, F1, is resolved: few rates lies on the line of coinciding rates, where `p*` keeps "
      "atoms, so its trend there could not show transfer. Spec §3.7 now reads that trend beside each prior's mass near "
      "the nature's support (`d633428`), item 4 gives that mass, and the Summary's open question 1 states what the "
      "comparisons leave open. The medium and minor findings were applied or dismissed, each as recorded there.</span>\n")
    w("**§3.7's verdict, per budget-conscious prior and group of rows**: the gap to Jeffreys on `R_N`, the verdict's "
      "score, counted by reading over the rows at `D ≥ 2` (`D = 1` is the control): ahead / tie / behind, one column "
      "per cell kind. On the nested natures §3.7 also reads the trend (item 4).\n")

    def verdict_table(S: str, ks: list[str]) -> None:
        w("| prior | group | " + " | ".join(SHORT[k] for k in ks) + " |")
        w("|---|---|" + "---|" * len(ks))
        for p in [p for p in prots if shown(p, S)]:
            groups = sorted({k[1] for k in rd[(p, S)] if k[2] == "D≥2" and k[0] in ks},
                            key=lambda g: (g != "round robin", g != "worlds of p* and its relatives", g))
            for g in groups:
                cols = [_abt(rd[(p, S)][(k, g, "D≥2")]) if (k, g, "D≥2") in rd[(p, S)] else "—" for k in ks]
                w(f"| `{p}` | {g} | " + " | ".join(cols) + " |")
        w("")

    early = [k for k in kinds if k not in TIER2B_KINDS]
    knobs = [k for k in kinds if k in TIER2B_KINDS]
    verdict_table("R", early)
    if "r" in Ss:
        w("<details><summary>The same on `r_N`</summary>\n")
        verdict_table("r", early)
        w("</details>\n")
    if knobs:
        w("**Tier 2b across its knobs** (§2.4 reads the table per model, `σ` and `N`; §5.4's knobs). `p*` against "
          "Jeffreys (§3.7's verdict) and against `p_ref` (item 7) on `R_N`, as one knob moves from the base cell, at "
          "`D = 2` and 4: one line per nature present in every cell of the knob, where neither compared prior is at "
          "home; below zero `p*` does better; two errors as bars. The `σ` cells (filled) and the `N` cells (open) "
          "share the axis `σ/√N`, on which `R_N` depends alone (§2.1), so they replicate each other where they meet; "
          "the dotted line is the base cell. 2b's cast holds `p*` and none of the other protagonists; `r_N`, on "
          "which `σ` and `N` part ways, is not drawn.\n")
        w("![p* against Jeffreys and p_ref across resolution](figures/knobs_resolution.png)\n")
        w("![p* against Jeffreys and p_ref across the box, the taper and the fall-off](figures/knobs_shape.png)\n")
        rdp = rd[("p*", "R")]

        def knob_table(title: str, cols: list[tuple[str, str]]) -> None:
            cols = [(k, lab) for k, lab in cols if k in kinds]
            names = {k for k, _ in cols}
            groups = sorted({g for k, g, b in rdp if b == "D≥2" and k in names and k in TIER2B_KINDS},
                            key=lambda g: (g != "round robin", g))
            w(f"**{title}.**\n")
            w("| group | " + " | ".join(lab for _, lab in cols) + " |")
            w("|---|" + "---|" * len(cols))
            for g in groups:
                w(f"| {g} | " + " | ".join(_abt(rdp[(k, g, "D≥2")]) if (k, g, "D≥2") in rdp else "—"
                                           for k, _ in cols) + " |")
            w("")

        w("<details><summary>The verdict counts per knob value: `p*` against Jeffreys on `R_N`, `D ≥ 2`, ahead / "
          "tie / behind</summary>\n")
        for fam in ("exp_decay", "hypercone"):
            cells = sorted({(x, k) for ser in resolution_series(rows, fam).values() for x, k in ser})
            knob_table(f"{SHORT[fam + '/base']}, by `σ/√N`", [(k, f"{knob_label(k)} ({x:.3g})") for x, k in cells])
        for fam, knob, cells in SHAPE_SERIES:
            knob_table(f"{SHORT[fam + '/base']}, by {knob}",
                       [(k, f"{lab} (base)" if k.endswith("/base") else lab) for k, lab in cells])
        knob_table("The nested natures' cone, by fall-off (item 4)",
                   [("hypercone/nested", "½ (tier 2a)"), ("hypercone/nested_falloff0.1", "0.1")])
        w("</details>\n")
        if "r" in Ss:
            w(f"<details><summary>Tier 2b's verdicts on `r_N`, per cell kind ({len(knobs)} kinds)</summary>\n")
            verdict_table("r", knobs)
            w("</details>\n")
    inside = [r for r in rows if r["D_max"] is None]
    worst = max(inside, key=lambda r: (r["R_mean"]["p*"] - r["C_N"]) / r["R_mcse"]["p*"])
    z = (worst["R_mean"]["p*"] - worst["C_N"]) / worst["R_mcse"]["p*"]
    w(f"- **The cap** (spec (3.1.1)). On every row inside the agent's `Θ`, `R_N(p*) − C_N` is at most {z:+.1f} "
      f"errors ({cell_of(worst)}, {worst['nature']}).")
    solved = [(c, n, b) for c, cell in prov.get("cells", {}).items() for n, b in (cell.get("builds") or {}).items()
              if "converged" in b]
    sus = suspect_builds(prov)
    for c, n, v in sus:
        w(f"- **A broken build: `{n}` in {c} reports convergence with {v:.1f} nats of violation left.** Its scores "
          "there are those of a prior far from the minimax one; every gap involving it in that cell reads as a tie "
          "here, and its rows wait for a fix to the solver.")
    bad = [(c, n, b) for c, n, b in solved if b["converged"] is False]
    w(f"- **Solver.** {len(solved)} solver builds, {len(bad)} stopped unconverged"
      + (": " + "; ".join(f"`{n}` in {c} ({b['max_violation']:.4f})" for c, n, b in sorted(bad)) if bad else "")
      + ". Their gaps are read with the violation added (above).")
    certs = [(c, n, b["certificate"]) for c, n, b in solved if "certificate" in b]
    if certs:  # spec §6.5; a failed certificate stops its build, so every recorded one passed
        c0, n0, top = max(certs, key=lambda t: t[2]["worst_excess"])
        w(f"- **Certificates** (spec §6.5). {len(certs)} of {len(solved)} solver builds carry one, all passed; the "
          f"worst excess is {top['worst_excess']:+.2f} ± {top['worst_se']:.2f} nats (`{n0}` in {c0}).")
    if ("hypercone/nested", "nested:thick") in tracks:  # the cone at fall-off 0.5, as in tier 1
        thick = tracks[("hypercone/nested", "nested:thick")]
        pt = sum(r["mismatch_R"]["p*"] for r in thick.values()) / len(thick)
        cross = next((D for D in range(1, 200) if D > max(thick) and theta1_kl(W_CONE / 2, W_CONE, D) > pt), None)
        dev = max(abs(r["mismatch_R"]["p_J"] - theta1_kl(*NESTED_HALVES[n], r["D"]))
                  for n in NESTED_HALVES if ("hypercone/nested", n) in tracks
                  for r in tracks[("hypercone/nested", n)].values())
        w(f"- **The cone's thick half, where Jeffreys wins.** Jeffreys' θ1-marginal `∝ θ1^{{D−1}}` puts its mass on the "
          "thick half, inside Jeffreys' covered set (spec (3.2.3)). θ1 alone reproduces Jeffreys' `R_N` losses on both "
          f"halves within {dev:.2f} nats, and crosses `p*`'s mean loss on the thick half ({pt:.2f} nats) at "
          f"`D = {cross}` [estimate: θ1 alone, and `p*`'s loss taken as flat].")
    exp_rows = [r for r in rows if kind_of(r) == "exp_decay/base" and r["D"] >= 2
                and r["nature"] not in ("p_U", "p*", "p_J")]
    if exp_rows:
        vs_p = sum(r["mismatch_R"]["p_U"] < r["mismatch_R"]["p*"] for r in exp_rows)
        vs_j = sum(r["mismatch_R"]["p_U"] < r["mismatch_R"]["p_J"] for r in exp_rows)
        w(f"- **The uniform in exp-decay** has a lower `R_N` mismatch than `p*` in {vs_p} and than Jeffreys in {vs_j} of "
          f"the {len(exp_rows)} rows at `D ≥ 2` where none of the three is at home (point estimates), against spec "
          "§3.1's assumption that `p_U` degrades like Jeffreys there [guess, footnote `[^1-uniform]`]; under study in "
          "a maths note on concentration of measure (MB, 2026-11-28).")
    for name, (label, ref) in (checks or {}).items():
        same, shared = _identity_check(rows, ref)
        agree, both, flips = _reading_check(rows, ref)
        line = f"- **Against {label}.** "
        if shared:
            line += (f"Rows with the same cell, nature and draws: `R` identical on every common prior in {same} of "
                     f"{shared}" + (". The others are the nested and stress rows, whose seed stream moved when the "
                                    "later tier put its priors' own worlds before them. " if same < shared else ". "))
        line += f"Where both resolve `Δ^J(p*)` on `R_N`, the readings agree in {agree} of {both} rows"
        w(line + (": they differ in " + ", ".join(flips) if flips else "") + ".")
    w("")
    return "\n".join(L)


def pending_markdown(prov: dict) -> str:
    """A sentence naming the cells of the table's tier that are not in it yet: after one part
    of tier 1 (`run.py --tier 1a`), the other part's (MB, 2026-11-30). Empty when none are."""
    pending = sorted(prov.get("pending") or {})
    if not pending:
        return ""
    names = ", ".join(f"`{c}`" for c in pending)
    return (f" Not yet in the table: {len(pending)} of tier {int(prov.get('tier', 1))}'s cells, the other part's "
            f"or computed on other code ({names}); every reading below rests on the cells present.")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    default = next((HERE / "output" / d for d in ("tier2", "tier1", "tier0_S2000")
                    if (HERE / "output" / d / "results_table.json").exists()), HERE / "output" / "tier0_S2000")
    ap.add_argument("--table", default=str(default))
    ap.add_argument("--check", default=",".join(str(HERE / "output" / d) for d in ("tier0", "tier0_S2000", "tier1")),
                    help="earlier runs of the same cells, comma-separated; '' for none")
    args = ap.parse_args()
    table = Path(args.table)
    rows = widen_errors(json.loads((table / "results_table.json").read_text()))
    prov = json.loads((table / "provenance.json").read_text())
    if prov.get("excluded"):
        raise SystemExit(f"{table}: cells left out of the table: {prov['excluded']}")
    checks = {}
    for d in [Path(x) for x in args.check.split(",") if x]:
        if d.resolve() != table.resolve() and (d / "results_table.json").exists():
            ref = widen_errors(json.loads((d / "results_table.json").read_text()))
            checks[d.name] = (f"`{d.name}` (tier {ref[0]['tier']}, {ref[0]['S_q']} draws)", ref)
    figs = HERE / "figures"
    for kind in _kinds(rows):
        for S in _scores(rows):
            for slug, caption, natures, ncol in kind_heatmap_parts(rows, kind, S):
                figure_mismatch_by_nature(rows, figs / heatmap_file(kind, S, slug), kind, S, natures, ncol, caption)
    figure_mismatch_vs_D(rows, figs / "mismatch_vs_D.png")
    figure_tails(rows, figs / "tails.png", violations(prov))
    if any(k in TIER2B_KINDS for k in _kinds(rows)):
        figure_knobs_resolution(rows, figs / "knobs_resolution.png")
        figure_knobs_shape(rows, figs / "knobs_shape.png")
    priors, face_dims, support = {}, {}, {}
    for kind in [k for k in _kinds(rows) if "/twin" not in k and priors_files(table / "priors", k)]:
        figure_priors(table / "priors", kind, figs / _priors_file(kind))
        priors[kind], face_dims[kind] = {}, {}
        for D, f in priors_files(table / "priors", kind).items():
            meta, pr = read_priors(f)
            priors[kind][D] = {p: face_mass(meta, st, wt) for p, (st, wt, _) in pr.items()}
            face_dims[kind][D] = {p: face_dimension_mass(meta, st, wt) for p, (st, wt, _) in pr.items()}
            if kind in FEW_RATES_KINDS:
                support.setdefault(kind, {})[D] = {p: few_rates_support_mass(meta, st, wt) for p, (st, wt, _) in pr.items()}
    if int(prov.get("tier", 0)) >= 1:
        figure_budget_value(rows, figs / "budget_value.png")
    rel = str(table.resolve().relative_to(HERE)) if table.resolve().is_relative_to(HERE) else str(table)
    (HERE / "REPORT.md").write_text(build_report(rows, prov, rel + "/", checks, priors, face_dims, support))
    print(f"wrote {HERE / 'REPORT.md'} and figures in {figs}")


if __name__ == "__main__":
    main()
