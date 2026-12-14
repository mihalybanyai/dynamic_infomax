---
name: implement-spec
description: >-
  Implement a reviewed spec against its red-teamed test suite in five stages:
  code generation, eye test, full test suite, documentation, and handoff to the
  implementation red-team. Use when going from a reviewed spec with a
  red-teamed test suite to a passing, documented implementation; and, for its
  conventions (fail loudly outside the expected regime, peak memory is part of
  the cost, no silent non-finite values), whenever writing or revising code in
  src/ that implements a spec.
argument-hint: "[spec path]"
---

# Implement a spec

The goal is code whose every result is either right for the regime it was
built for or says that it is not.

## When to use

The procedure (stages 1–5) runs once per spec–implementation pair, on initial
generation: when a spec in `specs/` has all sections at status `reviewed`, the test suite
has been through a tests red-team (`skills/red-team/tests.md`) and is at its
post-red-team state, and the implementation has not yet been generated. This is the gate
between "tests approved" and "code written, eye-test passed, full suite passing,
documentation in place: ready for the implementation red-team". Post-red-team re-runs are
handled by `skills/red-team/implementation.md` (stages 3c and 3d).

The conventions apply to every code change in `src/`, including those revisions.
Randomness is in `skills/manage-randomness/SKILL.md`.

## Prerequisites

- All relevant sections of the spec are at status `reviewed`.
- The test suite in `tests/` has been red-teamed and is at its post-red-team state.
- The spec's "Eye test" section (`skills/write-math-spec/SKILL.md`) names a concrete eye test
  for this implementation. Older specs may not yet have one: see the fallback in stage 2.
- An experiment directory exists at `experiments/<EXPERIMENT_ID>/` for the codegen log
  to live in. If not, create it before starting.
- The session is oriented (`skills/start-session/SKILL.md`).

## Conventions

> **Status**: v1, written after spec 002's implementation red team (2026-11-27). Three
> rules so far; add one only when a failure recurs.

### Why they exist

A test suite pins the cases its author imagined, and a red-teamed one still cannot
cover every regime the code will meet: a `D` no test reaches, a box no test builds on,
a cell harder than any the solver has seen. Outside them, the failure that costs most is
the silent one: a number that looks like every other number. It gets plotted, compared
and believed. Spec 002's implementation passed both suites and still had two: its
capacity solver stopped at a hidden round cap with its tolerance unmet (red team F2),
and on the matched box its sampled Jeffreys collapsed to 59 distinct states at `D = 6`,
`log Z` 6 nats off (F3). Neither warned.

### Rule 1: Fail loudly outside the expected regime

Know the regime each component is validated in: a dimension range, a convergence
criterion, a minimum effective sample size, finite inputs. At its boundary:

- **raise** when the result would be meaningless: too few particles inside `Θ`, a
  non-finite normaliser, an input outside the validated range that the spec does not
  call for;
- **warn and record** when the result is usable but degraded: a solve stopped by its
  round cap returns `converged=False` and its remaining gap, and the caller stores both
  with the result, so a report can show them;
- **never** return a fallback (the last iterate, a clipped value, an empty set) as if
  it were the answer. At `D = 7`, L-BFGS returned its last iterate, not its best, and a
  per-point marginal came out `-inf` (docs 002, Testing notes, 2026-11-26).

Keep it lean. Guard what would otherwise pass silently and is cheap to check: a count,
a flag, `np.isfinite`. Do not guard what the next line or a test already catches, and
do not wrap every function. Where a guard's threshold is itself a modelling choice
(what counts as "too few"), record it as a design decision in the docs; where it
changes what is computed, raise it with the human first.

### Rule 2: Peak memory is part of the cost

IR-2 (`AGENTS.md`) counts memory with time. In code, an array over (data × nodes),
(states × candidates) or (draws × atoms) is formed in batches whose size does not grow
with the number of draws. The batch size is a named constant whose docstring gives the
bytes per entry. Before relying on a function at the largest cell the spec runs,
measure its peak (`tracemalloc`, or `/usr/bin/time -l` for the process). Motivating
failure: §3.3's split held about 7 GB at experiment 002's tier 0; batched, 304 MB and
bit-identical (docs 002, DD-K4).

### Rule 3: No silent non-finite values

IR-3 (`AGENTS.md`) in code:

- Numpy raises: the package sets `np.seterr(divide="raise", over="raise",
  invalid="raise")` on import; underflow stays silent. The tests also turn
  `RuntimeWarning` into an error.
- Where numpy cannot see: `scipy.linalg.solve` (which checks its inputs) rather than
  `np.linalg.solve`; `np.isfinite` on a numba kernel's output, or the kernel raises.
- Log of a weight that may be zero: `np.log(w, out=np.full_like(w, -np.inf), where=w > 0)`,
  which writes `-inf` without the warning, instead of `np.errstate(divide="ignore")`.
