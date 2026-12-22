# Parent RC targets at CP exit

**At five million visits the target schedule changed the bound on three
misses and changed no closures.** The direct walk saved 13.3% of visits
on the fourteen completions, but saved only 0.31% across all seventeen.
Most work was in the same three capped searches. I would keep intermediate
bounds available and first test skipping the parent walk on very wide
tai80b gaps.

## Matched replays

The [driver](replay.cpp) uses the unchanged [RCBound](../../../latest/rcbound.C)
search on the original dense, scale-256 residuals from the [nine open warm
cases](../warm/staged.csv) and [eight held-out cases](../heldout/staged.csv).
These are regenerations from immediate parents, with a one-unit reserve in
the offset. The CPU comparison covers integer setup and parent searches.
The common CP phase, disk I/O, Python and any subsequent work are outside
the measurement. There is no claim of end-to-end savings.

Let $b$ be the ceiling of the incoming bound and $K$ the next integer above
the cutoff. Each policy shares a single visit allowance across its attempts.
Only complete walks can supply a bound or a witness.

* **Legacy** calls `improve`, starting at $b+100000$ and advancing by
  50,000 with every target clipped to $K$. For gaps below 100,000 this
  already goes straight to $K$, including ordinary small-scale grid QAPs.
* **Direct** calls `direct` at $K$ with the whole allowance.
* **Half** tries $b+\lfloor(K-b)/2\rfloor$ when above $b$, then spends
  all remaining visits on $K$.
* **Reserve** gives the first walk at $K$ all but a quarter of the
  allowance. On exhaustion, the reserved visits try the halfway target,
  then repeatedly halve the remaining gap until the next miss or no
  intermediate integer remains.

| Policy | Visits on completions | Visits on all | CPU s including setup | Bound gains on the three misses, thousands |
|---|---:|---:|---:|---:|
| Legacy | 353,956 | 15,353,956 | 10.20 | 150, 250, 350 |
| Direct | 307,020 | 15,307,020 | 9.37 | 0, 0, 0 |
| Half | 308,812 | 15,308,812 | 9.63 | 127, 191, 186 |
| Reserve | 307,020 | 15,307,020 | 9.90 | 127, 191, 279 |

The misses, in order, are tai60b `34:1`, tai60b `34:16` and tai50b
`25:48`. All four policies excluded eleven off-path nodes and returned
exact witnesses on the same three optimum paths. The [runner](run.py)
rescored each witness on the full original directed matrices. These
checks rely on the archived CP certificates and their margins.

Each input was initialized once with `RCBound::init`. Charge its CPU
to each policy, plus the median of four searches in rotated order.
The 1.47 s of common setup is included in every column total. The
three capped walks dominate timing and vary in leaf count and cost per
visit, so the 0.83 s difference between direct and legacy is noisy.
[Individual trials](schedules.csv) and [totals by cap](summary.txt)
record those costs, including interrupted searches.

At smaller budgets a redundant walk can cost a proof. At 20,000
parent visits on tai60b `27:16` (50 free), direct and half closed in
15,239 and 15,702 visits. Legacy needed 50,844, and reserve allocated
only 15,000 to the final goal. At 200,000 visits the four schedules
again closed the same cases. A stress test at 265,000, chosen after
seeing the counts, separates direct (262,813) and half (263,548)
from legacy (270,747) and reserve on `34:46` (40 free). These are
parent caps even when numerically equal to a production child cap.

## A separate decision for wide gaps

The [trace check](exposure.txt) looks at $(K-b)/|K|$ when $K>0$.
For the Mac tai35b and tai40b solves with both searches, a 0.05% rule
would have skipped one of six successful parent proofs. On the fourteen
unsuccessful searches the screen still excluded 301 children. All fourteen
parents had the same branching line and immediate child set in the
screen-only runs. The incoming bound differed on six of them.

A 1% rule would leave those twenty searches unchanged and skip all
seven available tai80b exits (1.34% to 2.02%) after the pilot's wide
root and selected depth-one CP phases. These spent 35 million parent
visits for three gains of about 100,000 each and zero parent proofs.
The traces combine setup, parent and screen CPU, so dividing out the
parent's share by visits is unwarranted.

Test **only** skipping `improve` above 1% first. Keep certificate setup
and the child screen. Neither its final target nor its residual depends
on a finished intermediate stage. But the stage can strengthen the
inherited bound and affect branching weights. Check the chosen lines,
children and subsequent CPU before adopting any threshold. This is a
retrospective proposal specific to these Taillard runs. No production
policy changed.

## Reproduction

Use Python with NumPy, C++17 and assertions enabled. From the checkout
root the eleven committed compact archives cover all nine warm cases
and the two 40-free held-out cases. Their goals, bounds, outcomes,
visits and leaves match the dense results at five million visits for
all four policies. Compact mode skips integer setup. The driver exposes
the private search state only in the test translation unit to load
the archive and set intermediate targets.

```sh
set -eo pipefail
d=experiments/triangle_slack/stage_trials
w=$(mktemp -d)
export OPENBLAS_NUM_THREADS=1
g++ -std=c++17 -O3 -march=native -Ilatest "$d/replay.cpp" -o "$w/rc"
python3 -I "$d/run.py" "$w/rc" --cached --check > "$w/compact.csv"
python3 -I "$d/summarize.py" | diff -u "$d/summary.txt" -
python3 -I "$d/exposure.py" | diff -u "$d/exposure.txt" -
```

The full [dense inputs](dense.sha256) were local files from the
earlier studies. Recollect via the [warm](../warm/README.md#reproduction)
and [held-out](../heldout/method.md#commands) instructions. Point
`WARM` and `HELD` at their respective data folders with the logs,
pools and native little-endian residual files. Floating-point changes
during recollection can change the certificates. Use `--check` only
with the original matching inputs.

```sh
for cap in 5000000 200000 20000 265000; do
  python3 -I "$d/run.py" "$w/rc" --warm "$WARM" --heldout "$HELD" \
    --repeat 4 --cap "$cap" > "$w/$cap.csv"
  python3 -I "$d/summarize.py" "$w/$cap.csv"
done
```
