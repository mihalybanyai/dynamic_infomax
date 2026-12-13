---
name: write-math-spec
description: >-
  Write or revise a math specification in specs/: the objects, equations and
  algorithm, the properties the tests will check, the eye test, the report
  contract, the status table and the revision log. Use when turning an idea or
  a paper concept into a formal spec before any code is written, or when
  revising an existing spec.
argument-hint: "[source note, or spec to revise]"
---

# Write a math spec

## Goal

A math spec is a self-contained document that defines:

1. The objects involved (variables, spaces, distributions)
2. The relationships between them (equations, constraints)
3. The procedure or algorithm in pseudocode
4. The properties the implementation should satisfy

A spec is **framework-agnostic** — it does not commit to PyTorch vs JAX, or
to any particular tensor shape convention. It describes the math.

## Procedure

1. **Find the source.** Locate the idea — usually a file in `notes/` or
   `resources/`. If the idea exists only in conversation, write a one-page
   note in `notes/` first and link to it.

2. **Read the known issues of what it builds on.** For every closed spec whose
   definitions, code or results this one uses, read its entries in
   `specs/known-issues.md` (`AGENTS.md`, *Known issues of closed specs*). Put each that
   could bear on this spec in front of the human before writing the sections it
   affects, and list it in §0 (step 6): its ID, why it matters here, and how this spec
   handles it (fixes it, works around it, or does not depend on it).

3. **Scope it to one question** (`AGENTS.md`, IR-4). Before writing, put to the human the
   question the spec answers, the smallest cast that can answer it (priors, models,
   scores, conditions) with what each is needed for, and what was left out.

4. **Name the spec.** `specs/NNN-short-name.md`, where NNN is a zero-padded
   sequence number. Look at the existing files to pick the next number.

5. **Open with a status table.** Every spec begins with a status table
   immediately after the title. The table is the single source of truth
   for which sections have been reviewed and what downstream work is
   permitted. See "Status table" below.

6. **Structure the spec with these sections, in order.** Number the
   top-level content sections from `0` (`## 0. Context`, `## 1. Setup`,
   …); subsections are `### X.Y` and subsubsections `#### X.Y.Z` (see
   "Numbering and links"). A spec needs at least:

   - **Context** — opens with `### 0.1 Human summary`, which only the human
     writes and edits (`AGENTS.md`, *Human summary (§0.1)*): in a new spec,
     leave the heading with a one-line placeholder, and check the body
     against it whenever you edit the spec. Then the introduction: at most
     three lines on the one question the spec answers (step 3); then what problem
     this solves, what came before, and the known issues it inherits from the
     specs it builds on (step 2).
   - **Setup** — definitions of all symbols. Use a notation table if there are
     more than 5 symbols.
   - **Generative model** (if applicable) — a plate-notation diagram for any
     probabilistic content. See [references/visuals.md](references/visuals.md). (Conventionally left
     unnumbered, between Context and Setup.)
   - **Objective** — the formal objective function or property of interest.
   - **Derivation** — the math, with steps a reader can verify. Format
     equations per [references/math-typesetting.md](references/math-typesetting.md). Long, mechanical algebra that
     would clutter the main statement is moved to the **Derivations
     appendix** (see below); the main Derivation keeps only the
     load-bearing steps.
   - **Algorithm** — pseudocode. Use plain numbered steps with mathematical
     notation. If a data-flow or control-flow diagram would clarify the
     algorithm, include one (see [references/visuals.md](references/visuals.md)).
     If any step draws random numbers (sampling, Monte Carlo, random starts), say what
     issues that can cause and how each is handled: the estimates' error against the
     differences the spec reads, whether compared quantities share their draws, and what
     another seed or another number of workers would change
     (`skills/manage-randomness/SKILL.md`).
   - **Properties to verify** — what an implementation should satisfy. These
     become the test suite. Be specific: "the loss is invariant under
     permutation of the batch dimension" is good; "it should work" is not.
     Lay them out as a **property-to-tests table** *and* a **per-test
     descriptions** subsection (see [references/properties-to-verify.md](references/properties-to-verify.md)).
     - **Eye test** — a figure (or small set) anchored to a *specific
       published external figure* whose qualitative shape is known, so a
       human can confirm the implementation is roughly right before the
       full suite. Its run/file structure goes in a numbered subsubsection.
       See [references/properties-to-verify.md](references/properties-to-verify.md).
     - **Sweep design** — every choice the test code will need to make
       about *what values are tested* is pinned here, not in the test
       file. See [references/properties-to-verify.md](references/properties-to-verify.md).
   - **Report** — what the experiment script (`experiments/NNN-*/run.py`)
     will produce: figures, tables, files. The Report section is the
     spec's contract with the experiment script: every choice the
     script will make about *what to plot, at what density, with what
     formatting* is pinned here. See [references/report.md](references/report.md).
   - **Open questions** — anything you're unsure about. Mark with `[?]`.
   - **References** — papers, prior work, each with a DOI/URL link where
     one exists (see "Numbering and links"). Use `[CITATION NEEDED]` if
     unsure.
   - **Derivations appendix** — the full step-by-step algebra behind the
     closed forms stated in the main sections. Placed near the end (after
     References). See "Derivations appendix" below.
   - **Revision log** — appended below as the spec is revised. See
     "Revision log" below.