- No infinity as a flag or a sentinel: mark the state with a boolean mask or an explicit
  branch (`None` for "no previous value", not `-inf`). A true infinity carries an `# IR-3:`
  comment: why it is truly infinite, and where it is consumed.
- Every suppression that remains carries an `# IR-3:` comment at the site: what, why it
  is harmless there, where the value goes.

### When the conventions hurt

A guard that fires on most runs is noise, and noise gets ignored: if a warning fires
routinely, the regime it guards is the normal one, so move the boundary (a design
decision) instead of keeping the warning. Batching costs nothing when the batch holds
everything; do not batch an array that cannot grow.

## Stage 1 — Code generation

Generate the implementation from the relevant section of the spec, following the
conventions above and `skills/manage-randomness/SKILL.md`. The generated code should pass the
test suite perfectly.

- Keep a very compact codegen log at `experiments/<EXPERIMENT_ID>/CODEGEN_LOG.md` that
  states what has been generated fully and what remains to be done.
- Create a documentation file, typically `docs/<spec-id>/README.md`. In a "Design
  decisions" section, record every technical decision not specified in the spec:
  algorithm choices, numerical regime trade-offs, data structure choices, anything a
  future reader would predictably ask "why this?" about.
- After generating each file, update the codegen log, and commit the generated file and
  the log together as a single commit.

The per-file commit cadence is deliberate. It produces a clean history where each commit
corresponds to one generated artifact and its log entry, and makes the codegen log
itself an honest indicator of progress rather than a doc reconciled at the end.

The "Design decisions" section accumulates from this stage onward; it is never thrown
out and regenerated. It is an append-only record of the choices made, with the audit
trail that goes with them.

### Codegen log structure

The codegen log is short. A minimal version has three sections, in this order:

```markdown
# Codegen log — <EXPERIMENT_ID>

## File status

| File | Status | Last-passing commit |
|------|--------|---------------------|
| src/infomax/__init__.py     | done           | a3f4d12 |
| src/infomax/ba.py           | done           | a3f4d12 |
| src/infomax/sufficient_stats.py | pending-tests | (none yet) |
| ...                                            |
| tests/test_ba.py            | done           | a3f4d12 |
| tests/eye_test_000_static_infomax_fig1.py | done | a3f4d12 |

## Test status

| Test                              | Status         | Last-passing commit |
|-----------------------------------|----------------|---------------------|
| test_ba_iteration_is_monotonic    | passing        | a3f4d12 |
| test_ba_fixed_point_satisfies_ksys| passing        | a3f4d12 |
| test_ba_converges_to_known_answer | passing        | a3f4d12 |
| ...                               |                |         |

## Eye test status

| Eye test       | Status            | Figure path                                  |
|----------------|-------------------|----------------------------------------------|
| ba_m2_n100_1000steps | passed (M, 2026-05-19) | experiments/<EXPERIMENT_ID>/figs/eye_ba_m2.png |
```

Status values used across the three tables:

- **File status**: `pending` (declared, not yet generated), `done` (generated and last
  passed the relevant tests), `pending-tests` (modified, needs to re-pass tests before
  flipping back to `done`).
- **Test status**: `passing`, `failing`, `not-yet-run`.
- **Eye test status**: `not-yet-run`, `pending review`, `passed`, `rejected`. When
  `passed` or `rejected`, append the reviewer's initial and the date.

The "Last-passing commit" column for files is filled by stage 3 once the full suite
passes against that commit. For tests, it is filled per test as stage 3 walks the suite.
For files that have never passed tests yet (the initial codegen), the column reads
`(none yet)` until the first stage 3 completes.

The log is not a substitute for the git log; it is the source of truth for "which version
of each file is known to pass each test", the bisection breadcrumb. The file table is small
on purpose: if it grows past one page, the experiment is probably too big and should be
split. The test table has a row per test and may be long.

## Stage 2 — Eye test

The eye test is a low-ceremony human-judgement check before spending compute on the full
suite. The spec defines what the eye test is for this implementation (typically a small,
analytically tractable case where the correct answer has a recognisable visual
signature). The human decides whether the figure looks right; there are no quantitative
criteria.

**If the spec has an "Eye test" section:** make a separate test file at
`tests/eye_test_NNN_short_name.py` implementing it, and run it. Add a row to the codegen
log's eye-test table with status `pending review` and the path to the figure, and tell
the human where the figure went. The human replies:

- **"Eye test passed."** Flip the row to `passed (<initial>, <date>)` and proceed to
  stage 3.
- **"Eye test rejected — [reason]."** Take the rejection branch below.

**If the spec has no "Eye test" section** (older specs only): the human defines the eye
test inline at this stage. Insert it at the beginning of the spec's test-suite section
(a direct edit, no status flips; the human revises on review), then proceed as above.
This branch exists only for migration: the convention going forward is that eye tests
are decided during spec writing (`skills/write-math-spec/SKILL.md`), not during
implementation.

### Eye-test rejection: debugging branch

