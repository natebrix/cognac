# How early can the two-level search prove a node?

The research note *Fathoming quadratic assignment nodes with two levels
of reduced costs* covers the certificate, search and experiments.
Read the [PDF](note/two-level-reduced-costs.pdf) or compile the
[standalone LaTeX source](note/two-level-reduced-costs.tex) twice
with `pdflatex`.

See the [December 13 full solves and audits](dec13/) for the laptop
experiments and the complete tai60b comparisons in Sections 7–9.
The [later CP checks](late/) include a proof at step 100 of a tai60b
node that survived the frozen test, and an exact incumbent at step
1,000 on tai40b. The paired replays measure total node CPU and charge
every unsuccessful check.

**All 15 deep tai60b proofs were available by step 50 of the frozen
solve, before CP started.** The three published-solution controls stayed
open. For the two original pilots the live frozen checks used 150 and
453 visits respectively.
At the end of the frozen-pool solve they took 11 and 16 search visits.
Once CP began, the first took 16,338 visits at iteration 10. The second
exhausted 100,000 visits at 10 and closed in 22,724 at 50.

The [solver](../../../RUNNING.md) has independent **opt-in** checks at
[frozen exit](validation/) and during CP. The earlier check at step 50
of the frozen solve remains experimental.
All solver recipes keep their existing behavior. Keep builds and policy
settings together when resuming since the new keys enter the settings hash.

## A flat reported bound

The cut phase reports the maximum of the incoming frozen bound and the
best certified CP value. After changing the objective and penalty at the
start of CP the current scalar can fall well below that maximum.
These are fresh exact-LAP scalar certificates at the live checks.
The tai60b cutoff was 608,215,054.05, so the integer target was 608,215,055.

| Child | Frozen best | CP step | Fresh GL | RC visits | Proof |
|---|---:|---:|---:|---:|---|
| 39:1 | 608,205,062 | 10 | 608,009,805 | 16,338 | Yes |
| 30:16 | 608,184,881 | 10 | 606,892,161 | 100,000 | No |
| 30:16 | 608,184,881 | 50 | 608,047,037 | 22,724 | Yes |

The [integer reduction](../../triangle_slack/production/) writes the
certificate evaluated at a permutation as a scalar plus nonnegative
costs for each chosen assignment and each pair of chosen assignments.
The scalar allows different inner LAPs to pick mutually incompatible
partners. A single permutation must pay for those incompatibilities.
The search charges each new assignment for its interactions with the
ones already fixed. If the remaining budget cannot even cover the sum
of row minima, the partial permutation dies there.

On 39:1 at step 10 the conservatively rounded scalar was
608,009,802.4296875. A potentially improving permutation could spend at
most 52,544,402 ticks of 1/256 above it. Individual outer costs alone
removed 265 of the 529 assignments. With **only the pair costs zeroed**,
the same search evaluated 16,701 complete permutations before hitting
100,000 visits. With the pairs, it finished without reaching a single
leaf. The [four matched comparisons](ablation.csv) gave three proofs
with pairs and none without. The fourth comparison was inconclusive
in both arms. This isolates the contribution of pair costs at fixed GL
and fixed budget. It does not imply a monotone relationship between GL
and proof cost.

## Live checks on warm children

Set `cut.rc_probe_nodes = 100000` in a DNN block or in `[settings]`.
The default is zero. `cut.rc_probe_max` defaults to 30 free assignments.
At a regular CP check at 10 or 50, if ordinary stopping rules leave
work to do, the probe builds a fresh certificate from that iterate's
multiplier and cut weights. It uses the same spectral and rounding
allowances as the exit certificate, even on a lazy check. It asks for
the final integer target directly. A completed proof closes the node.
Any other result is discarded, including potential incumbent candidates.
The ordinary exit bound and the child screen keep independent budgets.

