# Two-sided first-pass screening on warm sko49t branches

**Two-sided pricing removed eleven additional children for a net
saving of 69.55 CPU seconds** on the two selected siblings. All eleven
closed in their first DNN phase when solved independently. Both methods
excluded the same five assignments that the original study proved.

| Case and chosen line | Original exclusions | Two-sided exclusions | Screen CPU change | Avoided child CPU | Net saved |
|---|---:|---:|---:|---:|---:|
| c35, column 42 | 5/43 | 15/43 | −0.35 s | 64.36 s | 64.71 s |
| c7, column 6 | 0/43 | 1/43 | +1.09 s | 5.94 s | 4.84 s |

Even after the stronger screen, these lines retain 28 and 42 children.
Neither qualifies for a second pass at 36%. A separate choice of
first-pass method thus matters. Both warm shortfalls, 23.19 and 58.19,
fall inside a 0.3% gate at this cutoff. That differs from the cold
study where c7 missed by 74.87 and fell outside the proposed gate.
These siblings alone cannot determine a good gap threshold or the
impact on a whole solve.

## Comparison

The frontier branch at `40133b4d` uses the dual prices from the
forced-pair assignment problem and prices and branches on both sides
in Mode 2. Cognac at `ed22e872` already does that in `RCBound::retry`.
We compared that routine directly with `RCBound::screen` at the
same **20,000 visits per child**. Each starts fresh. No search
receives a second budget in the policies being priced.

The [frontier experiment](https://github.com/natebrix/cognac/blob/40133b4d/experiments/triangle_slack/frontier/run_sko_grid_lab.py)
started from fixed assignments, solved without a parent warm state and
specified the branching line. We instead used the [prior warm study](../../sko49/),
including its original depth-five parent checkpoint. Its rule 12 chose
a different line from the historical one, so both depth-six children
were projected from the same parent with only the common parent bound.
The solver then selected the actual line in each child. This is a
small diagnostic at reduced CP budgets. Neither case is a full solve.

## Accounting

The [temporary patch](pair.patch) times each of the two calls per
candidate in both orders on one certificate. It restores counters before
the ordinary screen. Only the ordinary call supplies the saved frontier.
Each parent therefore runs once. The instrumented parent times contain
extra calls and must be excluded from the timing comparison.

We compute the mean screening time for each method over the two orders,
then charge the cost difference against the measured solver CPU for
the children whose outcome changed. Those children run from the
original frontier with counters reset. The [pricing script](price.py)
requires agreement between repetitions, exact baseline frontier
membership and a complete solve of every omitted child at its initial
node. It rejects a lost exclusion because that would require an
additional control to obtain the missing child. All descendants
common to both policies are outside this calculation.

The [recorded results](results.txt) can be checked from the tracked
[data](data/) using Python 3.11 or later from the repository root.

```sh
d=experiments/triangle_slack/frontier_review/grid
python3 -IB "$d/report.py" | diff -u "$d/results.txt" -
```

The report checks the first DNN and CP iteration counts, scalar bounds,
line, cutoff, exclusions and baseline visit counts against the
[earlier records](../../sko49/results.csv). The common warm matrix file used for
both siblings had SHA-256
`619aeae0aa0d50bc059c140e55cceb38ac63cf779faa8c34eb4e67800814bc85`.

## Fresh replay

The recorded run used Linux, GCC and one SciPy OpenBLAS thread.
Use the regular DNN build instructions in [RUNNING.md](../../../../RUNNING.md)
for your BLAS library. Floating point differences may change the
parent trajectory. The parent regeneration below can be skipped
when reusing the original warm study directory with `c.state`,
`c.nodes` and its `warm/` directory. In that case copy only these
inputs to a new replay folder. The driver refuses existing outputs.

```sh
set -eo pipefail
d=experiments/triangle_slack/frontier_review/grid
w=$(mktemp -d)
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
git archive ed22e872 latest | tar -xf - -C "$w"
patch -d "$w" -p1 < "$d/pair.patch"
make -C "$w/latest" bnb
solver="$w/latest/bnbdrv"
replay="$d/../../sko49/replay.py"
python3 -IB "$replay" "$w/replay" c parent --solver "$solver"
for name in c35 c7; do
    GRID_PAIR=1 python3 -IB "$replay" "$w/replay" "$name" auto --solver "$solver"
    python3 -IB "$d/price.py" "$w/replay" "$name" --solver "$solver"
done
python3 -IB "$d/report.py" "$w/replay"
```

## Production option

After the paired test, we enabled the same first pass with
`cut.rc_child_two_sided = 1` on the research branch. The option
defaults to zero. The independent solver runs used the same projected
inputs and no diagnostic patch. On both lines the production solver
matched **every remaining assignment**, visit count and leaf count of
the two-sided test. Check the [archived states and counters](data/production.zip)
with `python3 -IB experiments/triangle_slack/frontier_review/grid/production.py`.
The archive omits the large warm matrices.

For a fresh check after the replay above, use the current DNN build
of `latest/bnbdrv`. Only this import of older test inputs needs
`--allow-settings-change`.

```sh
for name in c35 c7; do
    out="$w/enabled/$name"
    mkdir -p "$out/warm"
    awk '{print} /^\[settings\]$/{print "cut.rc_child_two_sided = 1"}' \
        "$w/replay/$name-auto.par" >"$out/two.par"
    (cd latest
     QAP_DNN_WARM_DIR="$out/warm" QAP_RC_TRACE="$out/rc" QAP_NODE_TRACE="$out/nodes" \
     QAP_DNN_TRACE="$out/dnn" ./bnbdrv -p "$out/two.par" -r "$w/replay/$name-auto.input" \
        --allow-settings-change -d 6 -s SYM/sko49t.sym -o "$out/out.state" \
        ../qaplib/sko49t.dat >"$out/log" 2>&1)
done
python3 -IB "$d/production.py" "$w/enabled/c35" "$w/enabled/c7"
```

The [paired sko42 spec](../../../../infra/phase1/specs/sko42-rc-screen.spec)
holds scale, visit budget, guide, cutoff and hardware fixed. It varies
only the first-pass routine. Adding a shortfall gate or enabling retries
in the same experiment would prevent attribution to this change.
