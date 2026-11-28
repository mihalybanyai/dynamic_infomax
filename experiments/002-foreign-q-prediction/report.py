"""Experiment 002's report: `REPORT.md` from the runner's tables (spec §6.4). Tier 0 so far.

Reads `results_table.json` and `provenance.json` from a run's output directory (by default
`output/tier0_S2000`, tier 0 at 2000 draws per row), and optionally a second run of the same
cells as a cross-check (`--check`, by default `output/tier0`, at 500). Writes `REPORT.md`
and `figures/mismatch_vs_D.png` beside this file. Items of §6.4 that tier 0 does not fill are
kept in place and marked with the tier that fills them.

Usage:
    uv run python experiments/002-foreign-q-prediction/report.py [--table DIR] [--check DIR]
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from math import log, sqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
Z_READ = 2.0
"""§3.7's "beyond Monte-Carlo error", read as more than two errors. §3.7 fixes no multiple;
this is Claude's reading, for MB to confirm."""
W_CONE = 50.0
"""The cone's base width `W` in tier 0's cells (`run.py`)."""

ITEMS: list[tuple[str, str]] = [
    ("The A&M Fig. 5 reproduction, with the eye-test approval note", "tier 0"),
    ("The table of mismatches", "tier 0, without `q̄` and the failure maps"),
    ("Along the rows: gaps and the exchange", "tier 0, `R_N` only"),
    ("Across `D`: the nested natures", "tier 0, one box, without the joint width"),
    ("The insurance reading and the tightness of the mass bound", "pending: `covered_J` and `mass_bound_gap` are not computed in tier 0"),
    ("The value of knowing the budget", "pending: tier 1 (`p*_{N/10}`, `p*_{10N}`, `p_LN^*`)"),
    ("Budget against ordering", "pending: tier 2 (`p_ref`)"),
    ("The two terms of §3.3 and the calibration histogram", "pending: with `r_N` (tier 1); tier 0 skips the split (MB, 2026-11-28)"),
    ("Test results", "pointer"),
    ("Notes", "tier 0"),
]
"""§6.4's ten items, in order, with what this report holds of each."""


def verdict(m: float, se: float) -> str:
    """`ahead` (negative gap) or `behind` beyond `Z_READ` errors; `tie` otherwise."""
    if se > 0 and m / se < -Z_READ:
        return "ahead"
    if se > 0 and m / se > Z_READ:
        return "behind"
    return "tie"


def escalate(m: float, se: float) -> bool:
    """§5.4: a gap whose error exceeds a tenth of its size gets more draws."""
    return se > abs(m) / 10


def exchange(world: dict, a: str, b: str) -> tuple[float, float]:
    """§2.4's exchange on `R_N` in one cell: what `a` loses in `b`'s world minus what `b`
    loses in `a`'s. `world` maps a nature's name to its row."""
    x, y = world[b], world[a]
    m = x["mismatch_R"][a] - y["mismatch_R"][b]
    return m, sqrt(x["mismatch_R_mcse"][a] ** 2 + y["mismatch_R_mcse"][b] ** 2)


def trend_gap(track: dict, a: str, b: str) -> tuple[float, float]:
    """On one nested nature, `a`'s rise in mismatch from the smallest `D` to the largest
    minus `b`'s, with its error. `track` maps `D` to the row."""
    lo, hi = track[min(track)], track[max(track)]
    m = (hi["mismatch_R"][a] - lo["mismatch_R"][a]) - (hi["mismatch_R"][b] - lo["mismatch_R"][b])
    se = sqrt(sum(r["mismatch_R_mcse"][p] ** 2 for r in (lo, hi) for p in (a, b)))
    return m, se


def theta1_kl(a: float, b: float, D: int, W: float = W_CONE) -> float:
    """KL from a nature uniform on `[a, b]` in θ1 to Jeffreys' θ1-marginal `D θ1^{D-1} / W^D`
    on `[0, W]`: the relevant datum's share of Jeffreys' mismatch on the cone's nested natures,
    whose cross-section stays below the noise (the approximation of spec §9.5)."""
    def xlogx(t: float) -> float:
        return t * log(t) - t if t > 0 else 0.0

    e_log = (xlogx(b) - xlogx(a)) / (b - a)
    return -log(b - a) - log(D) - (D - 1) * e_log + D * log(W)


