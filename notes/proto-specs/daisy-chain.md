# Proto-spec: the daisy chain

**Candidate question.** Does the daisy chain, once each of its steps is an equation, settle on
the right likelihood and a stable coarse-graining? The chain alternates model building
(compute a new `p*`), Bayesian inference and efficient coding (EC: refit the likelihood).
**MB decides:** the objective of the model-building step (step 1 below), on which the rest
depends. The notes abbreviate model building as MB; here MB is always Misi.

*Stub, 2026-12-13, drafted by Claude. MB's aim for the spec: iron out the maths, find an
informative test setting, run simulations.*

## What we have

- **The loop and its gaps**: [derivation note](../daisy_chain_derivation.md), §1 and the table
  in §2. In the table `m` counts past observations and `n` future ones.
- **The signal and the EC step as equations** (§7.1–§7.2 of that note), written after the
  table, which still lists both as missing. The EC equation is clean only when the noise
  level is all that is wrong (§7.5).
- **Uncertainty about `n`** costs little under log-loss (table in §2;
  [budget note](../budget-value-of-information.md), §2).
- **A reading of the chain as discovery**:
  [causal-discovery note](../daisy_chain_causal_discovery.md), speculative.
- **Earlier simulations**, of a biased coin. The repo has the
  [notebook](../../resources/sequential_infomax.ipynb) but not the code it imports
  (`infomax_class.py`).

## Needed, in order

1. **An objective in which the past enters by definition.** The current derivation does not
   give one, and the gap is wider than the known one at `main.tex` line 316:
   - *The derived objective double-counts.* The draft sets `p(X|x̃) = p(X)`, where `x̃` is the
     synthetic past observation and `X` the future data. Given `x̃` the future is predicted
     from the posterior, not the prior, so the two differ. The result is
     `I(θ;x̃) + I(θ;X)`, which exceeds the intended `I(θ;x̃) + I(θ;X|x̃)` by
     `I(X;x̃)`[^double].
   - *The intended objective forgets.* If `x̃` follows the model, as the mutual information
     requires, then `I(θ;x̃) + I(θ;X|x̃)` is the static objective at `n + 1` observations, and
     the old data appear nowhere in it. They enter only because `x̃` is sampled from the old
     posterior's predictions instead. So in the form that works in simulation, the chain's
     memory comes entirely from what the note calls an approximation.
   - *Where to look.* The draft avoids defining the joint distribution of the old and the new
     parameter, `p(θ, θ_old)`. Defining it, or stating the working form as an objective in its
     own right (the note's Resolution 1), is the choice to make.
2. **The role of `m` against `n`** in that objective (table in §2).
3. **A test setting.** It needs a likelihood parameter for EC to fit, and a `p*` that takes
   seconds. The biased coin, where the note proposes to test model building (§6), has no
   noise parameter, so EC as written in §7.2 has nothing to tune there. A one-parameter Gaussian
   channel with unknown noise has both [guess][^setting].
4. **Controls**, so that a result is about the loop: a fixed prior with EC, and model
   building without EC.
5. **What counts as working**: the fixed point the loop should reach, and the recovery
   expected after the world changes.

## Leave out, each a possible later spec

- Causal discovery. It asks for a latent with a direction, and rests on steps 1 and 5
  (its note, §5).
- The `β`-search dual and decision losses (derivation note, §7.4 and §7.5).
- Cheap `p*` for larger models: [algorithmic stub](algorithmic-infomax.md).
- Human predictions, such as [anticipated exposure](../../empirics/anticipated_exposure.md).

[^double]: Write `r(x̃) = Σ_θ p(x̃|θ) p(θ)`, the note's `p_new`. The derived future term is
    `Σ_x̃ r(x̃) Σ_θ p(θ|x̃) D_KL(p(X|θ) ‖ p(X))`, and `Σ_x̃ r(x̃) p(θ|x̃) = p(θ)`, so it equals
    `I(θ;X)`. Since `X` and `x̃` are independent given `θ`, `I(θ;X) = I(θ;X|x̃) + I(X;x̃)`. This
    takes `x̃ ~ r`; under the old posterior's predictions the derived form is not a mutual
    information in general.

[^setting]: Settled by running EC alone in that channel, with the prior held at `p*` for the
    assumed noise: whether the refitted noise reaches the true one.
