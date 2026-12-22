# Replaying the joint search trials

Run from the checkout root at the study commit. The solver sources are
those of `b34b6235`. Use Linux, Python 3.11 with NumPy and SciPy, and
GCC with C++17. The scripts read trusted research inputs only. The
[build](build.py) checks its insertion points in `latest/rcbound.C` and
writes a separate kernel and executables to the scratch directory.

## Quick checks

```sh
set -eo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
d=experiments/triangle_slack/joint
w=$(mktemp -d)
python3 -IB "$d/summary.py"
python3 -IB "$d/lines.py"
python3 -IB "$d/retry.py"
python3 -IB "$d/history.py" | diff -u "$d/history.txt" -
python3 -IB "$d/build.py" "$w"
"$w/check"
python3 -IB "$d/run.py" "$w/replay" --only t60m40.34-1 --modes 0 2 6 7
```

[check.C](check.C) completely enumerates 72 independent QAPs of sizes
2–7 with three cutoffs and all eight kernels. It tests parents, all
forced pairs, exact values and witnesses, and tiny interruption limits.
Cases include asymmetry, signed costs, nonzero diagonals and symmetrized
halves. Three singleton controls exercise bits 63, 64 and 79. For the
address and undefined-behavior checks use `build.py "$w/san" --sanitize`
and run `"$w/san/check"`. LeakSanitizer was disabled under tracing on this
host with `ASAN_OPTIONS=detect_leaks=0`.

## Handover cases

The default data include all nine warm and two held-out inputs.
For the full 17, set `HELD` to a copy of `experiments/triangle_slack/heldout/data`
augmented with the six extra `.pool.rc.gz` caches. These were supplied
separately as `rc-heldout-six.zip`. [Digests](compact.sha256) identify the
17 files. To regenerate them, use the [held-out collection and cache
instructions](../heldout/method.md#commands). The dense inputs for changing
the order of the QAP are covered there and in the [warm study](../warm/).
Use `--raw` for the dense representation. The archived compact representation
omits pairs that cannot be affordable and clips sufficiently large costs.
This preserves valid exclusions but can change the LAP duals and visit
counts. Here we checked the 51 overlapping direct cases (modes 0, 2, 4)
and 2,400 overlapping screens (0, 1, 2, 4) against raw inputs. Outcomes,
values, visits and leaves matched throughout.

```sh
export HELD=${HELD:-experiments/triangle_slack/heldout/data}
trial() {
  python3 -IB "$d/run.py" "$w/replay" --heldout "$HELD" "$@"
}
trial --modes 0 2 4 5 6 7 --repeat 3 > "$w/parents.csv"
trial --staged --modes 0 2 6 7 --repeat 3 > "$w/staged.csv"
trial --staged --modes 0 10 12 16 --repeat 3 > "$w/mixed.csv"
trial --screen --modes 0 1 2 4 5 6 7 --repeat 3 > "$w/screens.csv"
trial --screen --cap 500000 --modes 0 2 --repeat 3 > "$w/deeper.csv"
trial --screen --cap 1000000 --modes 0 1 2 6 > "$w/long.csv"
trial --only h60m40.34-16 --all-cells --modes 0 1 2 6 7 > "$w/all.csv"
for line in r51 c10; do
  trial --only h60m40.34-16 --line "$line" --cap 1000000 --modes 2 6 7 > "$w/$line.csv"
done
```

Output cell indices and the `line` field for screens use the reduced
problem's zero-based A-row and B-column order. The command-line `--line`
uses original indices. The names in the report, `history.txt` and `lines.py`
are original. In the staged tables `line` encodes the floating input bound,
`bound` includes completed stages, and `value` is populated only for exact
solutions. For the dense order checks set `WARM` and `HELD` to the dense
data directories, including logs and pools.

```sh
python3 -IB "$d/recheck.py" "$w/replay" "$WARM" "$HELD" > "$w/recheck.csv"
```

## Early CP and solver checks

Set `fresh` to the scratch directory produced by the [fresh capture](fresh/).
The endpoint checker matches the unmodified kernel's original walk. Both
replay drivers independently rescore exported permutations in full QAPLIB
coordinates. Each assignment of every smaller matrix is tested, including
lines the solver would never choose. Only one trial is used for the deeper
earlier-CP comparison. This diagnostic also supplies the per-cell timings
to study conditional retries.

```sh
python3 -IB "$d/endpoints.py" "$w/replay" "$fresh" > "$w/early.csv"
python3 -IB "$d/fresh_lines.py" "$w/replay" "$fresh" > "$w/fresh-lines.csv"
python3 -IB "$d/fresh_lines.py" "$w/replay" "$fresh" --deeper \
  --detail "$w/cells.csv" > "$w/fresh-deeper.csv"
python3 -IB "$d/solve.py" --witness > "$w/witness.csv"
python3 -IB "$d/solve.py" > "$w/solve.csv"
```

The two solver checks build the original and the forced-LAP-only
implementation in a temporary source copy. They require the Linux
SciPy LP64 OpenBLAS library. They use the existing tai25b laptop recipe,
turn off parent search and independently check the saved incumbent and
empty frontier. Timings are single runs. `summary.py`, `retry.py`,
`history.py` and `lines.py` read the archived tables beside the scripts.
The larger tables were compressed with `gzip -n`.
