---
name: document-experiment
description: >-
  Set up and write up an experiment directory in experiments/: a PLAN.md before
  the run (question, hypothesis, method, success criteria, failure modes) and a
  write-up of the results after it. Use when starting or completing an
  experiment.
argument-hint: "[experiment directory]"
---

# Document an experiment

## Goal

Every experiment is a directory containing enough information that a
labmate (or future you) can:

1. Understand what question the experiment was trying to answer
2. Reproduce the run
3. Read the results without re-running the code

## Procedure for starting an experiment

1. **Create the directory.** `experiments/NNN-short-name/`, sequence number
   continuing from existing experiments.

2. **Write a `PLAN.md`** with:

   - **Question** — one sentence. What are we trying to learn?
   - **Hypothesis** — what we expect to see, and why.
   - **Method** — pointers to specs/code involved, plus the experimental
     setup (hyperparameters, datasets, seeds).
   - **Success criteria** — how will we know if the hypothesis is supported?
   - **Failure modes to watch for** — what could go wrong and silently
     produce a misleading result?

3. **Set up the directory:**
   ```
   experiments/NNN-short-name/
   ├── PLAN.md
   ├── run.py            # or run.sh — the entry point
   ├── config.yaml       # optional: only if the settings are not in PLAN.md and run.py
   ├── output/           # gitignored
   └── REPORT.md         # written after the experiment, see below
   ```

## Procedure for completing an experiment

After the experiment is run, write a `REPORT.md` in the experiment directory. Where the
experiment's spec has a Report section, that section fixes the report's contents and
order. Otherwise the report has:

- **Result** — one paragraph. What happened.
- **Figures** — embed or link the key plots.
- **Interpretation** — does this support the hypothesis? What does it mean?
- **What I'd do differently** — for the next iteration.
- **Provenance** — git commit hash, date, hardware, runtime.

## Output

A new `experiments/NNN-short-name/` directory with `PLAN.md` initially, then
`REPORT.md` and results after the run.
