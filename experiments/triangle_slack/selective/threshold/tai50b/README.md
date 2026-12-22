# Child retries on a 42-free tai50b certificate

**The historical branch chose row 19.** The first search excluded 41
of its 42 children. The retry on the remaining assignment, row 19 to
column 30, used the full 500,000 visits and left it open. That cost
0.498 CPU seconds. Every percentage from 3 through 100 makes the same
decision here when retries are enabled. The staged parent search had
exhausted its five million visits. The [split parent search](../../validation/calls.csv)
proved this parent before branching, making the threshold irrelevant
under that policy.

## What happens on other lines

All eight lines with a single interrupted search failed again on
retry. All 12 lines with more than 25% interrupted gained at least
seven exclusions apiece. **No line closed completely.** The number of
interruptions alone poorly predicts the return on this certificate.

| Line | Limited at 20k | Minimum percentage setting | Excluded on retry | Left open | Retry CPU s |
|---|---:|---:|---:|---:|---:|
| Row 19, historical | 1 | 3 | 0 | 1 | 0.498 |
| Row 8 | 11 | 27 | 10 | 1 | 2.697 |
| Column 16 | 13 | 31 | 10 | 3 | 3.201 |
| Column 27, widest | 14 | 34 | 12 | 2 | 2.771 |

These settings assume `cut.rc_child_retry_cap = 0`. For example, an
integer setting of 33 admits at most 13 of 42. A setting of 34 admits
14, exactly a third of this line.

Across all 84 alternatives, each cell belongs to one row and one
column. Considering the 12 wider lines as separate branching choices
gives 106 exclusions in 143 retries at 39.392 CPU seconds. In aggregate
the omitted children would have to cost **0.372 CPU seconds each on
average** to break even. Counting each distinct cell in those lines
once gives 94 exclusions in 127 retries at 33.360 CPU seconds.
All alternatives share this one certificate. Only one branch would
run, and we have no measured descendant costs for the other choices.

## Measurement

We used the [held-out case](../../../heldout/method.md) `h50m42.25-48`.
The earlier experiment regenerated this parent and child and saved the
certificate after 2,400 cutting-plane iterations. We retained the
archived scale of 256 and one-unit reserve. We chose this case after
seeing a promising alternative line.

The [production driver](../../validation/panel.cpp) screens each of
1,764 assignments once at 20,000 visits, then retries each interrupted
search once at 500,000 fresh visits. Times are single-threaded process
CPU seconds in the search calls. We omit repeated certificate setup,
CP and descendant solves. The [trace](calls.csv.gz) uses zero-based
indices in the reduced QAP. The [report](summary.txt) translates lines
back to original zero-based QAPLIB labels. It checks every historical
row 19 status, visit count and leaf count against the earlier replay.

## Reproduction

From the repository root, audit the stored run with Python 3.

```sh
d=experiments/triangle_slack/selective/threshold/tai50b
python3 -IB "$d/report.py" | diff -u "$d/summary.txt" -
```

For a fresh replay use Bash, GCC with C++17 and Python 3.11+ with NumPy
on little-endian Linux. Set `HELD` to the
[collection directory](../../../heldout/method.md#commands) containing
`h50m42.log`, `h50m42.25-48.pool` and `h50m42.25-48.pool.residual`.
The first two are also available under [heldout/data](../../../heldout/data/).
The dense residual must match the [digest](../../../stage_trials/dense.sha256).
The final command compares outcomes and counters across every cell and
prints the new timings.

```sh
set -eo pipefail
w=$(mktemp -d)
g++ -std=c++17 -O3 -march=native -Ilatest "$d/../../validation/panel.cpp" latest/rcbound.C -o "$w/panel"
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -IB "$d/capture.py" "$w/panel" "$HELD" | gzip -n > "$w/calls.csv.gz"
python3 -IB "$d/report.py" "$w/calls.csv.gz"
```
