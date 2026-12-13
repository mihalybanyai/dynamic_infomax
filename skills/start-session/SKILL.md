---
name: start-session
description: >-
  Open and close a session. At the start, restore context: read the handoff,
  skim the open workflow issues, read the named artefact, check a spec's §0.1
  against its body, summarise, declare the session type, and wait for the human.
  At the end, file what is left open, rewrite the handoff and commit. Use when
  the human opens a new session, or resumes one after long enough that context
  may have slipped, by naming the artefact to work on (e.g. "Continuing work on
  dynamic_infomax: specs/003-….md"); and when the human says the session is
  ending.
argument-hint: "[artefact to work on | end]"
---

# Start a session, and end it

## Starting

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

The summarise-before-acting step is deliberate: it surfaces misalignments between what
Claude thinks the state is and what it is, before any tool call that might compound a
misunderstanding.

## Ending

When the human says the session is ending:

1. **File what is left open**, each item where a later session will look for it: a problem
   in a closed spec in `specs/known-issues.md`; a change the workflow needs in
   `meta/workflow-issues.md`; everything else in the handoff.
2. **Rewrite `meta/handoff.md`** for where the project stands now. Replace the old one (git
   keeps it), carrying over only what is still open. Its parts:
   - the title `# Handoff — <date>`, then the session type and what the session did, with
     anything done in the other territory;
   - **Where we left off**: the state of the work, with commits; what is running or
     uncommitted, and how to pick it up;
   - **Open threads (decisions for the human)**: numbered, including any §0.1 mismatch still open;
   - **Next session — start here**: the first steps, in order.
3. **Commit** the session's work and the handoff, in separate commits. Leave the human's own
   uncommitted changes alone, and name them. Push only if asked.
4. **Tell the human** in a few lines what was committed, what is not, and what the next
   session starts with.

A session that changed nothing the next one needs to know leaves the handoff as it is. A
handoff found stale at the start of a session is rewritten at its end: the one of
2026-11-29 was still in place after spec 002 closed on 2026-12-07, pointing the next
session at work long done.
