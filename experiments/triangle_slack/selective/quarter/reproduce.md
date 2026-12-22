# Reproducing the A29 and B29 comparison

Use this research checkout, Python 3.11+ and a DNN-enabled build of
`latest/bnbdrv`. The solver change is in `2bf5a0ab`.
Run in Bash from the repository root. The recorded solver used GCC,
single-threaded SciPy OpenBLAS and four independent processes. The
test is CPU intensive. Each 57-free parent alone can take tens of
minutes. Choose fewer jobs on smaller machines.

## Inputs

The archive `tai60b-a29-b29.zip` contains both single-node checkpoints
and the parent matrices in its relative `warm/` directory.

```sh
set -eo pipefail
d=experiments/triangle_slack/selective/quarter
w=$(mktemp -d)
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
unzip -q tai60b-a29-b29.zip -d "$w/inputs"
manifest="$PWD/$d/inputs.sha256"
(cd "$w/inputs" && sha256sum -c "$manifest")
```

For regeneration instead of unpacking, set `d`, `w` and the thread
variables as above. Use the older [root-path replay](../../tai60b/replay.py).
Floating point differences between builds can change the warm states
and later search decisions. The experiment requires both second-level
parents to have actually emitted the r1 child assigning 1 to 29.

```sh
python3 -IB "$d/../../tai60b/replay.py" latest/bnbdrv "$w/path" root
python3 -IB "$d/../../tai60b/replay.py" latest/bnbdrv "$w/path" ancestors
python3 -IB "$d/trial.py" "$w" prepare --root-replay "$w/path"
```

## Compare

```sh
python3 -IB "$d/trial.py" "$w" parents --jobs 4
python3 -IB "$d/trial.py" "$w" leaves --jobs 4
python3 -IB "$d/trial.py" "$w" summary --csv "$w/leaves.csv" --traces "$w/traces.zip"
```

The parent phase intentionally uses `--allow-settings-change` to bring
the old root-path checkpoints into both policies. It runs four independent
searches through depth three. Both policies use the full
[retry recipe](../../../../infra/phase1/recipes/tai60b_retry.par). The
quarter policy adds only `cut.rc_child_retry_cap = 0`. Both use a starting
incumbent of 608,215,055, with the child witness and split parent policies off.
The solver's total CPU counter in each output state includes all work at
that node. Do not add the retry trace times a second time.

The leaf phase matches children by ordered fixes. It requires an identical
parent decision before retry, equal first-pass visit and leaf counts, and
the same node records, cut pool, FW data and Y/Z matrix bytes for retained
children. It solves each distinct baseline child once in a separate
process under the baseline policy with counters reset. The prior cloud
trace sets the execution order only. Every shared child gets exactly the
same measured CPU charge on both sides. This pairing is valid here because
the script requires each child to finish before reaching a child screen,
the only decision affected by the new setting. It rejects any further
branching, new incumbent or unfinished node. A complete comparison on a
different tree that branches below these children would require separate
descendant runs under each policy.

## Earlier sensitivity study

```sh
python3 -IB "$d/sensitivity.py" | diff -u "$d/sensitivity.txt" -
```

This last command uses only archived cells in [joint](../../joint/). It
checks the original ten summary rows before comparing additional gates.
A completed line in this table has no capped searches left. A completed
search that finds a feasible solution is counted separately from an
exclusion. These CPU figures exclude DNN and descendants.
