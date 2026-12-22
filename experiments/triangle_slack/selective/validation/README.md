# Production kernel against saved CP certificates

The public production API reproduces all **649** calls from the
[fixed-line study](../../joint/). We matched outcomes, integer bounds
or exact values, visits and leaves for 34 parent calls, 600 ordinary
screens and all 15 retries. All three reference paths returned the
correct objective on both parent policies. The driver checks every
witness in the original directed QAP, including the forced assignment.

[Summary](summary.txt) · [Per-call counters and witnesses](calls.csv)

The four policies leave **13, 4, 10 and 2** children unresolved,
respectively. On the ten children left by the split parent search, a
second pass excludes eight. The two survivors are tai60b `31:10` and
`47:10` below `h60m40.34-16`.

## What is measured

[panel.cpp](panel.cpp) links the normal `rcbound.C` and calls
`RCBound::init` once per original dense certificate. Both `improve` and
`improve_split` get five million visits. To audit every historical line
we call `screen` on each cell with 20,000 visits, including parents
already proved. If at most ten cells and at most one quarter of the
line hit the limit, we call `retry` on just those cells, with 500,000
fresh visits each. Closed and solved first-pass cells stay untouched.

[report.py](report.py) charges each policy only for its chosen parent
search and the screens needed after its unfinished parents. The last
column adds the common certificate initialization cost once per case.
Timers measure process CPU in seconds from one local run. These totals
exclude data preparation, CP, branch selection and surviving descendants.
The same initial incumbent, branching lines and scale-256 certificates
with the archived one-unit reserve keep the comparison with the original
simulation exact. The dynamic tree may choose other lines or reach
different certificates. This is a kernel regression test.

## Reproduction

Use Linux on a little-endian machine, GCC with C++17 and Python 3.11+
with NumPy. From the checkout root, check the archived results with

```sh
d=experiments/triangle_slack/selective/validation
python3 -IB "$d/report.py" | diff -u "$d/summary.txt" -
```

A full rerun requires the 17 [original dense inputs](../../stage_trials/dense.sha256),
logs and pools. Set `WARM` and `HELD` to the data directories from
the [warm](../../warm/README.md#reproduction) and [held-out](../../heldout/method.md#commands)
experiments. The input hashes are mandatory for this exact comparison.
Recollection with different floating-point settings can change them.

```sh
w=$(mktemp -d)
g++ -std=c++17 -O3 -march=native -Ilatest "$d/panel.cpp" latest/rcbound.C -o "$w/panel"
OPENBLAS_NUM_THREADS=1 python3 -IB "$d/run.py" "$w/panel" "$WARM" "$HELD" > "$w/calls.csv"
python3 -IB "$d/report.py" "$w/calls.csv"
```

`original` is the historical zero-based row or column. The cell and
permutation fields use local zero-based A-to-B coordinates. For parents
`value` contains the returned bound, including completed stages on a
miss. For children it records the optimum only when solved. The common
setup time is stored on the staged row of each input.
