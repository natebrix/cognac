# Reproducing the four-arm comparison

Use the research checkout on Linux with C++17, Python 3.11 or later and
single-threaded BLAS. Launch from the checkout root. No AWS access is needed.
The solver and integration tests use the normal build process in
[RUNNING.md](../../../RUNNING.md). The recorded Linux runs used LP64
OpenBLAS from SciPy, GCC 14.2, one process per solve. Use a common build
for the four arms. Each trial starts a separate solver process.

## Inputs

The supplied `selective-tai60b-inputs.zip` contains the exact starting
states, the parent checkpoints, traces and referenced DNN matrices.
Extract it to a fresh folder and keep the relative `warm/` paths. Use the
hashes in `inputs.sha256` to verify the files. The larger
`selective-dense.zip` contains the 17 dense certificate inputs for the
[separate kernel validation](validation/). Its `warm/` and `heldout/`
contents go next to **copies** of the corresponding handover logs and pools,
separately from the warm subtree checkpoints.

```sh
set -eo pipefail
d=experiments/triangle_slack/selective
w=$(mktemp -d)
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
unzip -q selective-tai60b-inputs.zip -d "$w/inputs"
(cd "$w/inputs" && sha256sum -c inputs.sha256)
```

Alternatively, replace the unzip and hash check with the following
regeneration. Floating point and settings-hash differences can change the
bytes. Compare the resulting prefixes, inherited bounds and lines before
comparing search decisions to the recorded experiment.

```sh
python3 -IB "$d/prepare.py" "$w/inputs" t60m21 t60m25 t60m40 h60m40
python3 -IB "$d/../tai60b/replay.py" latest/bnbdrv "$w/path" root
python3 -IB "$d/../tai60b/replay.py" latest/bnbdrv "$w/path" ancestors
python3 -IB "$d/prepare.py" "$w/inputs" t60m57 --root-parent "$w/path/a"
```

[prepare.py](prepare.py) starts the 21–40 parents with `tai60b.par` at the ordered
prefix in the [warm](../warm/cases.csv) or [held-out](../heldout/cases.csv)
manifest. The upper bound is 608,215,055. The run stops after branching
once. All children share the parent's certified bound, FW starting point,
cut pool and fp32 Y/Z. The 40-free states here were prepared with the
previous `f0c443f7` build, the smaller states with the experimental solver
and both policies disabled. The same parent state is used for every arm.

The cold parent regeneration can choose a different line from the historical
tree. Here the solver chose r33 for the 21-free set, r35 for 25 and c26
for both 40-free sets. We use actual exported children for those choices.
For the alternative r30 and r34 fixes, construct the node from the original
prefix plus that one fix, with the common parent bound, warm data and a
zero predicted bound. No other child's prediction or local bound is used.
These are valid alternative branches and do not reconstruct the exact
older CP certificate. The preparation script checks the common bound,
permutation coordinates, pool, parent reference and checkpoint round trip.

For the 57-free control we used a real r1 child from the earlier
[root replay](../tai60b/from_root/ancestors.csv) under `tai60b_rc.par`,
with all inherited data from `44:58,43:45`. This case used an absolute
warm reference during the run. In the downloadable copy only that
reference has been made relative. The isolated state digest changes
from `a846b146…` to `40fc19d4…`. Replacing the path prefix recovers
identical bytes, and the matrix digest stays `0c5bbc55…`.
The root and ancestor commands above are expensive. They can be
skipped when using the supplied checkpoints.

## Runs

[compare.py](compare.py) resumes one clean single-node checkpoint per
case. It uses `--allow-settings-change` for this planned policy comparison.
It checks input hashes before and after each run. The script requires
zeroed node counters and timing, reads solver CPU from the output state
and checks the trace against every branch's child count and the remaining
frontier. Any returned permutation must agree with the fixed assignments
and score 608,215,054 in the full directed QAP. An optimum-path subtree
must return a witness if completed. On the off-path cases an empty frontier
with no new solution proves that the subtree contains no improvement
on 608,215,055.

```sh
i="$w/inputs"
python3 -IB "$d/compare.py" "$w/live" "$i"/{t60m21.33-16,t60m21.33-14,t60m25.35-22,t60m25.35-1}.state --jobs 2
python3 -IB "$d/compare.py" "$w/major" "$i"/t60m40.34-1.state --jobs 4 --seconds 550
python3 -IB "$d/compare.py" "$w/larger" "$i"/t60m57.1-55.state --jobs 4 --seconds 380
python3 -IB "$d/compare.py" "$w/quick" "$i"/{t60m25.35-22,t60m25.35-1}.state --profile early --jobs 2
python3 -IB "$d/compare.py" "$w/early25" "$i"/{t60m25.30-16,t60m25.30-7}.state --profile early
python3 -IB "$d/compare.py" "$w/short" "$i"/{t60m25.35-22,t60m25.30-16,t60m25.30-7}.state --profile short
python3 -IB "$d/compare.py" "$w/repeat2" "$i"/t60m25.30-16.state --profile short
python3 -IB "$d/compare.py" "$w/repeat3" "$i"/t60m25.30-16.state --profile short --reverse
python3 -IB "$d/report.py" --collect "$w"/{live,major,larger,quick,early25,short,repeat2,repeat3} \
  --archive "$w/traces.zip" > "$w/solves.csv"
python3 -IB "$d/report.py" --data "$w/solves.csv"
python3 -IB "$d/history.py" | diff -u "$d/history.txt" -
```

Use Bash for brace expansion. Omit `--jobs` for serial runs. The CPU
limits are checked between nodes. Omit `--seconds` to allow a long run to
finish. The report excludes a whole comparison from the totals if one
arm retained a frontier. `report.py` with no arguments checks and
summarizes the archived results. Python with assertions enabled is
required for the warm generator and kernel checks.
