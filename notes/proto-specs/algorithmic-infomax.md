# Proto-spec: algorithmic infomax

**The direction** (MB, 2026-12-06): which priors can an agent build, from what knowledge of its
model, at what cost, and how close do they come to `p*`? That holds about three specs (*Three
questions*), and under IR-4 each needs its own. **Candidate question for the first:** which
ingredients of `p*` do its work, and what does each cost to compute? **MB decides** which of the
three comes first.

*Stub, 2026-12-13, drafted by Claude. MB's scope: the cheap algorithms, the variational
direction, perhaps empowerment, and controls for the proposed mechanisms by which priors have
their effect.*

## Three questions

1. **Mechanism**, the candidate above. Each cheap construction leaves out one ingredient of
   `p*`, so the cheap algorithms are also the controls. Most of the material exists.
2. **Variational `p*`.** Can a learned sampler or network replace the solver, for large models
   or across budgets at once? Two parked ideas, and a cheap first test in one dimension.
3. **Empowerment.** The same [capacity](../../GLOSSARY.md#channel-capacity) problem with the
   agent choosing the input ([literature map](../../literature/empowerment.md)). It shares
   question 2's method (*What mirrors our objects*, item 7), so it waits for question 2.

## What we have on the mechanism

Sources: the [cheap-priors note](../cheap-priors.md), not yet reviewed by MB, and spec 002's
[report](../../experiments/002-foreign-q-prediction/REPORT.md). Losses are in nats.

| Ingredient of `p*` | Construction without it | What we know |
|---|---|---|
| Exact [atom](../../GLOSSARY.md#atom) positions | the packing prior: a net of states one noise unit apart, with capacity weights | average information within 0.08 of `p*`'s; worst case up to 0.7 above the capacity |
| Capacity weights | the same net, equal weights | at `D = 4`, worse by 0.13–0.29 on the worst nature |
| A description of the faces (the limits of the parameter space) | the packing prior, built from fits alone | in exp-decay, short of the capacity by 0.13 at `D = 4` and 0.87 at `D = 26` |
| The right budget | the packing prior, built for another budget | a third of the true budget loses 0.24 on average; three times it gains 0.06 on average and loses at most 0.16 |
| Any budget | [Jeffreys with fixed spikes on the faces](../parked_ideas.md#mass-on-the-faces-without-the-budget-or-the-frame-2026-12-06) | not built; the report's open question 1 |
| Discreteness | blurred atoms (cheap-priors note, *Open*) | not built; no comparison in spec 002 tests atoms alone |

Three more parked ideas bear on cost and knowledge:
[what an agent can compute about its model](../parked_ideas.md#what-an-agent-can-compute-about-its-model-2026-11-30),
[advantage per unit of construction cost](../parked_ideas.md#advantage-per-unit-of-construction-cost-2026-10-24)
and [priors carried as `K` samples](../parked_ideas.md#deployable-priors-as-k-sample-agents-2026-11-26).
A list of further stand-ins is in the [budget note](../budget-value-of-information.md), §9.

## What we have on the variational side

- [Particle or variational `p*`](../parked_ideas.md#particle-or-variational-p-for-large-d-2026-11-26):
  atoms that move, at one budget. The cheap-priors note's *uphill mover* is nearly the same.
- [Budget-conditioned prior network](../parked_ideas.md#budget-conditioned-prior-network-2026-11-13):
  one network for all budgets, with the one-dimensional test.

## Needed, in order, for the mechanism question

1. **MB reviews the cheap-priors note**, on which most of the table rests.
2. **Choose the ingredients.** The last two rows are the open ones; the first four could enter
   as known results.
3. **Build the two missing constructions** in a scratch script, at exp-decay `D = 2`, before
   any spec text: if the spiked Jeffreys needs a different weight at each resolution, the
   question is already half answered.
4. **Choose the setting**: one model family, few `D`, and natures both on the faces and away
   from them.
5. **Define cost**, if it stays in the question: time, storage or description length. The
   parked entry leaves this open.
6. **Move the packing prior into `src/`**, with tests. The note's scripts are exploratory.

## Leave out

- Questions 2 and 3, and `K`-sample agents: each brings its own concepts.
- Spec 002's full panel of natures and its one-step score.

**To read, for question 2** (none is in `resources/`): Dauwels 2005 on particle
Blahut–Arimoto, and Nalisnick & Smyth 2017, whose bound Abbott & Machta found too crude.
