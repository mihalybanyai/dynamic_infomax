# Proto-spec: block towers

**Candidate question.** When someone learns the hidden masses of blocks from watching a few
towers stand or fall, does a prior built for that number of towers predict new towers better
than [Jeffreys](../../GLOSSARY.md#jeffreys-prior) does? The geometry check of 2026-12-14
says: only in a design chosen to make it so. **MB decides** whether that is still worth a
spec, or whether to take the alternative under *Needed*, step 1.

*Stub, 2026-12-13, drafted by Claude. MB expects to take this direction first, because it also
serves the essay.*

## What we have

Everything is in the [block-towers note](../block-towers.md), not yet reviewed by MB.

- **A model family we did not design**, with a nature the experimenter controls (§2, §4).
  It answers part of the parked idea
  [Benchmark natures](../parked_ideas.md#benchmark-natures-2026-11-09), which asks for such
  models.
- **A first result** (§3). With perceptual noise as the budget, which direction is stiff
  varies from tower to tower, but at the noise fitted to people the widths form no
  hierarchy.
- **Why the question is about masses** (§4). Perceptual noise on positions has the same
  Fisher metric everywhere, so there the prior has nothing to act on. Learning masses from
  outcomes has spec 002's structure: the budget `N` is the number of towers watched.
- **The geometry check** (§4.1). With blocks stacked in random order there is no
  [co-volume](../../GLOSSARY.md#co-volume) gradient, and Jeffreys is nearly the uniform prior.
  With a fixed order and masses up to 100 times apart there is one, and Jeffreys loses to `p*`.
  Even then the uniform prior over log masses mostly does as well as `p*` or better, as in spec
  002's exp-decay, and the gaps are about 0.01 nats per tower at `N = 30`.

**What it means for a spec.** The appeal was a model family we did not design. But the gradient
appears only once we choose the stacking order and the mass range, so a spec on masses would
mostly repeat spec 002 in a new setting.

## Needed, in order

1. **Choose the question.** The alternative is MB's to-do in the root
   [README](../../README.md): how the true and the perceived geometry of a tower differ. It is
   a question about models, with no prior in it. The position geometry does vary strongly from
   tower to tower (§3 and §3.1), and §6 step 3 of the note comes closest to a first step.
   The steps below are for the mass question.
2. **Fix the task**: a fixed stacking order, the mass range, and a learner who sees how each
   tower falls, not only whether it stands (§4.1).
3. **A solver for discrete outcomes.** Spec 002's assumes Gaussian noise
   (`src/infomax/capacity.py`), and spec 000's a single parameter. The check's
   script has a rough one.
4. **Sources.** Battaglia et al. 2013 is not in `resources/`. Human data on learning masses
   from towers may exist: Hamrick, Battaglia, Griffiths & Tenenbaum 2016, "Inferring mass in
   complex scenes by mental simulation", *Cognition* [recalled][^hamrick].

## Leave out

- The physics engine: the static model is exact for a single column.
- Viewing time and other human manipulations of the budget (note, §5).
- Most of spec 002's cast. `p*`, Jeffreys and the uniform may be enough: in spec 002 the
  ranked prior added nothing that the uniform or Jeffreys did not show
  ([report](../../experiments/002-foreign-q-prediction/REPORT.md), *The questions, answered*).

[^hamrick]: Settled by opening the paper: what participants saw, how many towers, and whether
    their judgments are available per trial.
