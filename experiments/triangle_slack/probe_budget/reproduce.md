# Checking a run and reproducing the pilot

Use Python 3.11 or later from the repository root. For the archived
study the following checks need no solver build or network access.

```sh
set -eo pipefail
d=experiments/triangle_slack/probe_budget
python3 -IB "$d/check.py"
python3 -IB "$d/report.py" | diff -u "$d/results.txt" -
python3 -IB tests/phase1_finish_test.py
```

## Monitor a completed fixed-allowance run

The [collector](../../../infra/phase1/finish.py) publishes a compact
CSV for late live probes with `--push`. No solver change is necessary.
The node number groups probes from the same DNN trace line within
one export. Set `--base` to that run's fixed visit limit.

```sh
csv=infra/phase1/runs/tai60b-p36/live_progress.csv
python3 -IB "$d/budget.py" "$csv" --base 200000
python3 -IB "$d/budget.py" "$csv" --base 200000 --ceiling 1000000
```

To check an older run from a local DNN export without collecting again,
create the CSV separately. Only the new CSV option changes the output
of the preexisting live report.

```sh
python3 -IB experiments/admm_loop/early_rc/late/live_report.py \
  infra/phase1/exports/tai60b-retry/dnn.txt.gz --progress > /tmp/retry-probes.csv
python3 -IB "$d/budget.py" /tmp/retry-probes.csv
```

* `weaker` counts GL values below the prior high. `opposite` counts
  those where the running best improved since the previous ready check.
* `hit` includes the `exact` incumbent updates. `at_risk` counts
  proofs beyond a proposed smaller limit at that check.
* `unobserved` counts misses offered more visits than the trace ran.
  Their outcomes are unknown. If such a search succeeds, later
  checkpoints on that node would disappear.
* `held` and `offered` sum reductions and additions to the allowance.
  They measure limits. A proof can return early. Changes in CPU require
  fresh timings. No estimate of saved time follows from these counts.

## Rebuild the small study

Use Bash, GCC, a little-endian Linux host and single-threaded BLAS.
The recorded tests used SciPy OpenBLAS with `-O3 -march=native
-ffp-contract=off`. Select BLAS and LAPACK as in
[RUNNING.md](../../../RUNNING.md). Rebuilds on different hosts can
change floating point trajectories. Keep the patches in scratch
directories. The production solver does not read `TEST_RC_CEILING`.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
w=$(mktemp -d)
for k in capture trial order; do
    mkdir "$w/$k"
    git archive a1ea50b9 latest | tar -x -C "$w/$k"
done
patch -d "$w/capture/latest" -p1 <"$d/../frontier_review/twins/capture.patch"
patch -d "$w/trial" -p1 <"$d/trial.patch"
for k in capture trial; do
    make -C "$w/$k/latest" -j2 bnb
done
```

Use the existing [warm parent c](../sko49/). Its two earlier children
c35 and c7 are controls. Five other assignments were historical CP
leaves. The replay projects each assignment from a common parent whose
actual branch line differed. These siblings use the earlier cutoff
23,384.05 and short CP limit. All runs have the same automatic precision.
The paired experiment calls the same solver twice on c22, leaving the
ceiling unset in the control. Run with absolute paths.

```sh
python3 -IB "$d/../sko49/replay.py" "$w/grid" c parent --solver "$w/capture/latest/bnbdrv"
python3 -IB "$d/grid.py" "$w/grid" "$w/capture/latest/bnbdrv"
bash "$d/pair.sh" "$w/grid" "$w/trial/latest/bnbdrv" "$w/trial"
g++ -std=gnu++17 -O3 -march=native -ffp-contract=off -Ilatest \
  "$d/order/driver.cpp" latest/rcbound.C -o "$w/price"
python3 -IB "$d/price.py" "$w/grid" "$w/price" >"$w/walks.csv"
```

The saved [grid trace](grid.dnn) and [node records](grid.nodes)
concatenate the seven `c*-auto.dnn` and `c*-auto.nodes` files in the
same order. [Walker CPU](walks.csv) excludes the common setup. Each
call starts at the root of its certificate. Run order is base, ratio,
flat and then the reverse. Both arms of the [paired test](pair/) record
CP CPU immediately after each walk and at the end of the iteration loop
and final certification. The reported net result subtracts the mean
walk cost difference across all seven from the measured c22 tail saved.

## Search order and extended visit limits

Follow the [twin capture instructions](../frontier_review/twins/reproduce.md)
through creation of the four warm captures. Set `TAI` to the resulting
directory containing `a24` and `b24`. The grid and Taillard binary files
share the same format. Only the separate instrumented builds print the
fraction of completed sibling mass. At an active DFS level with $j$
completed options out of $n$, the fraction up through that level is
$(j+f)/n$ with $f$ the fraction from the next level. Start with zero at
the next unvisited node. Reversing traversal changes this diagnostic
without changing the set searched to completion in these cases.

```sh
patch -d "$w/order" -p1 <"$d/order/progress.patch"
for name in measure reverse; do
    if [ "$name" = reverse ]; then
        patch -d "$w/order" -p1 <"$d/order/reverse.patch"
    fi
    g++ -std=gnu++17 -O3 -march=native -ffp-contract=off -I"$w/order/latest" \
        "$d/order/driver.cpp" "$w/order/latest/rcbound.C" -o "$w/order/$name"
done
python3 -IB "$d/order/sample.py" "$TAI" "$w/grid" "$w/order" >"$w/samples.csv"
diff -u "$d/order/samples.csv" "$w/samples.csv"
```