NESTED_HALVES = {"nested:thin": (0.0, W_CONE / 2), "nested:thick": (W_CONE / 2, W_CONE)}


def cell_of(r: dict) -> str:
    return r["seed_stream"]["cell"]


def kind_of(r: dict) -> str:
    return cell_of(r).rsplit("/", 1)[0]


KINDS = {"exp_decay/base": "Exp-decay, base cell", "hypercone/base": "Square cone, base cell",
         "hypercone/nested": "Cone at fall-off 0.5 (the nested natures' cells)"}
SHORT = {"exp_decay/base": "exp-decay", "hypercone/base": "square cone", "hypercone/nested": "fall-off cone"}


def _grouped(items: list[tuple[str, str, int]]) -> str:
    """`(kind, group, D)` triples as "kind, group, `D = 2, 3`; ..."."""
    by: dict = defaultdict(list)
    for kind, g, D in items:
        by[(kind, g)].append(D)
    return "; ".join(f"{SHORT[k]}, {g}, `D = {', '.join(map(str, sorted(Ds)))}`" for (k, g), Ds in by.items())


def _priors(rows: list[dict]) -> list[str]:
    return [p for p in ("p*", "p_J", "p_U", "p_LN") if p in rows[0]["mismatch_R"]]


def _pm(m: float, se: float, nd: int = 2) -> str:
    """`m ± se`, with a third decimal on an error below 0.01 so that it does not print as 0."""
    return f"{m:.{nd}f} ± {se:.{nd if se >= 10 ** -nd else nd + 1}f}"


def _cells(rows: list[dict]) -> dict:
    """kind -> D -> nature -> row."""
    out: dict = defaultdict(lambda: defaultdict(dict))
    for r in rows:
        out[kind_of(r)][r["D"]][r["nature"]] = r
    return out


def _cells_provenance(prov: dict) -> str:
    """A sentence on where the cells were computed, when that differs from the run's head: a
    reused cell may come from an earlier commit, or uncommitted code, with the same source
    and runner hashes (its label says so)."""
    heads = {(c.get("git_head", "")[:7], bool(c.get("git_dirty"))) for c in prov.get("cells", {}).values()}
    if heads == {(prov["git_head"][:7], bool(prov["git_dirty"]))}:
        return ""
    where = ", ".join(f"`{h}`" + (" with uncommitted changes" if d else "") for h, d in sorted(heads))
    return (f" Its cells were computed at {where}, under the same source and runner hashes as `{prov['git_head'][:7]}`, "
            "so the code is the same (`run.py`, *Reuse*).")


def pending_items_markdown() -> str:
    def why(s: str) -> str:
        s = s[len("pending: "):]
        return s[0].upper() + s[1:]

    return "\n".join(f"## {k}. {t}\n\nPending. {why(s)}.\n" for k, (t, s) in enumerate(ITEMS, 1) if s.startswith("pending"))


# ----------------------------------------------------------------------------- the readings

def away_rows(rows: list[dict]) -> list[dict]:
    """Rows where `Δ^J(p*)` is formed and `p*` is not at home."""
    return [r for r in rows if r["nature"] not in ("p*", "p_J") and "p*" in r["gap_J"]]


def group_of(r: dict) -> str:
    n = r["nature"]
    if n.startswith("nested"):
        return n.split(":")[1].replace("_", " ") + " (nested)"
    if n.startswith("stress"):
        return "interior (stress)"
    return f"{n}'s world (round robin)"


def readings(rows: list[dict]) -> dict:
    """p*'s gap to Jeffreys in every row where neither is at home, read per group."""
    out: dict = defaultdict(lambda: {"ahead": [], "behind": [], "tie": []})
    for r in away_rows(rows):
        m, se = r["gap_J"]["p*"]["R"]
        key = (kind_of(r), group_of(r), "D=1" if r["D"] == 1 else "D≥2")
        out[key][verdict(m, se)].append(r["D"])
    return out


def best_away(row: dict) -> str:
    mm = {p: v for p, v in row["mismatch_R"].items() if p != row["nature"]}
    return min(mm, key=mm.get)


# ----------------------------------------------------------------------------- the figure

