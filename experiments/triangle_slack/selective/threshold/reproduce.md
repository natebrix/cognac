# Reproducing the percentage study

Use a DNN-enabled build of `latest/bnbdrv`, Bash and Python 3.11 or
later. The recorded runs used GCC, single-threaded SciPy OpenBLAS on
Linux and four independent processes for each phase of the paired
study. A single 57-free parent can take tens of minutes. Choose fewer
jobs on machines with less RAM. Start in the repository root.

## Paired warm subtrees

The optional `tai60b-a24-b24.zip` archive includes two single-node
checkpoints, each referencing a matrix in the relative `warm/` directory.

```sh
set -eo pipefail
d=experiments/triangle_slack/selective/threshold
w=$(mktemp -d)
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
unzip -q tai60b-a24-b24.zip -d "$w/inputs"
manifest="$PWD/$d/inputs.sha256"
(cd "$w/inputs" && sha256sum -c "$manifest")
```

To regenerate the checkpoints from scratch, set the variables as
above and replace the unzip and hash check with the following commands.
The inputs for this study came from the original
[root replay](../../tai60b/replay.py). A new build can change the
settings hash and floating point trajectory. Both depth-two parents
must actually emit the indicated child.

```sh
python3 -IB "$d/../../tai60b/replay.py" latest/bnbdrv "$w/path" root
python3 -IB "$d/../../tai60b/replay.py" latest/bnbdrv "$w/path" ancestors
python3 -IB "$d/../quarter/trial.py" "$w" prepare --pair 24 --root-replay "$w/path"
```

Then compare the two policies. The original A29/B29 study is still
the default with `--pair 29`.

```sh
trial="$d/../quarter/trial.py"
python3 -IB "$trial" "$w" parents --pair 24 --jobs 4
python3 -IB "$trial" "$w" leaves --pair 24 --jobs 4
python3 -IB "$trial" "$w" summary --pair 24 --csv "$w/leaves.csv" --traces "$w/traces.zip"
```

Both policies start from [tai60b_retry.par](../../../../infra/phase1/recipes/tai60b_retry.par)
with `cut.rc_child_retry_cap = 0`. The sole difference is
`cut.rc_child_retry_pct` at 25 or 40. Only the two parent replays
per input use `--allow-settings-change` to import the old warm state.
The [pairing checks](../quarter/reproduce.md#compare) require identical
retained child records, cut pools and matrix bytes. Each child is
solved once under the control policy. The comparison fails if a
shared child reaches any further branching decision. All times
include the solver's complete work at the indicated node, including RC.

## Independent roots

Use the staged parent and child policies from [December 13](../../../admm_loop/early_rc/dec13/).
This measures the complete set of retries available on each root line.
The starting incumbent is one above the optimum, without a guide.

```sh
for pct in 25 100; do
  base="$w"
  if [ "$pct" = 25 ]; then base="$w/control"; fi
  for spec in 35:283315446 40:637250949; do
    n=${spec%:*}
    out="$base/tai${n}b"
    mkdir -p "$out/warm"
    unzip -p experiments/admm_loop/early_rc/dec13/laptop-data.zip "tai${n}b-both/policy.par" |
      awk -v pct="$pct" '{print} /^\[settings\]$/{print "cut.rc_child_retry = 500000\ncut.rc_child_retry_pct = " pct "\ncut.rc_child_retry_cap = 0"}' >"$out/root.par"
    (cd latest
     QAP_NODE_TRACE="$out/nodes" QAP_RC_TRACE="$out/rc" QAP_DNN_TRACE="$out/dnn" \
     QAP_DNN_WARM_DIR="$out/warm" ./bnbdrv -p "$out/root.par" -u "${spec#*:}" \
       -d 0 -o "$out/frontier.state" "../qaplib/tai${n}b.dat" >"$out/log" 2>&1)
  done
done
for n in 35 40; do
    python3 -IB "$d/roots.py" "$w" "$n"
done
```

The root comparison measures only the marginal retry work. Each control
root supplies clean single-node inputs for the children missing under
the wider policy. The script checks the matching first-pass counts,
shared child data and termination of each omitted child. The shared
subtrees are outside this calculation.

## Early CP stress test

Use NumPy, GCC with C++17 and the two original
[57-free binaries](../validation/stress.md) in `$FRESH`. The runner
checks their hashes. The `--all-screens` mode omits both parent walks
and retries every limited cell on the archived line. The default
validation panel remains unchanged.

```sh
v="$d/../validation"
g++ -std=c++17 -O3 -march=native -Ilatest "$v/panel.cpp" latest/rcbound.C -o "$w/panel"
python3 -IB "$v/stress.py" "$w/panel" "$FRESH" --all-screens >"$w/stress.csv"
```

## Check archived results

No solver or input archive is needed for the accounting checks. These
use the recorded trace counters, leaf CPU timings, prior cloud trees and
the original [A29/B29 archive](../quarter/).

```sh
python3 -IB "$d/audit.py" | diff -u "$d/audit.txt" -
```

The [independent root archive](roots.zip) contains states, recipes,
solver traces and the SHA-256 digest of each warm matrix. The following
check reads those stored digests. The original experiment compared
the matrix bytes by hashing the actual files.

```sh
check=$(mktemp -d)
unzip -q "$d/roots.zip" -d "$check"
for n in 35 40; do
    python3 -IB "$d/roots.py" "$check" "$n" --archived
done | diff -u "$d/roots.txt" -
python3 -IB "$d/tai50b/report.py" | diff -u "$d/tai50b/summary.txt" -
```
