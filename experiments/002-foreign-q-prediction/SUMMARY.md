<!-- summary of: rows=594 cells=94 src=69db1ec73125 -->
*Claude's reading of the tier-2 table, `D ≤ 4` (2026-12-06), for MB to review and rewrite. The prose is not computed; the two tables under it are.*

**In short.** Knowing the budget beats [Jeffreys](../../GLOSSARY.md#jeffreys-prior) in the cones at every resolution and in most exp-decay rows finer than its base noise; Jeffreys' worst loss grows with `D` while `p*`'s stays flat. In exp-decay a prior that knows the frame (the uniform) does better than `p*` at every resolution, and one that knows an ordering of the rates ([`p_ref`](../../GLOSSARY.md#reference-prior)) does at base and coarser. On the one-step score `r_N` the priors are practically tied.

*How it is read.* Close calls are ties (MB): a gap counts when it exceeds two Monte-Carlo errors, a fifth of the larger of the two losses, and 0.05 nats, the last two Claude's choice. Counts are over rows at `D ≥ 2` outside the worlds of `p*` and its relatives, where a lead is built in (§3.7). At `D = 1`, the control, `p*` leads Jeffreys in no row.

**Budget against Jeffreys** (`R_N`; first column of the table).
- *Cones: the budget wins, more with `D`.* `p*` is never behind in the square cone, at any `σ/√N` from 0.35 to 4; in the uniform's world its lead grows from 0.24 nats at `D = 2` to 1.50 at `D = 4`. The curvature cells read alike. The exception is the nested natures' thick half, at both fall-offs, where Jeffreys' θ1-marginal `∝ θ1^{D−1}` puts its mass: Jeffreys leads there by about 0.4–0.5 nats, flat in `D`.
- *The taper takes the lead away.* At taper ½ the rows tie; at taper 0 Jeffreys is the uniform, and there is nothing to win.
- *Exp-decay: resolution decides.* `p*` leads in most rows finer than base, in about half at base, and trails in most coarser. On the few-rates nature at `D = 4` its gap runs smoothly from −6.3 nats at `σ/√N = 0.035` to +0.4 at 0.4, the `σ` and `N` cells agreeing where they meet. In the window's box it trails in most rows but leads by 4.0 nats on few rates.
- *Insurance, the clearest trend.* Over the rows outside its relatives' worlds, `p*`'s largest loss is flat in `D`: about 0.6 nats in the square cone, 1.3–1.5 in exp-decay. Jeffreys' grows: from `D = 2` to 4, 0.47 → 1.56 nats in the square cone, 1.56 → 3.96 in the fall-off cone, 1.38 → 3.83 in exp-decay, where it reaches 8.55 at `N = 8`.

**Frame or ordering against budget** (`R_N`; second and third columns).
- *Exp-decay: the frame and the ordering usually win.* The uniform beats `p*` in most rows at every resolution and in both boxes, typically by 0.3–0.6 nats. `p_ref` does too at base and coarser resolution; finer than base its edge narrows to medians of 0.04–0.10 nats, still ahead in 61 of 152 readings and behind in 40. Knowing the frame at the wrong scale does not help: A&M's log-normal `p_LN` loses to `p*` in most rows finer than base and in half at base, and ties at coarse resolution.
- *Cones: a tie.* There `p_ref = p_U`, and it ties with `p*`, except at coarse `σ` (2, 4), where the uniform leads in 7 of 12 rows.
- *Curvature cells: the budget beats the ordering*, where `p_ref` is built and differs from the uniform; against the uniform it splits.

**Among the budget-conscious priors** (second table).
- *Undershooting the budget costs; overshooting does not.* `p*` beats the prior built for a tenth of the budget in 79 of 85 rows. The one built for ten times the budget is never beaten by `p*` in exp-decay or the curvature cells, and beats it in 18 of 31 exp-decay rows.
- *`p_proj` and `p*` tie* in the cones, and in all but 4 of 24 curvature-cell rows. In exp-decay `p_proj` leads in 13 of 31 rows by 0.18–0.36 nats, in Jeffreys', the uniform's and `p_ref`'s worlds at `D = 2`–4. Each twin, built with a fresh `p_proj` cloud, reproduces the gap within 0.05 nats, so it is beyond the build noise for which §6.4 item 3 reads no order.
- *`p_LN^*`, the log-normal tuned to the budget,* trails `p*` on `R_N` (behind in 15 of 31 exp-decay rows, ahead in 7) but leads it on `r_N` (15 of 31); its largest loss grows like Jeffreys' (3.87 nats at `D = 4`), so it does not insure.
- *`p_lat`, built for `r_N`,* leads `p*` there in exp-decay's and the curvature cells' other worlds (11 of 31; 11 of 24), and ties with or trails it in the cones.

**The one-step score `r_N`** (last column). Its losses are a twentieth of `R_N`'s (Jeffreys' median 0.04 nats outside its own world), and most rows tie. Where they do not, `p*` leads Jeffreys on the nested and stress natures (few rates, the thin half, the vertex) and trails in the other priors' worlds (the uniform's and `p_ref`'s above all).

**To decide (MB), from this summary.** (1) The practical reading's two constants: a fifth of the loss, and 0.05 nats. (2) Whether `p_proj`'s lead in exp-decay, reproduced by the twins, is read as an order, against §6.4 item 3.