[Paired results](results.csv) use the [adaptive study's](../adaptive/)
degree-three starts, identical within each pair. The baseline runs CP
and up to five million parent visits at exit. The other arm adds the
live checks. Times include CP, certificate generation and parent search
at exit. They exclude the shared frozen solve, branching and child
screening. BLAS ran single-threaded on Linux with other jobs active.
Interpret the timings as single observations.

| CP inputs | Closed early | Iterations before → after | CPU s before → after |
|---|---:|---:|---:|
| Two pilot tai60b children | 2/2 | 1,400 → 60 | 51.95 → 2.05 |
| Three original solution-path controls | 0/3 | 360 → 360 | 14.22 → 14.90 |
| Additional tai60b siblings | 13/15 | 14,640 → 2,130 | 336.68 → 54.54 |

The [additional cases](capture.py) come from four parents in the
tai60b-261117 archive. We took all 16 siblings recorded as branched or
closed by cuts in those groups. The archive supplies ordered fixes.
We solved each parent cold, transferred its state through fp32, then
ran up to 300 frozen iterations per child. One child, 54:52, closed
there and is excluded from the paired results. Of the remaining 15,
13 closed at the first live probe. Of those 13, the baseline closed
one with CP at 640 iterations and 12 with exit RC at 1,000. Neither
arm excluded either of the two children on the published solution.
The siblings share parents and were selected for having reached cuts
or branched in a different search. Their hit rate cannot estimate the
fraction of a new tree that would close.

**All 15 early proofs** occurred with both the CP running best and the
fresh GL below the frozen bound. Across the five deep solution-path
controls, the two probes together cost 0.314 CPU seconds in total.
On every miss [the driver](probe.C) checks Y and Z byte for byte,
the encoded outgoing pool, bound history, stop and separation counts,
exit certificate, resulting bound and visit count. Two additional
70-iteration replay pairs force one-visit interruptions on the pilot
successes. The integration tests independently check the actual
branching decisions against exhaustive enumeration.

## Go back one solve

The frozen solve optimizes the child's relaxation with its inherited
cut multipliers held fixed. The warm file contains the final Y and Z.
For the RC proof we need the R-step multiplier at the check, which can
differ from the saved Z. The [diagnostic patch](frozen.patch) takes it
while the workspace is still alive, recertifies on the objective that
already includes the inherited cuts and subtracts their constant once.
The integer leaf evaluation uses the original reduced QAP shift.

We regenerated all 18 deep tai60b inputs. At 300 iterations all 18
snapshots were byte-identical to the CP experiment. We also restarted
the frozen solve with three shorter limits on the same warm children.
Each row below is a separate trial. A proof at 10 does not remove a
node from the row for 50. All three published-solution controls stayed
open at every limit. [Frozen results](frozen.csv) include all 72 checks.

| Frozen limit | Off-path proofs | Median visits per proof | Largest proof | Total visits, including misses | Extra CPU s, all 18 |
|---:|---:|---:|---:|---:|---:|
| 10 | 5/15 | 48,056 | 88,233 | 1,514,429 | 0.818 |
| 50 | 15/15 | 1,633 | 10,843 | 62,744 | 0.275 |
| 110 | 15/15 | 242 | 1,506 | 7,947 | 0.249 |
| 300 | 15/15 | 21 | 130 | 1,388 | 0.257 |

The extra CPU includes fresh certification and RC search. It excludes
the work of reaching each limit. For 30:16 the **tenth frozen step**
already sufficed (48,056 visits). After 300 frozen steps it took 16
visits. Ten CP steps later the search ran out of visits. The inference
from a flat bound should be modest. The current certificate can support
a proof. The CP steps need not have created it.

### Live frozen check

We repeated all 18 full 300-step solves with a [diagnostic](shadow.patch)
at **frozen iteration 50**. We chose a 20,000-visit budget based on
the capped runs above. We continued even after a proof. All 18 checks
matched the earlier step-50 exact and rounded GL values, visits, leaves
and decisions. All 18 exit snapshots matched the original hashes,
including after a successful proof. The [live checks](shadow.csv) cost
0.278 CPU seconds in all, of which 0.056 was spent on the three misses.
This experiment checks the effect on the iteration. It does not time a
search that actually stops here.

There is a second reason to inspect the certificate directly. With
lazy certification the fully certified running best can lag behind
the current iterate. On 39:1 the live best at step 50 was 606,957,000.
Fresh certification gave 608,090,193. That still left a gap of about
125,000 to the cutoff, which the pair search closed in 150 visits.

The new frozen option checks once at normal exit. In the
[large-node follow-up](large/)
we tested all 76 survivors of five production tai60b parent screens
with 46–55 free assignments in the children. None of 39 eligible
nodes closed at iteration 50. One closed at frozen exit in 47,503
visits, saving 460 CP iterations on a direct replay.

## Where this could pay

The [live subtree](tree.csv) uses the original tai60b recipe starting
cold at `t60m21,37:22` from the [previous study](../../triangle_slack/production/).
All four arms exhausted the stack with no improving permutation. With
exit RC disabled, the first warm probe at 10 ran out of visits. At 50
it closed the child in 548 visits. The subtree fell from 195 nodes and
164.95 CPU seconds to 17 nodes and 21.23 CPU seconds. **With exit RC
enabled both runs closed at the cold root** in about 17–18 seconds.
Neither reached a probe. Counting the savings below that root again
would overstate the benefit.

In the historical tai60b-261205 run, 191 CP phases at 30 or fewer free
assignments used only 1.37 of 567.73 cut-phase CPU hours. The range
46–55 accounted for 441.60 hours (77.8%). These are direct phase costs
under the old policy. Early pruning can also save descendant work.
Use [exposure.py](exposure.py) on a collected run to locate the time
under the actual exit RC policy.

For a large negative check we bypassed the default size limit in the
library and replayed [A33](../adaptive/) from the root with 57 free
assignments. After 110 frozen steps the fresh scalar was 607,148,209.
The frozen search used 100,000 visits with no proof in 1.41 CPU seconds
including certification. The CP probes at 10 and 50 both exhausted
100,000 visits, costing 3.50 CPU seconds together. At the 60-iteration
cap both arms had identical outputs and reached 607,498,657 after five
million exit visits. This sample gives no evidence to enable probing
at every size.

## Reproduction

Use a clean build with LAPACK as in [RUNNING.md](../../../RUNNING.md).
Run from the repository root. Each output directory must be new.
To include the large check, append `--a33 /path/to/real.bin` to the
pairs command using [the saved A33 input](../adaptive/).

```sh
make
d=experiments/admm_loop/early_rc
out=$(mktemp -d)
python3 -I "$d/pairs.py" "$out/pairs"
python3 -I "$d/tree.py" "$out/tree"
python3 -I "$d/ablation.py" "$out/pairs" > "$out/ablation.csv"
python3 -I "$d/frozen.py" --out "$out/frozen" --adaptive "$out/pairs" --siblings "$out/pairs/new"
python3 -I "$d/frozen.py" --out "$out/live" --shadow "$out/frozen/frozen.csv"
python3 -I "$d/exposure.py" infra/phase1/runs/tai60b-261205
```

The CP pairs and subtree use the current solver. The ablation and
frozen diagnostics patch temporary archives of `bb7a5592`. The frozen
diagnostic checks the SHA-256 of each 300-step snapshot against the
paired runs, or against the committed CSV when the two reference
directories are omitted. Different BLAS builds can change the bytes.

For the frozen A33 diagnostic set `state` to the absolute path of the
one-node A33 worker checkpoint with its warm files still available.

```sh
study=experiments/admm_loop
t=$(mktemp -d)
git archive bb7a5592 latest "$study/adaptive" | tar -xf - -C "$t"
cp "$t/$study/adaptive/save.C" "$t/$study/adaptive/nodes.h" "$t/latest/"
for p in early_rc/frozen adaptive/capture early_rc/a33
do
    git -C "$t" apply --no-index --ignore-space-change "$PWD/$study/$p.patch"
done
make -C "$t/latest" bnb
(cd latest && OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
    SAVE_CP_INPUT="$t/real.bin" QAP_DNN_TRACE_HIST=1 "$t/latest/bnbdrv" \
    -p ../infra/phase1/recipes/tai60b_rc.par -r "$state" -d 3 ../qaplib/tai60b.dat)
python3 -I "$study/adaptive/capture.py" "$state" "$t/real.bin" --verify
```
