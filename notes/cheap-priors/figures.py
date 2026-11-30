"""Figures for notes/cheap-priors.md: `tails_tier0.png` (each prior's largest mismatch outside
`p*`'s world against `D`, per cell kind, from `results_tier0.json`) and `scaling.png` (the
packing prior's build time and its information short of `C_N` against `D`, from
`results_scaling.json`). Colours: spec 002's report palette (`report.STYLE`), the packing prior
in the hue of a prior these figures do not show.

Usage: uv run python notes/cheap-priors/figures.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from summarise import summarise  # noqa: E402

INK, GRID = "#52514e", "#e1e0d9"
SERIES = {  # name: (label, colour, marker, line style)
    "p*": ("p*", "#1d4e9e", "o", "-"),
    "pack1+BA30": ("packing + BA (pmp*)", "#8e44c9", "D", "-"),
    "one_U": ("one IS round from the uniform", "#d14f9a", "X", "--"),
    "p_proj": ("p_proj", "#3d9be9", "P", "-"),
    "projJ": ("Jeffreys collapsed onto faces", "#6b6a63", "v", ":"),
    "p_J": ("Jeffreys", "#eb6834", "s", "-"),
}
KINDS = (("exp_decay/base", "exp-decay"), ("hypercone/base", "square cone"), ("hypercone/nested", "fall-off cone"))


def _tidy(ax):
    ax.grid(axis="y", color=GRID, linewidth=1)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)


def tails_figure(path: Path) -> None:
    s = summarise(json.loads((HERE / "results_tier0.json").read_text()))
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.4), constrained_layout=True, sharey=True)
    for ax, (kind, title) in zip(axes, KINDS):
        Ds = sorted(int(c.rsplit("/D", 1)[1]) for c in s if c.startswith(kind + "/"))
        for p, (lab, c, mk, ls) in SERIES.items():
            ys = [s[f"{kind}/D{D}"][p]["tail"] for D in Ds]
            ax.plot(Ds, ys, color=c, marker=mk, linestyle=ls, linewidth=1.6, markersize=5, label=lab)
        ax.set_title(title, fontsize=10)
        ax.set_xticks(Ds)
        ax.set_xlabel("D")
        _tidy(ax)
    axes[0].set_ylabel("largest mismatch outside p*'s world (nats)")
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="outside upper center", ncol=3, frameon=False, fontsize=9)
    fig.savefig(path, dpi=140)
    plt.close(fig)


def scaling_figure(path: Path) -> None:
    """Cost, information short of `C_N`, and the loss in `p*`'s own world, against `D`."""
    series = []  # (label, colour, marker, line style, rows)
    rs_u = json.loads((HERE / "results_scaling.json").read_text())
    face_path = HERE / "results_scaling_face.json"
    rs_f = json.loads(face_path.read_text()) if face_path.exists() else []
    for fam, mk, fl in (("exp_decay", "o", "exp-decay"), ("hypercone", "s", "square cone")):
        for bud, ls in ((1, "-"), (10, "--")):
            bl = "N" if bud == 1 else "10N"
            for rows, colour, pl in ((rs_u, "#8e44c9", "uniform pool"), (rs_f, "#d14f9a", "face-seeded pool")):
                sel = sorted((r for r in rows if r["family"] == fam and r["budget"] == bud), key=lambda r: r["D"])
                if sel:
                    series.append((f"pmp*, {pl}: {fl}, {bl}", colour, mk, ls, sel))
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(15, 4.4), constrained_layout=True)
    seen_p = set()
    for label, colour, mk, ls, sel in series:
        D = [r["D"] for r in sel]
        a.plot(D, [r["t_pmp_total"] for r in sel], color=colour, marker=mk, linestyle=ls, label=label)
        key = (sel[0]["family"], sel[0]["budget"])
        ps = [(r["D"], r["t_pstar_cache"]) for r in sel if r.get("t_pstar_cache")]
        if ps and key not in seen_p:
            seen_p.add(key)
            fl = "exp-decay" if key[0] == "exp_decay" else "square cone"
            a.plot(*zip(*ps), color=SERIES["p*"][1], marker=mk, linestyle=ls, label=f"p*: {fl}, {'N' if key[1] == 1 else '10N'}")
        gi = [(r["D"], r["C_N_minus_I"]) for r in sel if "C_N_minus_I" in r]
        if gi:
            b.plot(*zip(*gi), color=colour, marker=mk, linestyle=ls)
        gp = [(r["D"], r["gap_pstar_world"][0]) for r in sel if "gap_pstar_world" in r]
        if gp:
            c.plot(*zip(*gp), color=colour, marker=mk, linestyle=ls)
    a.set_yscale("log")
    a.set_ylabel("build time (s)")
    a.set_title("cost", fontsize=10)
    b.set_ylabel("C_N − I(pmp*) (nats)")
    b.set_title("information short of p*'s", fontsize=10)
    c.set_yscale("symlog", linthresh=0.05)
    c.set_ylabel("R_N(pmp*) − R_N(p*) in p*'s world (nats)")
    c.set_title("loss in p*'s own world", fontsize=10)
    for ax in (a, b, c):
        ax.axhline(0, color="#c3c2b7", linewidth=1)
        ax.set_xlabel("D")
        _tidy(ax)
    h, lab = a.get_legend_handles_labels()
    fig.legend(h, lab, loc="outside right center", fontsize=7, frameon=False)
    fig.savefig(path, dpi=140)
    plt.close(fig)


if __name__ == "__main__":
    tails_figure(HERE / "tails_tier0.png")
    if (HERE / "results_scaling.json").exists():
        scaling_figure(HERE / "scaling.png")
    print("wrote", ", ".join(p.name for p in HERE.glob("*.png")))
