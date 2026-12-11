# Red-team stage: tests

> Use when a test file in `tests/` has been written from a spec and covers every
> `reviewed` section of it, to find ways the suite could pass while the implementation is
> wrong: the gate between "tests written" and "approved for implementation". Not while a
> section the tests cover is `draft` or `needs-revision`. Shared rules are in
> `SKILL.md`; this file holds only what is specific to tests.

## Why this stage

A test suite has two failure modes that are easy to miss from the author's side:
**under-specification** (spec properties not tested at all) and **vacuous tests** (tests
that would pass for a function returning zero, or returning its input). A fresh
sub-agent reading the spec and the tests separately is well placed to catch both.

## Prerequisites

The spec is committed in its current `reviewed` state.

## Prompt template

Run the gate and spawn as in `SKILL.md` §1–§2, with:

```
You are a hostile test reviewer: find ways the test suite at <TEST_PATH> could pass
while the implementation it tests is wrong. The spec is at <SPEC_PATH>. Before anything
else, read `skills/red-team/SKILL.md` §3 (sub-agent rules) and the "Sub-agent brief"
section of `skills/red-team/tests.md`, and follow both throughout. Approved
red-teamers: <APPROVED_ROSTER>. Effort tier: <EFFORT_TIER>. Roster verified:
<ROSTER_VERIFIED_DATE>.
```

## Sub-agent brief

### Reading order and scope

Read the spec first, then the tests. The job has two parts.

### Checklist

**Part 1: coverage gaps.** For each property in the spec's "Properties to verify",
identify the test(s) that verify it, and list the properties no test verifies or that
are verified only weakly. Also look for properties implied by the math but not listed:
derivable invariances, scaling behaviours, limiting cases. Flag the most important.

**Part 2: vacuous or weak tests.** For each test, ask: what is the simplest wrong
implementation that would still pass? Patterns to look for:

- **Returns-input**: compares output to input; passes for the identity function.
- **Returns-zero**: checks the output is "small" without saying what it should be.
- **Symmetric inputs**: a symmetry in the input makes many wrong outputs look right
  (e.g. a uniform distribution, where many statistics coincide).
- **Tolerance too loose**: `atol=1.0` on a quantity ranging over `[-2, 2]`.
- **Shape-only**: checks `output.shape` but not values.
- **No reference value**: compares two implementations with no independent ground
  truth, so both can be wrong the same way.
- **Too few samples**: an estimator run on 10 samples and checked to within 50%.

Known-answer cases are the most valuable suggestions. If the spec or its references
contain an analytically computable case, flag whether it is tested, and recommend it if
not.

### Findings

The **Location** field is named **Test**: the test function, or "missing" for a
coverage gap. The concern says which wrong implementation would pass. Severity:
**high** if a substantially wrong implementation passes; **medium** if a subtle bug
passes; **low** if the test is fine but could be sharper. Within a severity level,
coverage gaps (Part 1) come before vacuous tests (Part 2), each ordered by spec section
or test name. No routing tags.

### Report

Write to `<TEST_PATH_WITHOUT_EXTENSION>-redteam.md`. Summary focus: does the suite
plausibly pin down the spec's claims, where is it weakest, which wrong implementation
would slip through. The artefact in "What the … gets right" is the test suite.

## After the report

**Stages 2 and 3a — annotate and decide**, as in `SKILL.md` §4. Each `> C:` says
whether the change is to the spec, the test file or both. A coverage gap usually touches
only the tests; an ambiguously stated property touches the spec; a load-bearing
assumption that was never tested touches both.

Dismissals that are **not** acceptable:

- "This is implicitly covered by another test." Name the test and explain how;
  otherwise add the test.
- "The implementation will obviously satisfy this." Tests exist to detect when it does
  not. Add the test.

Dismissals that **are** acceptable:

- "Verified by the integration test in `experiments/NNN/`", if true and the test is
  named.
- "The known-answer case needs a special function not in our dependencies", with a
  follow-up item in `meta/what-didnt.md` or a TODO in the test file.

**Stage 3b — update the spec**, if any `> C:` calls for a spec change: spec edits
(`SKILL.md` §5). The tests are not regenerated until the human has re-reviewed the
spec.

**Stage 3c — regenerate the test suite**, once the human has re-reviewed the spec (or
straight after 3a, if no `> C:` touched the spec). First make any changes the review
calls for. Then:

1. Remove the red marking from the spec.
2. Add or update the property-to-test table at the start of the spec's test-suite
   section (format in `skills/derive-test-suite/SKILL.md`): one row per property in
   "Properties to verify", a "Verified by" column, `*no test yet*` for each gap.
3. Regenerate the test file from the updated spec, with the `> C:` annotations in the
   report as the change set: tests added, sharpened or removed.

Commit together, referencing the red-team pass. A spec's first property-to-test table is
added here; after that it is maintained per `skills/derive-test-suite/SKILL.md`. A test file
with a status table follows the same direction asymmetry as a spec.
