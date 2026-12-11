---
name: red-team
description: >-
  Red-team a spec, a test suite, an implementation or an experimental result
  with an independent sub-agent, and process the annotated report afterwards:
  the spawn gate, the sub-agent's rules, annotation, deciding, spec edits, red
  marking and routing. Use at each red-team gate of AGENTS.md's test gates, or
  when an annotated red-team report comes back.
argument-hint: "[spec|tests|implementation|result] [artefact path]"
---

# Red-team

This file holds what every pass shares: the gate, spawning, the sub-agent's
rules and report shape, annotation, deciding, spec edits, red marking and routing.
A stage file ([spec.md](spec.md), [tests.md](tests.md),
[implementation.md](implementation.md), [result.md](result.md)) holds what is
specific to its artefact: when to run it, the sub-agent's prompt and brief, and the
stages that apply the decisions. Change a shared rule here once.

## Why red-team

An artefact checked by the agent that produced it inherits that agent's anchoring: the
reasoning behind it is in context, so the check tends to confirm rather than challenge.
A red-team breaks the anchor with a fresh sub-agent under adversarial framing.

## The stages

| Stage | File | Runs after | Report | A `> C:` may touch | Later stages |
|---|---|---|---|---|---|
| Spec | `spec.md` | a spec is written or substantially revised, and every section is `reviewed` | `specs/NNN-*-redteam.md` | the spec | 3b spec edits |
| Spec, conceptual | `spec.md`, *Conceptual variant* | a spec's conceptual and maths sections are `reviewed`, before its algorithm and tests | `specs/NNN-*-redteam-conc.md` | the spec | 3b spec edits |
| Tests | `tests.md` | a test suite is derived from a spec | `tests/test_NNN_*-redteam.md` | spec, tests | 3b spec edits; 3c regenerate tests |
| Implementation | `implementation.md` | the implementation passes the red-teamed tests and its docs exist | `<doc dir>/redteam-impl.md` | spec, code, docs, doc helper scripts; or routed | 3b spec edits; 3c regenerate code and docs; 3d re-run tests |
| Result | `result.md` | an experiment has run and been written up | `experiments/NNN-*/redteam-result.md` | report, experiment code, figures; or routed | 3b return upstream; 3c apply; 3d re-read |

Every pass runs Stages 1, 2 and 3a (§4), then its stage file's later stages. Common
prerequisites: the session is oriented (`skills/start-session/SKILL.md`) and the artefact is
stable (§10); stage files add their own.

Each stage file has the same parts: when to use it; prerequisites; a short prompt
template; a **sub-agent brief** (reading order and scope, checklist, stage-specific
finding rules, report details); and the stages after the report.

## 1. The spawn-configuration gate (main agent, before spawning)

The main agent sets the sub-agent's effort at spawn (§2), so this session's own effort
tier does not matter. The model is different: the sub-agent inherits this session's
model, and the model *version* cannot be selected at spawn (the `Agent` tool's `model`
parameter picks a family, not a version). The gate therefore puts the model and the
roster in front of the human for explicit ratification. Before spawning, the main agent
MUST:

1. **Print the roster.** Reproduce the "Red-team reviewer roster" table from
   `AGENTS.md`, with its **Last verified** date, and print this session's declared model
   identity.
2. **Print the spawn check and ask to proceed:**

   > Red-team spawn check:
   > - Model: this session is `<declared identity>`; the sub-agent inherits it. For the
   >   diversity pass on the *other* approved model, stop now and re-run this trigger
   >   from a session set to that model (a separate thread).
   > - Effort: the sub-agent will be spawned at `<effort>`, the roster's highest tier.
   > - Replying "go" both spawns the red team **and** ratifies the roster above as
   >   current: its Last verified date will be set to today. If the roster is stale (a
   >   newer model shipped, a tier changed), fix the table first, then reply "go".

