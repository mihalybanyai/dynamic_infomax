---
name: start-session
description: >-
  Restore context at the start of a session: read the handoff, skim the open
  workflow issues, read the named artefact, check a spec's §0.1 against its
  body, summarise, declare the session type, and wait for the human. Use when
  the human opens a new session, or resumes one after long enough that context
  may have slipped, by naming the artefact to work on (e.g. "Continuing work on
  dynamic_infomax: specs/003-….md").
argument-hint: "[artefact to work on]"
---

# Start a session

## Procedure

`AGENTS.md` is loaded automatically. Then:

1. **Read `meta/handoff.md`**: where the last session left off. Where the human says the
   handoff is stale on a point, rely on the current files, not the handoff.
2. **Skim `meta/workflow-issues.md`** for open items relevant to today's task.
3. **Read the artefact** the human names, and the skill(s) that govern today's work.
4. **If the artefact is a spec**, check its body against its `### 0.1 Human summary` and
   report any mismatch first (`AGENTS.md`, *Human summary (§0.1)*).
5. **Summarise** in two short paragraphs: (a) the state of the project, (b) the
   immediate task. Declare the session type (`AGENTS.md`, *Session types*).
6. **Wait** for the human to confirm before taking any action. If the summary is wrong,
   the human corrects it; re-summarise before proceeding.

If the human names the model the session must run on, print your declared identity first
and stop if it differs.

## Why

The summarise-before-acting step is deliberate: it surfaces misalignments between what
Claude thinks the state is and what it is, before any tool call that might compound a
misunderstanding.

## The bookend

At the end of a session, `meta/handoff.md` is updated so the next start reads something
current. The session-end routine is not codified yet (workflow issue "Codify
session-end routine").
