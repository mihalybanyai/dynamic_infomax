# Red-team stage: implementation

> Use when an implementation in `src/`, written from a `reviewed` spec, passes the
> red-teamed test suite and has its documentation in place: the gate between "works and
> is documented" and "approved for experimental use". It follows
> `skills/implement-spec.md`. The goal is what "passes the tests" misses: uncaught bugs,
> latent correctness risks, load-bearing inefficiencies, and inaccurate or missing
> documentation. Shared rules are in `README.md`; this file holds only what is specific
> to implementations.

## Why this stage

Tests exercise only the cases their author imagined. An implementation can be wrong on
cases the tests skip; right in the tested regime but resting on assumptions the next
spec will break; too slow for the scale the spec intends; or documented in a way that
misleads (wrong shape annotations, stale design rationale, comments that contradict the
code).

## Prerequisites

Beyond `README.md` §10:

- The spec is `reviewed` in every section the implementation covers.
- The test suite has been through a tests pass (`tests.md`), and the implementation
  passes it at HEAD.
- The documentation in `docs/<spec-id>/` is current with the code, including the helper
  scripts that regenerate doc artefacts (e.g. `_make_call_graph.py`).

## Prompt template

Run the gate and spawn as in `README.md` §1–§2, with:

```
You are a hostile reviewer of an implementation: find the gap between "passes the
tests" and "a good, well-documented implementation of the reviewed spec". Spec:
<SPEC_PATH>. Code: <CODE_DIR>. Documentation: <DOC_PATH>. Before anything else, read
`skills/red-team/README.md` §3 (sub-agent rules) and the "Sub-agent brief" section of
`skills/red-team/implementation.md`, and follow both throughout. Approved red-teamers:
<APPROVED_ROSTER>. Effort tier: <EFFORT_TIER>. Roster verified: <ROSTER_VERIFIED_DATE>.
```

## Sub-agent brief

### Reading order and scope

Take as given: the spec has been red-teamed and is `reviewed` in all relevant sections,
so you are **not** auditing the math; the test suite has been red-teamed and passes, so
you are **not** auditing coverage against the spec.

Read the spec first, then the documentation (design decisions, data flow, call graph,
inline conventions), then the code. The order is deliberate: form your picture of what
the code *should* do from spec and docs, and check the code against it. A code-first
reader forms an opinion of what the code does, and the docs then have to fight it.

Out of scope: style and formatting (linters cover it); new tests (the test red-team owns
them); spec revisions (the spec red-team owns them); documentation that would be nice to
have but is not load-bearing.

### Checklist

In priority order:

1. **Bugs the tests didn't catch**: wrong output for inputs the tests don't exercise;
   off-by-one errors at boundaries; degenerate inputs; edge cases the spec implicitly
   requires. If an existing, passing test should have caught the bug, it is a test
   finding: tag it `[test-gap]`.