3. **Wait for an explicit "go".** Do not call the `Agent` tool until the human replies.
   Conversational acknowledgement is not "go".
4. **On "go":** set the roster's **Last verified** date in `AGENTS.md` to today and
   commit it with the red-team artefacts (the human's "go" *is* the verification), then
   spawn (§2).

The gate is the cross-session guard for model version and the human check that the
roster is current; the sub-agent's identity check (§3, rule 1) is the agent-verifiable
backstop for the model.

## 2. Spawning (main agent)

Call the `Agent` tool with:

- **`effort`**: the roster's "Highest effort tier", lower-cased (`max`). This skill is
  the explicit instruction the tool requires before `effort` is set.
- **`model`**: unset, so the sub-agent inherits the model ratified at the gate.
- **`prompt`**: the stage file's prompt template. Substitute the stage's placeholders
  and these: the **approved roster** (`<APPROVED_ROSTER>`), the **effort** you passed
  (`<EFFORT_TIER>`) and the roster's **Last verified** date (`<ROSTER_VERIFIED_DATE>`).
  Every template tells the sub-agent to read §3 below and the stage's sub-agent brief;
  do not paste their contents into the prompt instead, so each rule keeps one home.

## 3. Sub-agent rules (every red-team sub-agent follows these)

1. **Identity check first.** Print your declared model identity. If it is not among the
   approved red-teamers named in your prompt, STOP: write nothing to the report file and
   reply only "Model mismatch: I am <identity>, not an approved red-teamer. Aborting."
2. **Environment.** Run Python via `uv run python` (or `uv run <script.py>`); the
   environment already ships numpy, scipy, matplotlib, pypdf, pypdfium2 and daft-pgm.
   Install nothing (no `pip install`, no `uv add`); `uv pip list` shows what is there.
3. **Independence.** Do not read any other red-team report (`*-redteam*.md`, prior or
   concurrent) for this artefact.
4. **Be hostile and specific.** You have no investment in the artefact being right; your
   reputation depends on finding real flaws that other reviewers would also find. Name
   the location and the concrete failure. Useless: "the proof in §3 might not work."
   Useful: "the inequality in (3.7) needs `f` convex, but §2 defines `f` as a difference
   of convex functions, which is not convex in general."
5. **Do not invent concerns.** A short report with three real flaws beats a long one
   with twenty fake ones. If you find nothing substantial in a category, say so.
6. **Document checks** (when your brief asks for them). Also flag:
   - *hidden load-bearing content*: a claim the argument depends on that appears only in
     an appendix, a footnote or a sibling file;
   - *unmarked provenance*: a claim neither shown in the document nor checked by code
     that carries no `[read: …]`, `[recalled]` or `[guess]` tag, or a `[read: …]` tag
     whose source does not say what is claimed (`AGENTS.md`, *Epistemic tags*);
   - *linear-reader breaks*: a symbol, acronym, label or coined term used before it is
     defined, linked to `GLOSSARY.md` or pointed to (`AGENTS.md`, *Readable top to
     bottom*).
7. **Routing tags** (when your brief allows them). A finding that points upstream of
   your artefact gets a tag instead of an in-place fix. At most one per finding: if it
   implies several levels, pick the highest-leverage one and name the others in the
   concern.
   - `[spec-implication]`: the spec is wrong, incomplete or ambiguous in a way that
     matters here.
   - `[test-gap]`: the test suite would not catch a class of bug it should.
   - `[code-implication]`: a code bug that the tests missed, scoped to the code.
8. **Findings.** Each states at least **Location**, **Concern**, **Severity** and **What
   would resolve it**. Severity is high, medium or low, calibrated by your brief (or by
   the invoking prompt if the brief leaves it open).
9. **Ordering.** Descending severity, then your brief's ordering key, unless the brief
   says otherwise. Number findings F1, F2, … *after* ordering.
10. **Minor findings.** Low-severity findings get no F-block: list them under `## Minor`,
    after the F-blocks, one line each (`m1 — <location> — <concern> — <fix>`).
11. **Report.** Write it to the path your brief gives, in this shape (your brief adds
    header lines, finding fields and closing sections where needed):

    ```
    # Red-team review of <ARTEFACT_NAME>

    Reviewer: red-team sub-agent
    Reviewer model (declared identity): <the identity printed under rule 1>
    Effort tier: <EFFORT_TIER> (set at spawn by the main agent; not verifiable here)
    Roster verified: <ROSTER_VERIFIED_DATE>
    Date: <YYYY-MM-DD>
    Spec version: <git commit hash if available>

    ## Summary

    <One paragraph: overall impression, where the work is thinnest, whether it is ready
    for downstream work (your brief says what to focus on). No counts of findings by
    severity: the list is the source of truth, and separately produced counts drift.>

    ## Findings

    ### F1: <short title> [severity: high] [<routing tag, if any>]

    **Location**: <…>

    **Concern**: <…>

    **What would resolve it**: <…>

    ---

    ### F2: ...

    ## Minor

    - m1 — <location> — <concern> — <fix>

    ## What the <artefact> gets right

    <One short paragraph, not flattery: what the author must not break while fixing.>
    ```

## 4. The pass: invoke, annotate, decide

### Stage 1 — Invoke (main agent)

The human names the stage and the artefact (e.g. "red-team `specs/003-….md`"). The main
agent then:

1. Runs the gate (§1). At the gate the human checks the model and that the roster is
   current, then replies "go". Effort needs no check: the main agent sets it at spawn.
2. Spawns (§2).
3. Does not read or pre-filter the findings, and commits the report when the sub-agent
   is done. If the main agent dropped findings it judged spurious, the fresh-context
   value of the red-team would be lost: findings land raw, and the human triages.

### Stage 2 — Annotate (human only)

The report is a living document. Annotated in place, it becomes the audit trail of what
was flagged, what the human decided and what was done. Annotations go two newlines below
what they answer.

- **`> M:`** (the human's initial): *apply* (with any wording specifics), *dismiss*
  (with the reason) or *uncertain* (with the question). One `> M:` may answer the whole
  Minor list, e.g. "apply all except m3". A confident `> M:` is open to pushback in
  Stage 3a; write "no pushback" to waive that for a finding. For a finding with a
  routing tag, say in the `> M:` if you think the routing is wrong ("this is a
  `[spec-implication]`, not a `[test-gap]`, because …").
- **`> M?:`**: the human cannot evaluate the finding yet; the question itself needs
  unpacking, not just its answer. It is discussed in chat before any `> C:` (§7), and
  the human upgrades to `> M:` once able to judge.
- **`> C:`** (the main agent, Stage 3a onward): what was or will be done: the commit, the
  artefacts touched, status flips and revision-log entries, or that the finding was
  dismissed or routed upstream.

```markdown
### F3: Differentiability assumption unstated [severity: medium]

**Location**: §1.4

**Concern**: The optimisation step differentiates `f`, but §1.2 defines `f` as a max of
two functions, which is not differentiable everywhere.

**What would resolve it**: State the assumption, or replace the step with a subgradient
version.

> M: Apply; use subgradients. The max is over a finite set, so the subgradient is well
> defined.

> C: Applied in commit a3f4d12. §1.4 now uses subgradient notation; its status flipped
> to draft; revision-log entry added as Clarification.
```

### Stage 3a — Decide (main agent)

When the human asks for the annotated report to be processed. Edit no artefact yet.

1. **Check upstream first** (implementation and result only, whose findings can carry
   routing tags): does any finding, alone or with others, force a return to an earlier
   stage, such as redrafting the spec or regenerating tests, code or docs? If so, raise
   it in chat before walking the findings.
2. **Walk the findings.** For each:
   - a confident `> M:` you agree with: a `> C:` under it (two newlines before), saying
     what will change and in which artefacts (the table in *The stages* lists each
     stage's);
   - a confident `> M:` you disagree with: push back in chat, and no `> C:` until
     resolved. A fresh sub-agent over-suggests and a human apply can be wrong;
     recording a decision you think is wrong would be waving it through;
   - an uncertain `> M:`: your opinion in chat, numbered by finding ID so the human can
     answer by ID;
   - a `> M?:`: no proposed action. Explain in chat what the human needs to evaluate
     *this* finding, not a generic tutorial, so the human can write a `> M:` in good
     conscience; the decision stays the human's (§7);
   - an accepted finding with a routing tag: a `> C:` recording the routing, not an
     in-place edit (§8). The tag decides the routing, not your judgement.
3. **Write chat resolutions back** as `> C:`, so the report is a complete record
   without the chat.

Each finding ends in one of three ways, recorded in its `> C:`:

- **Fix** it in the right artefact, citing the commit and any status changes.
- **Dismiss** it, with the human's justification in the `> M:`.
- **Route** it upstream (findings with a routing tag): the `> C:` records the routing;
  §8 says where it goes.

Once every finding has a `> C:`, the stage file's later stages apply them. Status flips
follow the project's direction asymmetry: Claude flips backwards on revision, the human
flips forwards on review (`AGENTS.md`, *Spec status changes*). The report is committed
together with the changes it caused.

## 5. Spec edits (stage 3b of the spec, tests and implementation passes)

When the human asks for the spec edits the `> C:` annotations call for: mark each edit
red (§6), flip each affected section's status to `draft`, add a revision-log entry per
`skills/write-math-spec/SKILL.md`, add the commit to each `> C:` and commit. Touch nothing
downstream of the spec: the human re-reviews the affected sections first and flips them
`draft → reviewed`. The red marking is removed after that re-review.

## 6. Red marking

Revised text in a spec or report is marked so the human sees each change on re-read:
`<span style="color: red">…</span>` inline by default (renders in most markdown viewers
and diffs cleanly), a `> [!warning]` callout for a large revision, a caption note or red
border on a regenerated figure. The marking is removed once the human approves; the
revision log and the `> C:` annotations keep the audit trail.

## 7. `> M?:` explanations

The first explanation of a concept lives in chat; the human's `> M:` can cite it
("after the chat explanation of Lagrangian duality, apply"), so the decision stays on
record. The second time the same concept comes up, across findings or passes, the main
agent says so and the explanation is promoted to `tutorials/<concept>.md`: one page,
calibrated to this project's derivations, naming at the top the findings that prompted
it. The trigger is "came up twice", which is data, not "seems important", which is
forecasting.

## 8. Routing upstream

| Tag | Goes to |
|---|---|
| `[spec-implication]` | the spec: §5 for a contained change; a full spec pass (`spec.md`) for a substantial one, with downstream regeneration per `skills/write-math-spec/SKILL.md` |
| `[test-gap]` | a tests pass (`tests.md`) |
| `[code-implication]` | an implementation pass (`implementation.md`), or a failing-test-first fix for a small, scoped bug |

Routing schedules the upstream work; only the result pass waits for it (its stage 3b).
Upstream work not done in this session goes in a GitHub issue or the handoff
(`AGENTS.md`, *Session types*).

## 9. Re-runs

One red-team per artefact per pipeline pass, run once the artefact is stable. A second
pass after a substantial revision is a judgement call; this skill does not prescribe
one.

## 10. When to skip

- A trivial revision (typo, notation, rename, behaviour-preserving refactor) of an
  artefact that has already been red-teamed: note the prior report's commit and move on.
- An artefact explicitly marked as a working draft: red-team only stabilised artefacts.

Stage files may add prerequisites.

## Related

- `skills/write-math-spec/SKILL.md`: the status table, revision log and downstream-approval
  rules.
- `AGENTS.md`: the reviewer roster; spec status changes.