7. **Ask before guessing.** If the source is ambiguous on a definition or
   choice, ask the human collaborator. Do not silently pick a convention.

## Brevity and provenance

`AGENTS.md` (*Brevity*, *Epistemic tags*) applies in full. In a spec:

- **The main sections are the core**; the Derivations appendix and
  footnotes are the apparatus. Every result the spec relies on is stated in
  a main section, since the main sections' status rows are what review
  covers. The apparatus only supports results stated there.
- **Apply the necessity test while writing.** A passage the argument does
  not need (a side remark, an alternative not taken, a historical aside)
  goes to a footnote, where the human may delete it.
- **Write for a linear reader** (`AGENTS.md`, *Readable top to bottom*). Common
  breaks: a symbol from §1 used in §0, an acronym (FIM, BA) never expanded, a test or
  red-team finding ID with no pointer, "the note" without saying which note, a coined
  term ("pointwise bias") never defined. §0 is the strictest case: it precedes the
  notation table, so it uses words, not symbols, except for objects it introduces.
  In the notation table, order rows so each uses only symbols above it where
  practical.
- **Link, don't define, general terms.** Niche terms link to `GLOSSARY.md` at first use
  in each section (add an entry if missing); the spec defines only its own objects.
- **Tag claims** that are neither shown in the spec nor checked by code:
  `[read: …]`, `[recalled]`, `[guess]`. Claims about the literature are the
  usual case.

## Status table

Every spec opens with a table that tracks per-section review status:

```markdown
| Section | Status | Date |
|---|---|---|
| [0. Context](#0-context) | draft | — |
| [Generative model](#generative-model) | draft | — |
| [1. Setup](#1-setup) | draft | — |
| [2. Objective](#2-objective) | draft | — |
| [3. Derivation](#3-derivation) | draft | — |
| [4. Algorithm](#4-algorithm) | draft | — |
| [5. Properties to verify](#5-properties-to-verify) | draft | — |
```

