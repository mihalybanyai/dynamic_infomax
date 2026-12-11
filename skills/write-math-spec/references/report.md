# The Report section

Part of the [write-math-spec](../SKILL.md) skill.

The Report section is the spec's contract with the experiment
script (`experiments/NNN-short-name/run.py`). Its purpose is
specifically to pin the choices that, if left implicit in the
script, would force a future reviewer to read `run.py` to
understand what the experiment measured. That set of choices is
small and reasonably well-defined; the section should be too.

What belongs in Report:

- **Outputs.** A flat list naming each artefact the script
  produces — figures, tables, the report file itself — with a
  one-line description of content. Paths relative to
  `experiments/NNN-*/`.

- **Sweep coverage per output.** For each output, whether it uses
  the full sweep defined in the spec or a subset. If a subset,
  *which* subset and *why* a smaller one suffices. The default is
  that the experiment uses the same sweep as the spec — naming a
  subset is the deviation that needs justification.

- **Auxiliary grids and reference curves.** Any evaluation grid,
  query grid, or analytic reference curve that the script uses
  *beyond* the swept variable. Density and bounds. (For a CDF
  comparison: the query grid size. For an analytic limit overlay:
  what is being plotted and what range.) These count because they
  determine what comparison is actually being made; they are spec
  decisions, not styling decisions.

- **Table schema.** For each persisted table (`results_table.json`
  or similar): the list of columns, one row's worth of meaning,
  and — importantly — *what is computed but not persisted*. The
  decision to drop bulky intermediates from a saved table is a
  spec decision because it determines what later analysis can
  re-derive without re-running the experiment.

What does not belong in Report:

- Figure dimensions, DPI, layout grids, marker sizes, colour
  choices, axis-tick formatting, legend placement, alpha values.
  These are properties of the script, not of the experiment.
- Reproductions of figure captions, or word-by-word descriptions
  of what a panel "shows". A one-line "what is being plotted"
  description per figure is enough; specifics belong in the
  script and in `REPORT.md` itself.
- File-format minutiae (PNG vs SVG, indent level of the JSON)
  unless a specific choice is load-bearing for downstream use.

The test of whether a Report subsection is at the right level: a
reviewer reading it should be able to tell whether the
*experiment* is well-designed — sweep wide enough, density of any
secondary grid fine enough, table columns sufficient — without
forming any opinion about whether the *figures will look nice*.

Auto-decisions in the Report section are flagged the same way as
in Sweep design ([properties-to-verify.md](properties-to-verify.md)): `(auto-chosen by codegen; please confirm)`. The
same review-and-ratify rule applies.

