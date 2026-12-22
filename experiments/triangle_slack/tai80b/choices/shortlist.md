# When is it worth a second look at a branching line?

The old NBEST question has two parts. Can the cheap ranking keep the
eventual winner in contention? How large a saving does the stronger
comparison have to earn to pay for itself? The archives let us measure
the first on six parents and put a price on the second. They do not
establish a net speedup.

## A proposed rule

1. **Keep the ordinary Rule 9 choice.** With DNN marginals and both
   directions legal, this recipe ranks by the sum of squared first DNN
   marginals, then runs QPB lookahead between one row and one column.
   Here `branch.xbar_lines` controls the width. The block's
   `candidates` setting applies to the fallback.
2. **Set a budget before widening.** Let W be projected descendant CPU
   under the ordinary choice. Allow at most a fraction b of W for extra
   selection. Skip the comparison unless that buys the extra QPB work
   and two full warm DNN lines. A trial value of b = 5% would ask
   whether we can plausibly save one hour in twenty, including cases
   when the comparison changes nothing. This is a spending limit to
   investigate, with no evidence yet that it is optimal.
3. **Use QPB to nominate alternatives.** On eligible nodes consider
   the best marginal line on each legal side and fill to eight by
   marginal score. Keep the ordinary choice and the two highest QPB
   lookahead scores among the others. Reuse existing lookaheads. These
   widths describe the available experiment. Neither is a proposed
   universal constant.
4. **Score the ordinary line first.** Use warm DNN probes and the
   existing `sb.exp = auto` score. Try the most promising rival's
   lowest QPB children first. Stop as soon as the rival cannot win
   that score. Attempt the next rival if the budget allows. Keep the
   best fully scored line, falling back to the ordinary choice if time
   runs out before a comparison finishes.

The [current DNN strong brancher](../../../../latest/bnb.C) already
implements the score and the partial-score stop. It runs before ordinary
Rule 9. Its `sb.early = 2` uses the parent's QPB reduced costs for the
order. The proposal passes finalists and child lookahead information
from Rule 9 to a second stage. It would require integration. All the
stops here concern line selection only. They cannot fathom a QAP node.

## What survives a prefilter?

The [tho30](../../../tho30_solve/line_truth/README.md) and
[tho40](../../../tho40_line_truth/README.md) archives have three parents
apiece and eight lines at each parent. The replay reconstructs the eight
from the marginal ranking and checks that the original Rule 9 choice
matches. The CPU columns give a perfect chooser the cheapest measured
descendants on each retained list, with selection free.

| Retained lines | Cheapest of eight retained | tho30 CPU s | tho40 CPU s |
|---|---:|---:|---:|
| Ordinary Rule 9 | 0/6 | 1,337.8 | 1,752.1 |
| Top marginal row and column | 0/6 | 1,337.8 | 1,737.3 |
| Top two of each | 4/6 | 1,208.3 | 1,655.6 |
| Best QPB lookahead of eight | 2/6 | 1,353.9 | 1,650.6 |
| Ordinary plus best other QPB | 2/6 | 1,238.7 | 1,624.6 |
| Ordinary plus two best other QPB | 6/6 | 1,203.6 | 1,559.0 |
| All eight | 6/6 | 1,203.6 | 1,559.0 |

The cheapest lines ranked **3, 3, 2, 1, 3, 1** by QPB within the eight.
Thus requiring the wider QPB winner to disagree with Rule 9 would miss
both of the largest opportunities on tho30. All six winners were columns
and the three finalists here were always columns. That limits what we can
infer about other families and directions. Other lines outside the eight
have no measured subtree cost.

A price check on tho30 illustrates the danger. On the three finalists,
replaying [30-step warm probes](sampled/README.md) with the automatic
score and early stopping selected 1,208.3 CPU s of descendants and cost
208.6 s. The sum of 1,416.9 s **exceeds** the original 1,337.8 s. This
combines separate warm probes and cold subtree runs. It gives no reuse
credit and omits extra QPB costs.

## What would a comparison cost on tai80b?

Hold out both [row comparison](rows.md) parents. Use the remaining 68
parents and 262 fresh draws in the [depth-two survey](../../../../infra/phase1/runs/tai80b-depth2/depth2.txt).
Use its pre-existing parent gap bands. Estimate depth-two CPU and
depth-three counts as in that survey. As a rough price for each generated
depth-three node, charge one average first solve from the depth-two draws
(0.178 CPU h). This omits its cut phase and everything deeper. Variation
in first-solve cost alone can move this estimate in either direction.

At the observed cost per iteration, two full lines of 79 children times
110 iterations would cost 32.29 CPU h. Compare that to estimated work
per parent, before allowing for early stops, QPB overhead or retries.

| Gap after parent bound | Parents | Depth-two CPU h | Depth-three count | W proxy, CPU h | Two lines / W |
|---|---:|---:|---:|---:|---:|
| Below 5M | 17 | 22.0 | 170 | 52 | 61.7% |
| 5M to below 10M | 30 | 89.4 | 1,680 | 388 | 8.3% |
| At least 10M | 21 | 142.4 | 3,992 | 853 | 3.8% |

At 5% only the largest band clears the initial DNN cost. Its budget is
about 43 CPU h. Scoring three entire lines would cost about 48 CPU h,
so the third depends on early exits. The 10M boundary is specific to
this survey. The quantity to transfer is the **fraction of work needed
to break even**. The [earlier depth and gap study](../../../sb_gate/README.md)
also found that gap predicts how much work is at stake far better than
it predicts the fraction recoverable by changing the line.

## How soon can a rival lose?

For a child let u be its remaining shortfall divided by the parent's
shortfall, clipped to [0,1]. The [existing automatic score](../../../../RUNNING.md)
is the root L of

$$
e^{-L} + \sum_{u_i>0} e^{-L(1.1-u_i)} = 1.
$$

Smaller is better. At the leading line's L, once the rival's partial
left side exceeds one, no unseen child can bring it back down. Even
giving every remaining child an immediate fathom would leave it behind.

| Parent | L row 75 | L row 11 | Row 11 children needed | Row 75 CPU h | Extra CPU h | Total CPU h |
|---|---:|---:|---:|---:|---:|---:|
| `6:36` | 16.028 | 17.935 | 11/79 | 15.46 | 2.27 | 17.73 |
| `6:20` | 15.127 | 17.410 | 10/79 | 15.09 | 2.03 | 17.12 |

This uses all 79 row 75 children, followed by row 11 in increasing child
QPB bound order. Decreasing final xbar instead needed 13 and 7. The
ordinary sum of normalized shortfalls would choose row 11 at `6:20`.
These are replays of ordinary first solves with variable stopping times.
The two rows were specified in advance for the earlier experiment. The
records cannot tell us which challengers the proposed eight-line filter
would actually produce here.

Both comparisons spent CPU to confirm the default. Even a correct
rejection has zero gross benefit over leaving the original choice alone.
The next useful evidence would be measured savings where the second
stage **changes** a line, counting all its costs and the costs of the
unchanged decisions too.

Run `python3 -IB experiments/triangle_slack/tai80b/choices/shortlist.py`
from the repository root. No solver build or fleet is needed.