def figure_mismatch_vs_D(rows: list[dict], path: Path) -> None:
    """§6.1's `mismatch_vs_D.png`, tier 0's part: each prior's mismatch against the agent's
    `D` on every nested nature, with two errors as bars; on the cone's natures, Jeffreys'
    loss from θ1 alone, dashed."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    style = {"p*": ("#2a78d6", "o"), "p_J": ("#eb6834", "s"), "p_U": ("#1baf7a", "^"), "p_LN": ("#eda100", "D")}
    panels = [("exp_decay/base", "nested:few_rates", "Exp-decay, few rates"),
              ("hypercone/nested", "nested:thin", "Cone, thin half"),
              ("hypercone/nested", "nested:thick", "Cone, thick half")]
    cells = _cells(rows)
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.6), constrained_layout=True)
    for ax, (kind, nat, title) in zip(axes, panels):
        Ds = sorted(D for D in cells[kind] if nat in cells[kind][D])
        track = [cells[kind][D][nat] for D in Ds]
        for p in _priors(track):
            c, mk = style[p]
            ax.errorbar(Ds, [r["mismatch_R"][p] for r in track], yerr=[2 * r["mismatch_R_mcse"][p] for r in track],
                        color=c, marker=mk, markersize=6, linewidth=2, capsize=2, label=p)
        if nat in NESTED_HALVES:
            a, b = NESTED_HALVES[nat]
            ax.plot(Ds, [theta1_kl(a, b, D) for D in Ds], color=style["p_J"][0], linestyle="--", linewidth=1.5,
                    label="p_J from θ1 alone")
        ax.set_title(title, fontsize=11)
        ax.set_xlabel("agent's D")
        ax.set_xticks(Ds)
        ax.set_ylim(bottom=0)
        ax.grid(axis="y", color="#e1e0d9", linewidth=1)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    axes[0].set_ylabel("mismatch on R_N (nats)")
    handles, labels = [], []
    for ax in axes:
        for h, lab in zip(*ax.get_legend_handles_labels()):
            if lab not in labels:
                handles.append(h)
                labels.append(lab)
    fig.legend(handles, labels, loc="outside upper center", ncol=len(labels), frameon=False, fontsize=9)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _nature_order(natures: set) -> list[str]:
    own = [p for p in ("p*", "p_J", "p_U", "p_LN") if p in natures]
    return own + sorted(n for n in natures if n not in own)


def _nature_title(n: str) -> str:
    if ":" in n:
        kind, name = n.split(":")
        return f"{name.replace('_', ' ')} ({kind})"
    return f"{n}'s world"


def figure_mismatch_by_nature(rows: list[dict], path: Path) -> None:
    """The table of item 2 as heat maps, one per cell kind and nature: the agent's `D` in rows,
    priors in columns, colour the mismatch on one shared scale (square root, so that small
    and large losses both read). Home cells are grey; the lowest prior away from home in each
    row is outlined; † marks a mismatch beyond the cap."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import PowerNorm
    from matplotlib.patches import Rectangle

    cells = _cells(rows)
    vmax = max(v for r in rows for p, v in r["mismatch_R"].items() if p != r["nature"])
    norm = PowerNorm(0.5, vmin=0.0, vmax=vmax)
    cmap = plt.get_cmap("Blues")
    layout = {k: _nature_order({n for D in cells[k] for n in cells[k][D]}) for k in KINDS}
    ncol = max(len(v) for v in layout.values())
    fig, axes = plt.subplots(len(KINDS), ncol, figsize=(2.35 * ncol + 0.8, 2.25 * len(KINDS)), squeeze=False,
                             constrained_layout=True)
    for i, (kind, natures) in enumerate(layout.items()):
        Ds = sorted(cells[kind])
        ps = _priors([r for r in rows if kind_of(r) == kind])
        for j in range(ncol):
            ax = axes[i][j]
            if j >= len(natures):
                ax.axis("off")
                continue
            nat = natures[j]
            ax.set_xlim(-0.5, len(ps) - 0.5)
            ax.set_ylim(len(Ds) - 0.5, -0.5)
            for a, D in enumerate(Ds):
                r = cells[kind][D].get(nat)
                if r is None:
                    continue
                away = {p: r["mismatch_R"][p] for p in ps if p != nat}
                best = min(away, key=away.get)
                for b, p in enumerate(ps):
                    if p == nat:
                        ax.add_patch(Rectangle((b - 0.5, a - 0.5), 1, 1, facecolor="#e1e0d9", edgecolor="white", lw=2))
                        ax.text(b, a, "home", ha="center", va="center", fontsize=7.5, color="#52514e")
                        continue
                    v = r["mismatch_R"][p]
                    ax.add_patch(Rectangle((b - 0.5, a - 0.5), 1, 1, facecolor=cmap(norm(v)), edgecolor="white", lw=2))
                    dagger = "†" if (r.get("beyond_cap") or {}).get(p) else ""
                    ax.text(b, a, f"{v:.2f}{dagger}", ha="center", va="center", fontsize=8,
                            color="white" if norm(v) > 0.55 else "#0b0b0b")
                    if p == best:
                        ax.add_patch(Rectangle((b - 0.44, a - 0.44), 0.88, 0.88, fill=False, edgecolor="#eb6834", lw=2))
            ax.set_xticks(range(len(ps)), ps, fontsize=8)
            ax.set_yticks(range(len(Ds)), [f"D={D}" for D in Ds], fontsize=8)
            ax.tick_params(length=0)
            for s in ax.spines.values():
                s.set_visible(False)
            ax.set_title(_nature_title(nat), fontsize=9)
        axes[i][0].set_ylabel(SHORT[kind], fontsize=10)
    sm = plt.cm.ScalarMappable(norm=norm, cmap=cmap)
    cb = fig.colorbar(sm, ax=axes, shrink=0.5, pad=0.01)
    cb.set_label("mismatch on R_N (nats)", fontsize=9)
    cb.ax.tick_params(labelsize=8)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ----------------------------------------------------------------------------- the report