Each section name links to its own heading anchor (see "Numbering and
links"), so the table doubles as a clickable table of contents.

### Status values

- `draft` — written, not yet human-reviewed.
- `reviewed` — read carefully by the human collaborator and accepted.
- `needs-revision` — read and not accepted; specific concerns documented
  in the section itself (e.g., a `> [!note]` callout) or in
  `meta/what-didnt.md` with a `[spec-format]` tag.

Sections move from `draft` to `reviewed` (or `needs-revision`) only by
direct edit to the table. No justification line is required — the
deliberate edit *is* the act of review. If the human cannot bring
themselves to type the change, that itself indicates the section is not
actually reviewed.

The status table is also where omissions show up: if the spec doesn't
have a "Generative model" section because the math isn't probabilistic,
remove that row rather than leaving it as `draft`. An honest table is
small.

### Status transitions on revision

A `reviewed` section is not permanent. Any non-trivial edit to a
`reviewed` section drops it back to `draft`. This is not a punishment;
it is the recognition that the review was performed against a version
of the section that no longer exists. The downstream-approval rules
(below) then apply again: tests written against the old version may be
stale, implementation against the old version may be wrong, experiments
run against the old version may need to be rerun.

When you flip a section back to `draft` because of a revision (usually a
round working through the inline `> M:` comments), add an entry to the
revision log (see below) describing what changed and why.

### Who flips the status

The asymmetry is deliberate.

- **Forward transitions** (`draft → reviewed`) require a direct edit by
  the human collaborator. Claude does not flip a section to `reviewed`
  under any circumstance, even if asked to. The deliberate edit is the
  act of review.

- **Backward transitions** (`needs-revision → draft`) on revision are performed by whoever makes the
  revision — usually Claude Code, sometimes the human. When Claude
  applies a non-trivial edit to a `reviewed` section, Claude flips that
  section's status row back to `draft` as part of the same edit.
  This is automatic; the human does not have to ask.

  The rationale: forgetting to flip a section back to `draft` after a
  revision is a silent failure that would let downstream work proceed
  against an unreviewed section. The cost of that failure is much higher
  than the cost of a redundant flip.

### What each approval unlocks

The status table gates downstream work to prevent building on
unexamined foundations:

- **Setup + Objective both `reviewed`** → Claude may sketch the test
  scaffolding in `tests/test_NNN_*.py`: file structure, fixtures,
  imports, naming conventions. No actual property tests yet.
- **Derivation `reviewed`** → Claude may write the mathematical-property
  tests against the spec's "Properties to verify" section.
- **Algorithm `reviewed`** → Claude may write the implementation in
  `src/`.
- **All sections `reviewed`** → the spec is approved for red-team review
  (see `skills/red-team/spec.md`) and then for the experiment phase.

Downstream work is permitted but not automatic. Always confirm with the
human before starting the next stage.

## Numbering and links

### Section and subsection numbering

Number every content heading so cross-references are stable and
unambiguous:

- Top-level content sections are numbered from `0` (`## 0. Context`,
  `## 1. Setup`, `## 2. …`); the Purpose/Context section is `0`. A
  Generative-model section, if present, conventionally sits *unnumbered*
  between `0` and `1`.
- Subsections are `### X.Y` (`### 1.3 Kelly fraction …`); subsubsections
  are `#### X.Y.Z` (`#### 3.1.1 Eye-test file structure`).
- Do **not** leave a content subsubsection as a bare unnumbered heading
  (`#### Eye test file structure`). If it earns its own heading it earns
  a number — the number is what a `> M:` review comment, a status-table
  link, and an equation `\tag` all point at.
- Section-scoped equation numbering (`\tag{X.Y.Z}`, see
  [references/math-typesetting.md](references/math-typesetting.md)) keys off these heading numbers, so keep the two
  consistent when a subsection is inserted or moved.

### Links

Make the spec navigable; links cost nothing and save a reviewer hunting
through a long file or chasing a citation.

- **Status table** — every section name links to its own anchor:
  `| [3. Test suite](#3-test-suite) | reviewed | … |`. (GitHub, Obsidian,
  and VSCode all derive the anchor by lower-casing the heading, dropping
  punctuation, and replacing spaces with hyphens.) The table then doubles
  as a table of contents.
- **References** — every entry carries a DOI or stable URL as a markdown
  link, so the source opens in one click. When a figure is the eye-test
  anchor (see [references/properties-to-verify.md](references/properties-to-verify.md)), prefer a freely-available copy and link it.
  (Early references may predate this rule; apply it from here on and
  backfill the next time a reference list is revised.)
- **External URLs** anywhere in the spec (a PDF of a cited figure, a
  dataset, a tool) are markdown links, never bare or backticked URLs.
- **Internal cross-references** use the `§X.Y` notation and may also
  link the anchor. Once a subsection or equation is numbered, refer to it
  by number — never "the section/equation above/below".


## Derivations appendix

When a main math section states a closed-form result that compresses
several algebraic steps, put the full expansion in a **Derivations**
appendix near the end of the spec (spec 001 places it as `## 9.
Derivations`, after References and before the Revision log). The point is
to keep the main statement readable — a reader who trusts the result
reads on; a reviewer who wants to check it has every step in one place.

- One numbered subsection per derived result, each **self-contained** and
  headed with the equation(s) it reconstructs (e.g. `### 9.1 Part-1 data
  expectation (eq. (1.4.2) → (1.4.3))`).
- The main section keeps only the load-bearing steps and points to the
  appendix ("the full expansion is in §9.1").
- Appendix equations carry their own section-scoped tags (`\tag{9.1.1}`),
  so adding an intermediate step never renumbers the main sections.
- It is reference material, not the main read: the appendix introduces no
  result the main sections don't already state (see "Brevity and
  provenance"; the spec red-team checks this).

## Revision log

Every non-trivial change to a spec after its first review is recorded
in a revision log at the bottom of the spec. Each entry has a date, a
category, and a short description.

### Format

```markdown
## Revision log

### YYYY-MM-DD — Category (Section §X.Y)

What changed, why, and how it was discovered. If the change affects
downstream artifacts (tests, implementation, experiments), note the
implication explicitly.
```

### Categories

Each revision falls into one of three categories. The category matters
because it determines what downstream work is affected:

- **Correction** — the math was wrong. The previous version of the
  section is now known to be incorrect. Any tests, implementation, or
  experimental results downstream of the corrected section are
  potentially invalid and must be reviewed.

- **Clarification** — the math was consistent but ambiguous. The
  section now pins down a choice that was previously implicit. Usually
  no implementation change is needed (the implementation already made
  some choice; the spec just now documents it), but tests may need to
  be sharpened to enforce the now-explicit choice.

- **Refinement** — the spec is extended with additional content. Prior
  work against the spec remains valid; new tests and possibly new
  implementation are added to cover the extension.

When in doubt between categories, escalate: prefer Correction over
Clarification, prefer Clarification over Refinement. The cost of
re-checking work that didn't need re-checking is much smaller than the
cost of trusting work that did.

### When to add a revision log entry

- Always, when flipping a `reviewed` section back to `draft`.
- Always, after substantive content changes to any section, even if the
  section was still at `draft`. The reasoning helps future review.
- Not needed for typo fixes, formatting tweaks, or pure prose
  clarifications that change no claims.

## Reference files

Read the one a step needs; each is self-contained.

| File | Read it when |
|---|---|
| [references/math-typesetting.md](references/math-typesetting.md) | choosing symbols, writing the notation table or any displayed equation |
| [references/visuals.md](references/visuals.md) | drawing the plate diagram or an algorithm/data-flow diagram |
| [references/properties-to-verify.md](references/properties-to-verify.md) | writing Properties to verify: the test table and descriptions, the eye test, the sweep design |
| [references/report.md](references/report.md) | writing the Report section |

## Output

A new file at `specs/NNN-short-name.md` with all sections at `draft`
status, plus the diagram source and rendered files in `diagrams/`. The
spec should be readable by a labmate who has not seen the source idea.
After the first revision, the spec also has a revision log at the
bottom recording how it evolved.
