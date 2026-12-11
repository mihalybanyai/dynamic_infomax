# The Properties-to-verify section

Part of the [write-math-spec](../SKILL.md) skill.

## Test suite

The "Properties to verify" section has two parts, both pinned in the
spec (not deferred to the test file):

- **Property-to-tests table** — one row per property: a one-line
  statement, the spec section it comes from, and the name of the test
  function that verifies it. This is the index.
- **Per-test descriptions** — a numbered subsection (e.g. `### 3.4 Test
  descriptions`) with one short block per test, headed by its identifier
  (`**T4 — short title.**`). Each block says *what the property is* and,
  crucially, *which failure mode the test defends against* — a suite that
  passes tells you only as much as the bugs its tests are capable of
  catching. The table lists; the descriptions explain why each test earns
  its place. Spec 000 §4 and spec 001 §3.4 are the models.

Keep the table's identifiers, the description headers, and the
test-function names consistent, and number the descriptions subsection
like any other heading (see "Numbering and links" in [SKILL.md](../SKILL.md)). State explicitly what
you do *not* test and why — e.g. asserting the experiment's headline
result would make it unfalsifiable.

## Eye test

The eye test is the manual gate before the quantitative suite: a figure a
human inspects to catch implementations that pass every per-tolerance
check yet are qualitatively wrong (optimising the right objective along
the wrong axis). For that glance to mean anything, the figure must have a
*known* expected shape.

- **Anchor it to a specific published external figure.** Name the paper
  *and the figure number* whose qualitative shape the eye-test figure
  reproduces — "Mattingly et al. (2018), Fig. 1" (spec 000), "Thorp
  (2006), Fig. 1" (spec 001). The anchor must be a figure a reviewer can
  pull up quickly: a *book*, or a paper *with no figures*, is not usable
  (a freely-available PDF showing the exact plot is). Verify the figure
  exists and shows what you claim — read it, don't trust memory — and add
  it to References with a link.
- **Do not anchor on an unknown-shape quantity.** If the figure plots the
  experiment's *headline result*, whose shape you cannot predict (it is
  the thing the experiment exists to discover), it cannot serve as a
  correctness check. Anchor instead on a foundational identity or
  intermediate whose shape the literature fixes.
- **Configuration** — pin the exact inputs (parameter values, grid, seed
  if any) the figure is generated from, flagging auto-decisions per
  "Sweep design".
- **Acceptance** — state the *known* qualitative features the human
  checks (peak location, concavity, limits, zero-crossings) and what a
  wrong implementation would make the figure do.
- **File structure** — the eye-test script's structure lives in a
  numbered subsubsection of the Eye-test subsection (e.g. `#### 3.1.1
  Eye-test file structure`), not in a floating unnumbered heading. The
  script is standalone (not pytest-collected) and writes its figure under
  `tests/figures/NNN_*/`. *Running it is itself the smoke check* — it must
  complete without exception and write a non-empty figure before the
  result is handed to the human. Do not add a separate pytest "does the
  eye-test script run" test: the eye test runs before the suite, so a
  broken script cannot silently reach the suite.

## Sweep design

Any test that varies a quantity across runs — parameter sweeps, grid
resolution sweeps, sample-size sweeps, seed sweeps — implicitly
chooses *which values to test at*. Those choices are part of the
spec's contract with the test code. If they live only in the test
file, the spec cannot be reviewed against the property it actually
asserts: a sparser sweep tests a weaker property than a dense one.

Every property in "Properties to verify" that involves a sweep must
state, in the spec:

- **Variable swept** — name, in the notation of the Setup section.
- **Values** — the explicit tuple (e.g. `m ∈ {1, 2, 5, 20, 100}`) or
  a deterministic generator (e.g. "logarithmically spaced, 8 points,
  from 1 to 100").
- **Why this density** — one line. "Captures the small-m discrete
  regime, the mid-range, and the asymptotic regime"; or "Mattingly
  Fig 1 uses exactly these values"; or "denser than `{1, 10, 100}`
  was needed to see the K(m) growth". The reason matters because it
  is the criterion a reviewer applies when asking whether the sweep
  is dense enough.
- **Coverage relative to other sweeps in the spec** — if the
  experiment script (§ Report) runs a denser or different sweep,
  state explicitly that the test sweep is a subset, and why a
  smaller subset suffices for the property.
- **Randomness** — for any test that draws random values (perturbed
  initialisations, random inputs), the seed and the distribution
  parameters live in the spec, not the test file. "perturbation
  drawn from `1 + 0.1 · N(0, 1)`, seed 20260518" is a complete
  spec-side description; "a small random perturbation" is not.

A sweep choice that the human collaborator did not explicitly make
is an *auto-decision*. Auto-decisions are not forbidden — they are
often fine — but they must be marked explicitly in the spec, e.g.
`(auto-chosen by codegen; please confirm)`. The spec review then
either ratifies them or sends them back. Codegen must not write a
test file containing a sweep that has no corresponding entry in this
subsection.

The cost of skipping this subsection is exactly the failure mode
that motivated it: a test passes, results land, and only retrospect
reveals that the sweep was too sparse to detect the bug, or too
dense to be worth the compute. Both are recoverable if the choice is
visible; neither is if it is buried in the test file.