def build_report(rows: list[dict], prov: dict, table_dir: str, check: list[dict] | None, figure: str,
                 heatmap: str = "figures/mismatch_by_nature.png") -> str:
    cells = _cells(rows)
    S_q = rows[0]["S_q"]
    G = "../../GLOSSARY.md"
    L: list[str] = []
    w = L.append

    # what the report claims, from the readings
    rd = readings(rows)
    n_ahead = sum(len(v["ahead"]) for k, v in rd.items() if k[2] == "D≥2")
    n_all = sum(len(x) for k, v in rd.items() if k[2] == "D≥2" for x in v.values())
    behind = [(k[0], k[1], D) for k, v in rd.items() if k[2] == "D≥2" for D in v["behind"]]
    exp_rows = [r for r in rows if kind_of(r) == "exp_decay/base" and r["D"] >= 2 and r["nature"] != "p_U"]
    pU_best = sum(best_away(r) == "p_U" for r in exp_rows)

    w("# Experiment 002 — report (partial: tier 0)\n")
    w(f"**Status.** Partial: tier 0 of [`PLAN.md`](PLAN.md), §3.7's verdict on `R_N` with `p*`, `p_J`, `p_U` and, in "
      f"exp-decay, `p_LN`, at `D = 1`–4 and {S_q} draws per row. Items 5–8 of spec §6.4 wait for later tiers. Generated "
      f"by `report.py` from `{table_dir}` (git `{prov['git_head'][:7]}`{', dirty' if prov['git_dirty'] else ''}, "
      f"source hash `{prov['src_hash'][:12]}`, seed {prov['seed']}; its cells took "
      f"{sum(c['seconds'] for c in prov['cells'].values()):.0f} s of compute in all); the tables are gitignored, "
      "and the run regenerates them."
      + _cells_provenance(prov) + "\n")
    w(f"**Claims.** Away from both their homes, `p*` beats [Jeffreys]({G}#jeffreys-prior) beyond two errors in "
      f"{n_ahead} of {n_all} rows at `D ≥ 2`, and loses in {len(behind)}: " + _grouped(behind)
      + f". In exp-decay the uniform in ξ, which takes its coordinates from the task, is the best prior away from "
      f"home in {pU_best} of the {len(exp_rows)} other rows at `D ≥ 2`.\n")
    w("**To decide (MB).** Whether §3.7's \"beyond Monte-Carlo error\" means two errors, as read here "
      f"(`Z_READ = {Z_READ}`).\n")
    w("Mismatches are `D_KL(m_q‖m_π)` in nats, the prior-dependent part of `R_N` (spec (2.1.2)), with one "
      "Monte-Carlo error. A difference of mismatches within a row is a difference of scores. `D = 1` is the control: "
      "it has no direction below the noise, so there is no "
      f"[co-volume]({G}#co-volume) to separate the priors.\n")

    # 1
    w(f"## 1. {ITEMS[0][0]}\n")
    w("`I/log 2` and `max_θ b/log 2` against `D` in exp-decay, for `p*`, `p_J` and `p_LN`, from the eye test: "
      "[`tests/figures/002_foreign_q_prediction/eyetest_am_fig5.png`](../../tests/figures/002_foreign_q_prediction/eyetest_am_fig5.png). "
      "Approved by MB (2026-11-27; rerun pixel-identical after the implementation red-team). The rows at "
      "`D = 5, 7, 11` are reused under a pin (PLAN, *Caches and reuse*). `p_LN^*` and `p_proj` join in tier 1. "
      "The approval and `I` against A&M's values are in [`CODEGEN_LOG.md`](CODEGEN_LOG.md), *Eye test status*.\n")

    # 2
    w(f"## 2. {ITEMS[1][0]}\n")
    w(f"One map per cell kind and [nature]({G}#nature): the agent's `D` in rows, priors in columns, darker for a "
      "larger mismatch (one scale for all maps). `home` marks the prior the nature equals, an orange outline the "
      "lowest mismatch away from home in each row, and † a mismatch beyond the cap (spec §3.7: the prior's "
      "redundancy exceeds `C_N` by more than four errors plus `p*`'s capacity gap, so `p*` wins that cell by "
      "theorem and its size is the finding). The hypercone's nested natures lie outside the agent's `Θ` and carry "
      "no label.\n")
    w(f"![Mismatch per nature, D by prior]({heatmap})\n")
    w("The numbers, with one Monte-Carlo error, follow, natures in rows and priors in columns, with each column's "
      "largest and mean mismatch away from home. `q̄`, the reference for those column summaries (§2.5), joins in a "
      "later tier, as do the failure maps.\n")
    w("<details><summary>Tables of mismatches</summary>\n")
    for kind, title in KINDS.items():
        ps = _priors([r for r in rows if kind_of(r) == kind])
        w(f"**{title}.**\n")
        w("| `D` | nature | " + " | ".join(f"`{p}`" for p in ps) + " | `C_N` |")
        w("|---|---|" + "---|" * len(ps) + "---|")
        away = defaultdict(list)
        for D in sorted(cells[kind]):
            for nat, r in cells[kind][D].items():
                vals = []
                for p in ps:
                    if p == nat:
                        vals.append("home")
                        continue
                    away[p].append(r["mismatch_R"][p])
                    mark = "†" if (r.get("beyond_cap") or {}).get(p) else ""
                    vals.append(_pm(r["mismatch_R"][p], r["mismatch_R_mcse"][p]) + mark)
                w(f"| {D} | {nat} | " + " | ".join(vals) + f" | {r['C_N']:.2f} |")
        w("| | largest | " + " | ".join(f"{max(away[p]):.2f}" for p in ps) + " | |")
        w("| | mean | " + " | ".join(f"{sum(away[p]) / len(away[p]):.2f}" for p in ps) + " | |\n")

    w("</details>\n")

    # 3
    w(f"## 3. {ITEMS[2][0]}\n")
    w("`Δ^J = R_N(p*) − R_N(p_J)` and `Δ^pi`, the gap to the best privileged-information prior "
      f"([deployable prior]({G}#deployable-prior)) other than the row's "
      "own (`p_U`, `p_LN`; spec §2.4), per row where they are formed and `p*` is away. Read at two errors: *ahead* "
      "(negative), *behind* or *tie*; ‡ marks a gap that §5.4 would rerun at more draws (error above a tenth of the "
      "gap). The pairwise gaps between protagonists wait for `p_lat` and `p_proj` (tier 1).\n")
    w("| cell | nature | `Δ^J(p*)` | reading | `Δ^pi(p*)` | reading |")
    w("|---|---|---|---|---|---|")
    for kind in KINDS:
        for D in sorted(cells[kind]):
            for nat, r in cells[kind][D].items():
                if nat == "p*" or "p*" not in r["gap_J"]:
                    continue
                m, se = r["gap_J"]["p*"]["R"]
                gpi = r["gap_pi"].get("p*", {}).get("R")
                pi_cell = (f"{_pm(*gpi)} | {verdict(*gpi)}{'‡' if escalate(*gpi) else ''}" if gpi else "— | —")
                w(f"| {kind}/D{D} | {nat} | {_pm(m, se)} | {verdict(m, se)}{'‡' if escalate(m, se) else ''} | {pi_cell} |")
    w("")
    w("**The exchange** (spec §2.4): what the first prior loses in the second's world minus what the second loses "
      "in the first's. Negative: the first loses less away.\n")
    pairs = [("p*", "p_J"), ("p*", "p_U"), ("p_J", "p_U"), ("p*", "p_LN"), ("p_J", "p_LN"), ("p_U", "p_LN")]
    w("| cell | " + " | ".join(f"`{a}` vs `{b}`" for a, b in pairs) + " |")
    w("|---|" + "---|" * len(pairs))
    for kind in KINDS:
        for D in sorted(cells[kind]):
            world = cells[kind][D]
            vals = []
            for a, b in pairs:
                if a in world and b in world:
                    e, se = exchange(world, a, b)
                    vals.append(f"{_pm(e, se)} ({verdict(e, se)})")
                else:
                    vals.append("—")
            w(f"| {kind}/D{D} | " + " | ".join(vals) + " |")
    w("")

    # 4
    w(f"## 4. {ITEMS[3][0]}\n")
    w(f"![Mismatch against D on the nested natures]({figure})\n")
    w("Each prior's mismatch on a nature fixed once, as the agent frees more directions (spec §2.3). Tier 0's cast "
      "is the same at every `D`, so the full-cast and fixed-cast trends coincide. The submodel's own floor "
      "(`floor_sub`, the loss of an oracle that knows `θ` but fixes the ignored directions) is at most 0.03 nats in "
      "the cone. On the cone's natures the table adds Jeffreys' loss from θ1 alone, the KL from the nature's θ1 law "
      "(uniform on half of `[0, W]`) to Jeffreys' θ1-marginal `D θ1^{D−1}/W^D`, whose cross-section stays below the "
      "noise (the approximation of spec §9.5).\n")
    w("| nature | `D` | `p*` | `p_J` | `p_J`, θ1 alone | `p_U` | `p_LN` | `floor_sub` |")
    w("|---|---|---|---|---|---|---|---|")
    tracks = {}
    for kind, nat in (("exp_decay/base", "nested:few_rates"), ("hypercone/nested", "nested:thin"), ("hypercone/nested", "nested:thick")):
        track = {D: cells[kind][D][nat] for D in sorted(cells[kind]) if nat in cells[kind][D]}
        tracks[nat] = track
        for D, r in track.items():
            mm, se = r["mismatch_R"], r["mismatch_R_mcse"]
            th = f"{theta1_kl(*NESTED_HALVES[nat], D):.2f}" if nat in NESTED_HALVES else "—"
            ln = _pm(mm["p_LN"], se["p_LN"]) if "p_LN" in mm else "—"
            fs = f"{r['floor_sub']:.4f}" if r.get("floor_sub") is not None else "—"
            w(f"| {nat} | {D} | {_pm(mm['p*'], se['p*'])} | {_pm(mm['p_J'], se['p_J'])} | {th} | "
              f"{_pm(mm['p_U'], se['p_U'])} | {ln} | {fs} |")
    w("")
    w("**Trend** (spec §3.7: whether `p*`'s loss grows more slowly with `D` than Jeffreys' does): `p*`'s rise from "
      "`D = 1` to 4 minus Jeffreys'.\n")
    w("| nature | rise of `p*` minus rise of `p_J` | reading |")
    w("|---|---|---|")
    for nat, track in tracks.items():
        m, se = trend_gap(track, "p*", "p_J")
        w(f"| {nat} | {_pm(m, se)} | {'supported' if verdict(m, se) == 'ahead' else ('refuted' if verdict(m, se) == 'behind' else 'tie')} |")
    w("")

    # 5-8
    w(pending_items_markdown())

    # 9
    w(f"## 9. {ITEMS[8][0]}\n")
    w("Test status per test, with the commit it last passed at: [`CODEGEN_LOG.md`](CODEGEN_LOG.md), *Test status*. "
      "Both suites passed at `c742a06` (fast 236, slow 35). The changes since, `split=False` (T10's third test) and "
      "the runner's labels (`tests/test_002_runner.py`), passed alone, with the score and pipeline files, at "
      "`973345b`. T22(d)'s joint-width ratio joins with item 4's joint width.\n")

    # 10
    w(f"## 10. {ITEMS[9][0]}\n")
    w("**§3.7's reading for `p*`**, the only budget-conscious prior in tier 0: its gap to Jeffreys, counted by "
      "reading, per group of rows where neither is at home. The groups' own criteria (trend on few rates; trend and "
      "level on the cone's natures) are in item 4.\n")
    w("| cell kind | group | `D = 1`: ahead / tie / behind | `D ≥ 2`: ahead / tie / behind |")
    w("|---|---|---|---|")
    groups = sorted({(k[0], k[1]) for k in rd})
    for kind, g in groups:
        def cnt(band):
            v = rd.get((kind, g, band), {"ahead": [], "tie": [], "behind": []})
            return f"{len(v['ahead'])} / {len(v['tie'])} / {len(v['behind'])}"
        w(f"| {KINDS[kind]} | {g} | {cnt('D=1')} | {cnt('D≥2')} |")
    w("")
    exch = [(kind, D) + exchange(cells[kind][D], "p*", "p_J") for kind in KINDS for D in sorted(cells[kind])]
    neg = sum(verdict(e, se) == "ahead" for kind, D, e, se in exch if D >= 2)
    n2 = sum(1 for kind, D, e, se in exch if D >= 2)
    w(f"- **Round robin.** The exchange with Jeffreys favours `p*` beyond two errors in {neg} of {n2} cells at "
      "`D ≥ 2`, and grows with `D` in every cell kind (item 3).")
    inside = [r for r in rows if r["D_max"] is None]
    worst = max(inside, key=lambda r: (r["R_mean"]["p*"] - r["C_N"]) / r["R_mcse"]["p*"])
    z = (worst["R_mean"]["p*"] - worst["C_N"]) / worst["R_mcse"]["p*"]
    w(f"- **The cap** (spec (3.1.1)). On every row inside the agent's `Θ`, `R_N(p*) − C_N` is at most {z:+.1f} "
      f"errors ({cell_of(worst)}, {worst['nature']}).")
    builds = {cell_of(r): r["builds"] for r in rows if r.get("builds")}
    solved = [(c, n, b) for c, bs in builds.items() for n, b in bs.items() if "converged" in b]
    if solved:
        bad = [(c, n, b) for c, n, b in solved if not b["converged"]]
        names = sorted({n for _, n, _ in solved})
        viol = max(b["max_violation"] for _, _, b in solved)
        w(f"- **Solver.** Of {len(solved)} solver builds ({', '.join(f'`{n}`' for n in names)}), "
          + (f"{len(bad)} stopped unconverged: " + "; ".join(f"`{n}` in {c}, {b['max_violation']:.4f} nats short"
                                                          for c, n, b in bad) if bad else "all converged")
          + f". The largest remaining violation is {viol:.1e} nats (spec §4.2's rule: `10^-3` for adding candidates, "
          "`2·10^-3` for the equalizer).")
    else:
        conv = all(r["pstar_converged"] for r in rows)
        viol = max(r["pstar_max_violation"] for r in rows)
        w(f"- **Solver.** `p*` {'converged in every cell' if conv else 'did NOT converge in every cell'}; its largest "
          f"remaining violation is {viol:.1e} nats (spec §4.2's rule: `10^-3` for adding candidates, `2·10^-3` for "
          "the equalizer).")
    thick = tracks["nested:thick"]
    pstar_thick = sum(r["mismatch_R"]["p*"] for r in thick.values()) / len(thick)
    cross = next((D for D in range(1, 200) if D > max(thick) and theta1_kl(W_CONE / 2, W_CONE, D) > pstar_thick), None)
    dev = max(abs(r["mismatch_R"]["p_J"] - theta1_kl(*NESTED_HALVES[n], r["D"]))
              for n in NESTED_HALVES for r in tracks[n].values())
    w(f"- **The cone's thick half, where Jeffreys wins.** Jeffreys' θ1-marginal `∝ θ1^{{D−1}}` puts its mass on the "
      "thick half, so a nature there lies in Jeffreys' covered set (spec (3.2.3)), and Jeffreys' loss falls before "
      "it rises. θ1 alone reproduces Jeffreys' losses on both halves within "
      f"{dev:.2f} nats. Taken further, it crosses `p*`'s mean loss on the thick half ({pstar_thick:.2f} nats) at "
      f"`D = {cross}` [estimate: θ1 alone, and `p*`'s loss taken as flat]. Tier 0 does not reach it.")
    w(f"- **The uniform in exp-decay.** The best prior away from home in {pU_best} of {len(exp_rows)} rows at "
      "`D ≥ 2`, against spec §3.1's assumption that `p_U` degrades like Jeffreys there [guess, footnote "
      "`[^1-uniform]`]. It still loses the exchange with `p*` (item 3). Under study in a maths note on what "
      "concentration of measure predicts (MB, 2026-11-28).")
    stress = [(k, D, verdict(*r["gap_J"]["p*"]["R"])) for r in away_rows(rows) if r["nature"].startswith("stress")
              for k, D in [(kind_of(r), r["D"])]]
    if stress:
        lost = sorted(D for k, D, v in stress if v == "behind")
        won = sorted(D for k, D, v in stress if v == "ahead")
        w("- **The interior stress nature**, a smooth nature in the bulk, aimed at `p*`'s discreteness (spec §2.3), "
          f"puts `p*` behind Jeffreys at `D = {', '.join(map(str, lost)) or 'none'}` and ahead at "
          f"`D = {', '.join(map(str, won)) or 'none'}` (square cone).")
    others = [b for b in behind if "thick" not in b[1] and "stress" not in b[1]]
    if others:
        w("- **Not explained by §3:** " + _grouped(others) + ": `p*` behind Jeffreys, within the cap.")
    if check is not None:
        ref = {(cell_of(r), r["nature"]): r for r in check}
        both, agree, flips = 0, 0, []
        for r in away_rows(rows):
            c = ref.get((cell_of(r), r["nature"]))
            if c is None or "p*" not in c["gap_J"]:
                continue
            v1, v0 = verdict(*r["gap_J"]["p*"]["R"]), verdict(*c["gap_J"]["p*"]["R"])
            if v1 != "tie" and v0 != "tie":
                both += 1
                agree += v1 == v0
                if v1 != v0:
                    flips.append(f"{cell_of(r)} {r['nature']}")
        w(f"- **Against the run at {check[0]['S_q']} draws.** Where both runs resolve `Δ^J(p*)`, the readings agree "
          f"in {agree} of {both} rows" + (": they differ in " + ", ".join(flips) if flips else "") + ".")
    w("")
    return "\n".join(L)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--table", default=str(HERE / "output" / "tier0_S2000"))
    ap.add_argument("--check", default=str(HERE / "output" / "tier0"), help="a second run of the same cells; '' for none")
    args = ap.parse_args()
    table = Path(args.table)
    rows = json.loads((table / "results_table.json").read_text())
    prov = json.loads((table / "provenance.json").read_text())
    if prov.get("excluded"):
        raise SystemExit(f"{table}: cells left out of the table: {prov['excluded']}")
    check = json.loads((Path(args.check) / "results_table.json").read_text()) if args.check else None
    fig = HERE / "figures" / "mismatch_vs_D.png"
    figure_mismatch_vs_D(rows, fig)
    figure_mismatch_by_nature(rows, HERE / "figures" / "mismatch_by_nature.png")
    rel = str(table.resolve().relative_to(HERE)) if table.resolve().is_relative_to(HERE) else str(table)
    text = build_report(rows, prov, rel + "/", check, "figures/mismatch_vs_D.png")
    (HERE / "REPORT.md").write_text(text)
    print(f"wrote {HERE / 'REPORT.md'} and {fig}")


if __name__ == "__main__":
    main()
