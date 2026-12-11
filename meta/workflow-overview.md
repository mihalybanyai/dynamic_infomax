# How work flows through this repo

> The map of the workflow: the stages a piece of research passes through, the skill that
> runs each, the record each leaves, and where the human decides. The skills hold the
> procedures; this file shows how they fit. Updated at each spec's close
> (`skills/check-consistency/SKILL.md`, *At a spec's close*).

## 1. The pipeline

An idea becomes a spec, the spec becomes tests, the tests constrain the code, and the
code runs the experiment. Each stage ends at a red team, and nothing downstream starts
until the human has reviewed what it builds on (`AGENTS.md`, *Test gates*).

```mermaid
flowchart TD
    classDef artefact fill:#f8f8f8,stroke:#333,color:#000
    classDef skill fill:#e8eef8,stroke:#1f4e79,color:#000
    classDef human fill:#fff4cc,stroke:#b8860b,color:#000
    classDef redteam fill:#e8d5e8,stroke:#7d3c98,color:#000
    classDef record fill:#d5e8d4,stroke:#1f4e79,color:#000

    IDEA[/"idea · notes/"/]
    KI[("specs/known-issues.md<br/>of the specs it builds on")]
    WS{{"write-math-spec"}}
    SPEC[/"spec · specs/NNN-*.md<br/>status table, revision log"/]
    H1(["human: each section<br/>draft → reviewed"])
    RTC{{"red-team · spec, conceptual<br/>(optional, before the algorithm)"}}
    RTS{{"red-team · spec"}}
    DT{{"derive-test-suite"}}
    TESTS[/"tests · tests/test_NNN_*.py<br/>+ standalone eye-test script"/]
    RTT{{"red-team · tests"}}
    IS{{"implement-spec<br/>codegen → eye test → suite → docs"}}
    H2(["human: approves<br/>the eye-test figure"])
    CODE[/"code · src/ · docs/NNN/<br/>CODEGEN_LOG.md"/]
    RTI{{"red-team · implementation"}}
    DE{{"document-experiment<br/>+ manage-randomness"}}
    RES[/"experiment · experiments/NNN/<br/>PLAN.md, run.py, REPORT.md"/]
    RTR{{"red-team · result"}}
    DONE(["established result"])

    IDEA --> WS
    KI -.-> WS
    WS --> SPEC --> H1
    H1 --> RTC -.-> SPEC
    H1 --> RTS --> DT --> TESTS --> RTT --> IS --> H2 --> CODE --> RTI --> DE --> RES --> RTR --> DONE
    H2 -. rejected .-> IS

    RTT -. route upstream .-> SPEC
    RTI -. route upstream .-> TESTS
    RTR -. route upstream .-> CODE

    class IDEA,SPEC,TESTS,CODE,RES artefact
    class WS,DT,IS,DE skill
    class H1,H2,DONE human
    class RTC,RTS,RTT,RTI,RTR redteam
    class KI record
```

Hexagons are skill runs, slanted boxes the artefacts they leave, rounded yellow boxes the
human's decisions. Every red team adds one more: the human annotates each finding
(`> M:`, or `> M?:` for "I can't evaluate this") before anything is applied. A finding
that belongs to an earlier stage is routed back there (dashed arrows) rather than fixed in
place; any red team can route to any earlier stage, and the diagram shows only the
nearest.

## 2. One cycle, two entries

Every stage runs the same cycle. The author enters at *generate*; a red team enters at
*review*, with a fresh sub-agent whose context holds none of the author's reasoning.

```mermaid
flowchart LR
    classDef step fill:#f8f8f8,stroke:#333,color:#000
    classDef decision fill:#fff4cc,stroke:#b8860b,color:#000
    classDef terminal fill:#d5e8d4,stroke:#1f4e79,color:#000
    classDef upstream fill:#fadbd8,stroke:#922b21,color:#000
    classDef entry fill:#e8d5e8,stroke:#7d3c98,color:#000

    IN([inputs]) --> G[generate] --> R[review]
    EX([finished artefact]) --> SUB[fresh sub-agent] --> R
    R --> D{resolve<br/>each finding}
    D -- apply --> A[edit, mark red,<br/>log the revision] --> R
    D -- dismiss --> DI[record why]
    D -- route --> UP[(earlier stage)]
    DI --> DONE([no findings left])
    R -. no findings .-> DONE

    class IN,EX,DONE terminal
    class G,R,A,DI step
    class SUB entry
    class D decision
    class UP upstream
```

- **Three resolutions per finding.** Apply, dismiss with a reason, or route to the stage
  that owns it. Routing keeps a finding from being force-fixed in the wrong artefact.
- **No exit while findings remain**, though stages add gates of their own (status flips,
  the eye test).
- **Every resolution leaves a trace in two places**: the edit, and a log, status row,
  revision entry or annotation that says why. Changed text stays red until the human
  approves it (`skills/red-team/SKILL.md` §6).

## 3. What each stage leaves

| Stage | Skill | Leaves | The human decides | Red-team report |
|---|---|---|---|---|
| Spec | `write-math-spec` | `specs/NNN-*.md` (status table, §0.1 in the human's words, revision log), `diagrams/NNN-*` | each section's status; §0.1 | `specs/NNN-*-redteam.md`; conceptual: `-redteam-conc*.md` |
| Tests | `derive-test-suite` | `tests/test_NNN_*.py`, an eye-test script, the spec's property-to-test table | whether the tests say what the spec says | `tests/test_NNN_*-redteam.md` |
| Implementation | `implement-spec` | `src/infomax/`, `docs/NNN-*/README.md` (design decisions, testing notes, call graph), `experiments/NNN-*/CODEGEN_LOG.md` | the eye-test figure; how each test failure is resolved | `docs/NNN-*/redteam-impl.md` |
| Experiment | `document-experiment`, `manage-randomness` | `experiments/NNN-*/PLAN.md`, `run.py`, `output/provenance.json`, figures, `REPORT.md` | what the result means | `experiments/NNN-*/redteam-result.md` |

All four red teams run through `skills/red-team/`: its `SKILL.md` holds what they share
(the spawn gate, the sub-agent's rules, annotation, deciding, spec edits, red marking,
routing), and one stage file each holds what is specific.

## 4. The implementation stage in detail

The stage with the most steps. Boxes are the states of the repo, diamonds the steps that
change them; italics mark the human's decisions. Nothing is intermediate: the codegen log,
the design decisions, the testing notes and the red-team report are all kept.

```mermaid
flowchart TD
    classDef stage fill:#f8f8f8,stroke:#333,color:#000
    classDef gate fill:#fff4cc,stroke:#b8860b,color:#000
    classDef terminal fill:#d5e8d4,stroke:#1f4e79,color:#000
    classDef offramp fill:#fadbd8,stroke:#922b21,color:#000

    S0["<b>Entry</b><br/>spec ✓ · tests ✓ (red-teamed)"]
    S1["<b>After codegen</b><br/>+ code · CODEGEN_LOG<br/>+ design decisions"]
    S2["<b>After eye test</b><br/>+ eye-test figure"]
    S3["<b>After full suite</b><br/>all files done · per-test hashes<br/>+ testing notes"]
    S4["<b>After docs</b><br/>+ call graph · data flow"]
    S5["<b>After red-team report</b><br/>+ redteam-impl.md"]
    S6["<b>After triage</b><br/>spec, code, docs revised<br/>files back to pending-tests"]
    S7["<b>Approved</b><br/>everything stable"]

    T1{{"implement-spec 1<br/>code generation, file by file"}}
    T2{{"implement-spec 2<br/>eye test<br/><i>human approves the figure</i>"}}
    T3{{"implement-spec 3<br/>full suite<br/><i>human triages failures</i>"}}
    T4{{"implement-spec 4–5<br/>documentation, handoff"}}
    T5{{"red-team 1<br/>sub-agent: spec → docs → code"}}
    T6{{"red-team 2–3c<br/><i>human annotates, decides</i><br/>spec, code, docs edited"}}
    T7{{"red-team 3d<br/>re-run eye test and suite"}}
    UP[("earlier stage")]

    S0 --> T1 --> S1 --> T2 --> S2 --> T3 --> S3 --> T4 --> S4
    S4 --> T5 --> S5 --> T6 --> S6 --> T7 --> S7
    S2 -. eye test rejected .-> T1
    S6 -. test gap or spec implication .-> UP

    class S0,S1,S2,S3,S4,S5,S6 stage
    class S7 terminal
    class T1,T2,T3,T4,T5,T6,T7 gate
    class UP offramp
```

Collapsed here, in full in the skills: the test-failure branch inside T3
(`skills/implement-spec/SKILL.md`, stage 3), the annotation cycle inside T6
(`skills/red-team/SKILL.md` §4), and the per-file and per-test commits that make T1 and
T3 many commits rather than one.

## 5. Around the pipeline

What keeps sessions, findings and the workflow itself in step.

| Record | Written | Read |
|---|---|---|
| `meta/handoff.md` | at a session's end | by `start-session`, with the artefact named and its §0.1 checked |
| `specs/known-issues.md` | when any later check finds a problem in a closed spec | before building on that spec, or reopening it (`write-math-spec`, step 2) |
| the consistency check | weekly (scheduled, report only), after moving files, and at a spec's close with the overview and `bootstrap.py` | by the human, who approves the proposed fixes |
| `meta/workflow-issues.md` | when the workflow itself needs a change | at the start of substantial sessions |
| `meta/what-worked.md`, `meta/what-didnt.md` | after a pattern proves itself, or fails | when revising a skill |
| `README.md`, *TODO* | by MB, as reminders | pruned of done items by the consistency check (M3) |
| `meta/audit-*.md` | at an infrastructure audit | when its proposals are taken up |

`bootstrap.py` packs the workflow's files (AGENTS.md, the skills, the tool tutorials,
templates for the rest) into one script that sets up a new project in this shape. It is
regenerated from the repo with `uv run python bootstrap.py --refresh` at each spec's
close, when the consistency check runs with `--spec-close` (S1).

## Related

- `AGENTS.md`: the conventions this file maps (*Test gates*, *Known issues of closed
  specs*, *Repo consistency*, the iron rules).
- `skills/README.md`: every skill, one line each.