2. **Latent correctness risks**: correct for the exercised cases, but resting on
   assumptions that plausible extensions break (an axis order the next spec might
   transpose; a numerical regime such as small `N` or full-rank covariance that won't
   hold; undefined behaviour the current spec doesn't forbid).
3. **Load-bearing inefficiencies**: only those that would prevent running at the scale
   the spec calls for, or that scale badly in a parameter the spec varies. Not stylistic
   optimisations. If unsure, do not flag.
4. **Documentation inaccuracies**: design-decision entries that don't match the code or
   elide a real alternative; shape or data-flow descriptions that don't match; stale or
   missing call-graph edges; inline comments that contradict the code (always flag: a
   wrong comment is worse than none).
5. **Documentation omissions**: anything a labmate reading the code cold would
   predictably get stuck on or misread: unexplained constants, unstated invariants,
   non-obvious conventions.

Specificity example. Useless: "this function might be slow on large inputs." Useful:
"lines 142–149 build the m×n×n covariance tensor with a triple Python loop over the batch
dimension; at the batch size m=1024 that §3.2 specifies, that is about 10⁶ Python-level
operations per training step. Vectorise via the batched outer product over axis 0."

### Findings

**Location** is a file and line range, or a doc section. The concern takes two to four
sentences. Add a **Touches** field: code, docs, or both. Routing tags allowed:
`[test-gap]` and `[spec-implication]`. Ordering is category-major: the five categories
in the order above, and descending severity within each. Severity calibration is left
to the invoking prompt.

### Report

Write to `<DOC_PATH_DIR>/redteam-impl.md`. Summary focus: does the code plausibly do
what the spec calls for, where is it most fragile, does the documentation track the
code. The artefact in "What the … gets right" is the implementation.

## After the report

Findings here can touch up to three artefacts, and regenerated code must be verified
against the suite before the pass closes, hence four stages.

**Stages 2 and 3a — annotate and decide**, as in `README.md` §4, upstream check first.
Each `> C:` names its targets: spec, code, docs, a doc helper script, or a routing. A
helper script is a target of its own, because editing it means re-running it. Findings
tagged `[test-gap]` are routed and the test file is not edited here. A
`[spec-implication]` is routed too, unless the human and the main agent agree the code
is right and the spec must catch up; then its `> C:` is a spec edit for 3b.

**Stage 3b — update the spec**, if any `> C:` touches it: spec edits (`README.md` §5).
Code and docs wait for the human's re-review. If no `> C:` touches the spec, skip to 3c.

**Stage 3c — regenerate code, docs and helper-script artefacts**, once the human has
re-reviewed the spec, or 3b was skipped. First make any changes the review calls for.
Then:

1. Remove the red marking from the spec.
2. Make the code edits the `> C:` annotations call for.
3. Make the documentation edits they call for: inline comments, design-decision
   entries, data-flow and shape annotations, the call graph.
4. Edit each doc helper script they call for (e.g. `_make_call_graph.py`) and re-run
   it; the regenerated artefact goes in the same commit as the script.
5. In `experiments/<EXPERIMENT_ID>/CODEGEN_LOG.md`, flip every code file edited in
   step 2 to `pending-tests`, keeping its last-passing hash (3d updates it).

Do not commit yet: the re-run in 3d may surface more changes. The edits are one coherent
revision (the code change motivates the doc update, which motivates the helper re-run),
so they are made in one pass and committed together.

**Stage 3d — re-run the eye test and the test suite.**

1. Re-run the eye test named in `CODEGEN_LOG.md`, tell the human where the figure went,
   flip its row to `pending review`, and wait for approval.
2. Once approved, flip the row to `passed (<initial>, <date>)` and re-run the full suite
   one test at a time. After each test passes, record in `CODEGEN_LOG.md` the commit
   hash of the code version that last passed it. If a test fails, report the failure to
   the human; do not fix it yourself.
3. Once all tests pass, flip every `pending-tests` code file back to `done` and commit,
   referencing the red-team pass.

The eye test comes first because it is the cheap human check: a visible breakage is
caught before the full walk. The one-by-one re-run gives each test a commit hash to
bisect against later; a bulk re-run says only *that* something broke.

**If the eye test or a test fails**, the cause is decided with the human; this skill
does not presume one:

- the edit was wrong: revisit its `> C:`, and record the correction as a follow-up
  `> M:` and `> C:`;
- the red-team missed something: add it to the report as the next F-number and triage
  it like the others;
- the test is wrong: tag it `[test-gap]` and route it (`README.md` §8).

The resolution is recorded in the report, and the re-run restarts from the eye test if
that failed, otherwise from the failed test.

`CODEGEN_LOG.md` is updated here because this pass establishes a verified per-test code
version; other work that touches tests or code updates it by its own conventions.

Extracted from the first implementation red-team (spec 000); the original reasoning is
in `transcripts/` in git history (removed from the tree on 2026-12-11).