When the human rejects the eye test, two paths are available, and the choice is an
active decision, not a default:

- **Path A (default)**: localised debugging. The human and Claude discuss what is likely
  wrong based on the figure, edit the code (and possibly the spec or the eye-test
  definition itself, if the rejection reveals an upstream issue), re-run the eye test,
  and iterate until it passes.
- **Path B (active opt-in)**: run the full test suite anyway, as a debugging aid.
  Sometimes the full suite is the fastest way to localise the bug, even though the eye
  test failed. If the human chooses this, jump to stage 3 with the eye test still at
  `rejected`; the eye test is re-run after the test-driven debugging completes.

Significant decisions made during eye-test debugging, particularly ones that touched the
spec or the eye-test definition, go into the documentation file's "Testing notes"
section (created here if the rejection forces it, otherwise at stage 4).

Once the eye test is accepted, flip the row to `passed (<initial>, <date>)` and proceed
to stage 3.

## Stage 3 — Full test suite

Once the eye test is `passed`, re-run the full test suite one test at a time. After each
test passes, record in the codegen log's Test status table the commit hash of the code
version that last passed it. After all tests have run, give the human a success report
(or a failure report if any failed), and flip every code file at `pending-tests` to
`done` in the File status table, with the commit hash from the run. If any tests fail,
do not attempt to fix them: report the failures and decide case by case with the human.

The one-by-one cadence is intentional: a per-test commit hash is needed for future
bisection, and a bulk pass-fail summary loses that information.

### Test-failure branch

For each failure, the resolution is decided jointly. Possible actions, with no default:

- **Edit the code** to fix the bug the test caught.
- **Edit the test** if the test is wrong (rare at this stage, since the suite has been
  red-teamed, but possible).
- **Edit the spec** if the failure reveals a spec ambiguity or error. Spec edits at this
  stage follow the red-team convention (`skills/red-team/SKILL.md` §5): red text,
  revision-log entry, affected sections flipped to `draft`, and the human re-reviews
  before the work continues.
- **Edit the eye-test definition** if the failure reveals that the eye test was checking
  the wrong thing.
- **Edit the documentation**, particularly "Design decisions" or "Testing notes", when
  the decision needed to fix the failure adds load-bearing context.

Every significant decision made during failure resolution (particularly ones that
touched the spec, the test or the eye-test definition, but also non-obvious code
choices) goes into the documentation's "Testing notes" section.

After each batch of fixes, re-run the failed test individually (not the whole suite,
until the end). When all tests pass one by one, run the suite end to end once more as a
sanity check, then update the codegen log as above.

## Stage 4 — Documentation

The documentation file already has "Design decisions" from stage 1, and possibly
"Testing notes" from stages 2–3. Stage 4 adds the two structural diagrams:

1. A call graph of the implementation, generated with the `code2flow` package and
   embedded as a mermaid diagram (`code2flow` goes in `pyproject.toml` and `uv.lock`).
2. A data-flow diagram showing tensor shapes through the main algorithm (e.g. the BA
   iteration), embedded as mermaid.

The final section order is: title and one-paragraph overview; call graph; data-flow
diagram; design decisions; testing notes (if any). Commit the doc, `pyproject.toml` and
`uv.lock` together.

The four content sections accumulate at different stages:

- **Design decisions**: from stage 1 onward, append-only; every non-spec'd technical
  choice, including each regime boundary and threshold chosen under Rule 1.
- **Testing notes**: from stage 2 or 3 onward (if non-trivial failures occur),
  append-only.
- **Call graph**: stage 4, regenerated each time the structural shape of the code
  changes (typically on red-team-driven edits, by `_make_call_graph.py` or an
  equivalent helper script).
- **Data-flow diagram**: stage 4, maintained by hand, regenerated when shape signatures
  change.

The diagrams come before the rationale because they read fastest: a labmate coming in
cold benefits from the structural picture before the reasons.

## Stage 5 — Handoff to the red-team

The implementation now passes the eye test and the full suite, the codegen log shows all
files at `done` with per-test commit hashes, and the documentation has all four content
sections. The procedure ends here. The next step is an implementation red-team
(`skills/red-team/implementation.md`), started as a fresh action, so the red-team is a
distinct event in the audit trail rather than a buried stage.

## Output

1. An implementation in `src/`, generated file by file, with a codegen-log entry per
   file. Its results carry their diagnostics (Rule 1).
2. An eye-test file and figure, approved by the human.
3. A passing full suite with per-test commit hashes in the codegen log, and every code
   file at `done`.
4. A documentation file with call graph, data-flow diagram, design decisions and testing
   notes.

The codegen log is the durable record of which code version passes which test. The
documentation is the durable record of why the implementation looks the way it does.

## What this is not for

- Generating an implementation against an un-red-teamed test suite, or against a spec
  with `draft` or `needs-revision` sections. The upstream must be stable.
- Approving the implementation. The red-team grants approval; this skill gets the
  implementation to the state where the red-team can run.
