# Red-team stage: spec

> Use when a spec in `specs/` has been written or substantially revised and every section
> is `reviewed`: the gate between "human-reviewed" and "approved for downstream work that
> depends on the whole spec". Not while any section is `draft` or `needs-revision`. The
> conceptual variant runs earlier (below). Shared rules are in `SKILL.md`; this file
> holds only what is specific to specs.

## Prerequisites

The sources the spec cites are reachable: PDFs in `resources/`, other references mapped
in `literature/`. How the sub-agent uses them is in the brief.

## Prompt template

Run the gate and spawn as in `SKILL.md` §1–§2, with:

```
You are a hostile reviewer of the specification at <SPEC_PATH>. Before anything else,
read `skills/red-team/SKILL.md` §3 (sub-agent rules) and the "Sub-agent brief" section
of `skills/red-team/spec.md`, and follow both throughout. Approved red-teamers:
<APPROVED_ROSTER>. Effort tier: <EFFORT_TIER>. Roster verified: <ROSTER_VERIFIED_DATE>.
```

## Sub-agent brief

### Reading order and scope

Read the spec's `### 0.1 Human summary` first, whatever the scope: it is the human's
own statement of what the spec is for. Then read the spec, and any files it references
(notes, prior specs, diagrams). Then attack it. Primary sources are PDFs in
`resources/`: use them for any check that depends on a source paper. Other references
are mapped in `literature/`: look one up only when a finding needs a derivation from it
verified, and do not ingest the bibliography up front.

### Checklist

Failure modes, roughly in order of value:

1. **Conceptual confusion**: a reasoning step that gives a mathematical formula an
   interpretation it does not have, or contains a logical error, a non sequitur or plain
   nonsense.
2. **Aims not achieved**: any reason the spec does not really achieve its stated goal; a
   conceptual gap that will prevent the experiment from demonstrating what it is stated
   to demonstrate.
3. **Inconsistency with the literature**: a claim about existing results that is not
   true or not consistent with the literature.
4. **Math errors**: sign flips, missing factors, dimension mismatches, misapplied
   identities, expectations over the wrong distribution, index errors in sums and
   products.
5. **Unstated assumptions**: places where the derivation goes through only under
   conditions the spec does not name (differentiability, boundedness, independence,
   stationarity, finite variance, full rank). Say which is missing where.
6. **Spec/algorithm mismatch**: the pseudocode does not implement the math; the
   algorithm optimises something other than the stated objective; the properties to
   verify do not all follow from the math as written.
7. **Notation drift or clash**: a symbol changes meaning between sections; a vector
   silently becomes a scalar; an expectation switches distribution implicitly; a symbol
   breaks *Symbol choice* in `skills/write-math-spec/SKILL.md`.
8. **Edge cases the spec ignores**: empty, degenerate, zero-variance, infinite-support or
   single-sample inputs.
9. **Vague claims**: any sentence using "natural", "obvious", "clearly", "well-known" or
   "standard". These words usually hide a step the author did not want to write out.
10. **Test coverage**: a capability the proposed test suite leaves uncertain.
11. **Document checks** (`skills/red-team/SKILL.md` §3, rule 6).
12. **Human-summary mismatch**: the body and `### 0.1 Human summary` disagree. A main
    point of the body is missing from the summary, or the body contradicts or does not
    support a statement of the summary. Describe the mismatch and where each side
    stands; do not propose wording for §0.1, which only the human edits (`AGENTS.md`,
    *Human summary (§0.1)*).

### Findings

Severity: **high** invalidates the result; **medium** requires a non-trivial fix or
restricts scope; **low** is cosmetic but should be addressed. Within a severity level,
order by location in the spec, earliest first. No routing tags: a spec has nothing
upstream of it.

### Report

Write to `<SPEC_PATH_WITHOUT_EXTENSION>-redteam.md`. The artefact in "What the …
gets right" is the spec.

## Conceptual variant

Runs once the conceptual and mathematical sections of a spec are `reviewed`, before the
algorithm and tests are written, to find errors there before anything is built on them.
Everything else in this file applies to it too.

Prompt template, with `<FIRST_SEC>` and `<LAST_SEC>` the section numbers bounding the
conceptual content:

```
You are a hostile reviewer of Sections <FIRST_SEC>–<LAST_SEC> of the conceptual and
mathematical specification at <SPEC_PATH>. Before anything else, read
`skills/red-team/SKILL.md` §3 (sub-agent rules) and the "Sub-agent brief" and
"Conceptual variant" sections of `skills/red-team/spec.md`, and follow them throughout.
Approved red-teamers: <APPROVED_ROSTER>. Effort tier: <EFFORT_TIER>. Roster verified:
<ROSTER_VERIFIED_DATE>.
```

Follow the sub-agent brief above, with these changes:

- **Scope.** Read Sections `<FIRST_SEC>`–`<LAST_SEC>` and the files they reference;
  ignore the other sections of the spec.
- **Checklist.** Use these failure modes, in this order: human-summary mismatch (12),
  conceptual confusion (1), math errors (4), unstated assumptions (5), notation drift
  (7), vague claims (9), aims not achieved (2), inconsistency with the literature (3),
  document checks (11). Skip spec/algorithm mismatch, edge cases and test coverage: the
  sections they concern do not exist yet.
- **Report.** Write to `<SPEC_PATH_WITHOUT_EXTENSION>-redteam-conc.md`, titled
  "Conceptual red-team review of <SPEC_NAME>".

## After the report

**Stages 2 and 3a — annotate and decide**, as in `SKILL.md` §4. Every `> C:` touches
the spec; nothing is upstream of a spec, so nothing is routed.

**Stage 3b — apply**: spec edits (`SKILL.md` §5). The human then re-reviews the
affected sections; when a section flips back to `reviewed`, its red marking is removed
in the same edit. Downstream work resumes against the revised sections per the
downstream-approval rules in `skills/write-math-spec/SKILL.md`.
