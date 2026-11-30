"""Summaries of `score_cheap_priors.py`'s results (notes/cheap-priors.md): per cell, each prior's
mismatch in `p*`'s own world (`D(m_p* || m_pi)`, how far its predictive is from `p*`'s), its
largest mismatch over the foreign rows (the tail), and its median paired gap to `p*` there.

Usage: uv run python notes/cheap-priors/summarise.py [RESULTS.json]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ORDER = ("p*", "p_proj", "floorJ", "projJ", "projU", "one_J", "one_U", "pack1", "pack1+BA30", "pack2", "pack2+BA30",
         "p_J", "p_U", "p_LN")


def summarise(results: list[dict]) -> dict:
    """`cell -> prior -> {"to_pstar", "tail", "tail_nature", "median_gap", "worst_gap"}`."""
    out = {}
    for res in results:
        rows = res["rows"]
        foreign = [r for r in rows if r["nature"] != "p*"]
        own = next(r for r in rows if r["nature"] == "p*")
        cell = {}
        for p in ORDER:
            if p not in own["mismatch"]:
                continue
            fr = [r for r in foreign if r["nature"] != p]
            tail = max(fr, key=lambda r: r["mismatch"][p][0])
            gaps = sorted(r["gap_pstar"][p][0] for r in fr)
            cell[p] = {"to_pstar": own["mismatch"][p][0], "tail": tail["mismatch"][p][0], "tail_nature": tail["nature"],
                       "median_gap": gaps[len(gaps) // 2], "worst_gap": gaps[-1],
                       "face_mass": res["builds"][p].get("face_mass"), "seconds": res["builds"][p].get("seconds")}
        out[res["cell"]] = cell
    return out


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("results_tier0.json")
    s = summarise(json.loads(path.read_text()))
    for cell, pr in s.items():
        print(f"== {cell}: prior | to p* | tail (nature) | median, worst gap to p* | face mass | build s")
        for p, v in pr.items():
            fm = "" if v["face_mass"] is None else f"{v['face_mass']:.2f}"
            sec = "" if v["seconds"] is None else f"{v['seconds']:.1f}"
            print(f"  {p:11} {v['to_pstar']:6.3f} | {v['tail']:5.2f} ({v['tail_nature'].split(':')[-1]:9}) | "
                  f"{v['median_gap']:+6.3f} {v['worst_gap']:+6.3f} | {fm:4} | {sec}")


if __name__ == "__main__":
    main()
