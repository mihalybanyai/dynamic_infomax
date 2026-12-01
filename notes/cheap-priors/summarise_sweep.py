"""Summary and figure of the assumed-budget sweep (`budget_sweep.py`; notes/cheap-priors.md).

For each cell and nature: the paired gap to `p*` (`R_N(pmp*_M) − R_N(p*)`, nats, negative is
better) against the assumed budget `M`, with Jeffreys as `M = ∞`; the best `M`. Natures fall in
spec 002's groups: the round robin (the privileged-information priors' and Jeffreys' worlds), the
worlds of `p*` and its relatives, and the nested and stress natures. Figure `budget_sweep.png`:
one panel per cell kind, one thin line per row (cells at `D = 2, 3, 4` together), coloured by
group, with each group's median in bold.

Usage: uv run python notes/cheap-priors/summarise_sweep.py
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
FACTORS = (0.1, 0.3, 1.0, 3.0, 10.0, 30.0)
X_INF = 100.0
"""Where Jeffreys (`M = ∞`) is drawn on the log axis."""
RELATIVES = {"p*", "p*_N/10", "p*_10N", "p_lat", "p_proj", "p_LN^*"}
GROUPS = {"round robin": "#eb6834", "worlds of p* and its relatives": "#1d4e9e", "nested and stress": "#1baf7a"}
KINDS = (("exp_decay/base", "exp-decay"), ("hypercone/base", "square cone"), ("hypercone/nested", "fall-off cone"),
         ("hypercone/curv0.5", "curvature ½"), ("hypercone/curv0.25", "curvature ¼"))


def group_of(nature: str) -> str:
    if ":" in nature:
        return "nested and stress"
    return "worlds of p* and its relatives" if nature in RELATIVES else "round robin"


def load() -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted((HERE / "budget_sweep").glob("*.json"))]


def curves(res: dict) -> list[tuple[str, str, list[float], float]]:
    """Per row: (nature, group, gaps at FACTORS, gap of Jeffreys)."""
    out = []
    for row in res["rows"]:
        g = row["gap_pstar"]
        if not all(f"pmp*_{f:g}N" in g for f in FACTORS):
            continue
        out.append((row["nature"], group_of(row["nature"]), [g[f"pmp*_{f:g}N"][0] for f in FACTORS], g["p_J"][0]))
    return out


def best_budget(gaps: list[float], gj: float) -> str:
    vals = gaps + [gj]
    i = int(np.argmin(vals))
    return "∞ (Jeffreys)" if i == len(FACTORS) else f"{FACTORS[i]:g}N"


def main():
    results = load()
    by_kind = defaultdict(list)
    for res in results:
        by_kind[res["cell"].rsplit("/", 1)[0]].append(res)
    fig, axes = plt.subplots(1, len(KINDS), figsize=(3.3 * len(KINDS), 3.8), sharey=True, constrained_layout=True)
    xs = list(FACTORS) + [X_INF]
    table = []
    for ax, (kind, title) in zip(axes, KINDS):
        per_group = defaultdict(list)
        for res in sorted(by_kind.get(kind, []), key=lambda r: r["cell"]):
            for nature, grp, gaps, gj in curves(res):
                ys = gaps + [gj]
                per_group[grp].append(ys)
                ax.plot(xs, ys, color=GROUPS[grp], alpha=0.18, linewidth=0.8)
                table.append((res["cell"], nature, grp, best_budget(gaps, gj), min(ys)))
        for grp, rows in per_group.items():
            ax.plot(xs, np.median(np.array(rows), axis=0), color=GROUPS[grp], linewidth=2.4, marker="o", markersize=4,
                    label=f"{grp} (median)")
        ax.axhline(0, color="#c3c2b7", linewidth=1)
        ax.set_xscale("log")
        ax.set_xticks(xs)
        ax.set_xticklabels([f"{f:g}" for f in FACTORS] + ["∞"], fontsize=7)
        ax.set_xlabel("assumed budget M / N (∞: Jeffreys)", fontsize=8)
        ax.set_title(title, fontsize=10)
        ax.set_ylim(-1.0, 1.5)
        ax.grid(axis="y", color="#e1e0d9", linewidth=1)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    axes[0].set_ylabel("R_N(pmp*_M) − R_N(p*) (nats)")
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="outside upper center", ncol=3, frameon=False, fontsize=9)
    fig.savefig(HERE / "budget_sweep.png", dpi=140)
    print("best assumed budget, counted over rows, per group:")
    for grp in GROUPS:
        c = Counter(b for _, _, g, b, _ in table if g == grp)
        print(f"  {grp}: " + ", ".join(f"{k} {c[k]}" for k in [f"{f:g}N" for f in FACTORS] + ["∞ (Jeffreys)"] if c[k]))
    print("per cell kind, all rows:")
    for kind, title in KINDS:
        c = Counter(b for cell, _, _, b, _ in table if cell.startswith(kind + "/"))
        print(f"  {title}: " + ", ".join(f"{k} {c[k]}" for k in [f"{f:g}N" for f in FACTORS] + ["∞ (Jeffreys)"] if c[k]))
    (HERE / "budget_sweep_best.json").write_text(json.dumps(
        [{"cell": c, "nature": n, "group": g, "best": b, "best_gap": v} for c, n, g, b, v in table], indent=1))


if __name__ == "__main__":
    main()
