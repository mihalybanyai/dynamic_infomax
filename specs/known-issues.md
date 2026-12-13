# Known issues of closed specs

Problems found in a closed spec, or in its tests, code or experiment, by any later check:
the consistency check, a red team, an audit, a later spec's work. Closed specs are not
reworked for them. Whoever builds on a spec, or reopens it, reads its entries first and
puts any that could bear on the new work in front of the human (`AGENTS.md`, *Known
issues of closed specs*). An entry that gets addressed stays here, marked with the commit
that addressed it.

Each entry: an ID (`KI-<spec>-<n>`), what is wrong and where, when and how it was found,
and what to do when building on it.

## Spec 000 — static infomax, fig 1

- **KI-000-1. `src/infomax/prior.py` has no test file of its own.** It is imported only by
  `atoms.py` and `ba.py`, so tests reach it only through them. Found 2026-12-11 by the
  consistency check (C6). *If building on it:* write its tests first.
- **KI-000-2. §6 (Layout) names a test file that does not exist.** It lists
  `tests/test_static_infomax.py`; the suite is `tests/test_000_static_infomax_fig1.py`,
  as §4 names it. Found 2026-05-20 (workflow issue "Naming convention is inconsistent
  across the repo"). *If building on it:* take file names from the tree, not from §6.
- **KI-000-3. The notation predates the symbol-choice rules.** *Symbol choice*
  (`skills/write-math-spec/references/math-typesetting.md`) was adopted on 2026-10-04,
  after this spec, which was not renamed. Found 2026-10-04 (workflow issue "Apply
  symbol-choice rules to older documents"). *If building on it:* translate its symbols
  into the current rules, recording the old symbol in the new spec's notation table.

## Spec 001 — infomax betting

- **KI-001-1. The notation predates the symbol-choice rules,** as in KI-000-3. Found
  2026-10-04 (same workflow issue). *If building on it:* as for KI-000-3.

## Spec 002 — foreign-q prediction

- **KI-002-1. The provenance helper lives in the experiment script, not in `src/`.**
  `provenance()` is in `experiments/002-foreign-q-prediction/run.py`, and its docstring
  still names the skill's old path (`skills/manage-randomness.md`).
  `skills/manage-randomness/SKILL.md` (Rule 4) says the helper should live in
  `src/infomax/provenance.py`, which was never written. Found 2026-12-11 by the
  consistency check (C3). *If building on it:* move the helper into
  `src/infomax/provenance.py` with a test, or repoint the skill to where it lives.
- **KI-002-2. `src/infomax/quadrature.py` has no test file of its own.** Its rules are
  imported by `jeffreys.py`, `pref.py` and `priors002.py`, so the tests reach them only
  through the priors' normalisations, at those tests' tolerances. Found 2026-12-11 by the
  consistency check (C6). *If building on it:* test the rules directly (exact on
  polynomials of their degree, known integrals) before reusing them.
- **KI-002-3. An unjustified warning suppression in the test helpers (IR-3).**
  `tests/spec002_common.py:155`, in `H(c)`, wraps the CDF in
  `np.errstate(divide="ignore")` with no comment. From reading the code (not run):
  `log_time_from_xi` takes `−log(−log ξ)`, which divides by zero at `ξ = 0` and `ξ = 1`,
  giving `θ = −∞` and `+∞` there, so `H = 0` and `1`: true values, but the site does not
  say so. Found 2026-12-11 by the consistency check (C12). *If building on it:* add the
  justification at the site, or handle the endpoints explicitly.
- **KI-002-4. "Beyond Monte-Carlo error" was never given a number in the spec.** §3.7 reads
  a gap "beyond Monte-Carlo error"; `report.py` takes that as two errors (`Z_READ = 2.0`),
  and the closed `REPORT.md` still prints the choice as "To decide (MB)". Found 2026-12-13
  when the November handoff's open threads were checked. *If building on it:* state the
  number of errors a lead needs in the new spec, before any run.
