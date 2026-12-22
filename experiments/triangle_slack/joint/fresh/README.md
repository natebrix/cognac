# Twenty early CP certificates from 18 saved warm states

These are fresh outputs of the production CP exit packer in
[b34b6235](https://github.com/natebrix/cognac/tree/b34b6235), including its
margin, integer offset and scale 256. They exercise earlier iterates than
the handover caches. The histories overlap prior experiments and some
nodes would already close at a frozen probe. Treat these as kernel tests.

[Metadata](meta.csv) identifies every input snapshot and packed output by
SHA-256. We used step 10 for all five adaptive pilot children plus step
50 for both 25-free cases, step 10 for the 11 saved siblings in the m22
and m23 groups, and step 10 for A33 and B39. The last two are 57-free
diagnostics outside the default live-probe size limit. All used the
[adaptive study's settings and cutoffs](../../../admm_loop/adaptive/nodes.h).
The [exporter](fresh.C) ran each CP endpoint separately from the saved
state and called the unmodified direct search with 100,000 visits.
Twelve searches excluded the node, four returned an exact minimum and
four reached the limit. A blank reference means the QAPLIB permutation
disagrees with at least one fix. The reported best CP bound may come
from an earlier iterate than the exported certificate.

## Reproduce

Run from the repository root on little-endian Linux with Python 3.11+,
NumPy and a single-threaded BLAS. Use a fresh output directory. The
input files are local research snapshots. To regenerate them, follow the
[early RC instructions](../../../admm_loop/early_rc/README.md) for
`pairs.py` and [adaptive capture instructions](../../../admm_loop/adaptive/capture.py)
for A33 and B39. Set `pairs` to the output of `pairs.py`, `a33` and
`b39` to the paths of the two captured files. Hash mismatches stop
the experiment. Compiler and BLAS differences can change iterates.
The recorded run used GCC 14.2 and the LP64 OpenBLAS bundled with SciPy
1.17.0, with the makefile's SciPy symbol prefix and OpenBLAS flags.

```sh
set -eo pipefail
d="$PWD/experiments/triangle_slack/joint/fresh"
w=$(mktemp -d)
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
git archive b34b6235 latest | tar -xf - -C "$w"
lib=$(python3 -Ic 'import scipy,pathlib; print(next((pathlib.Path(scipy.__file__).parents[1] / "scipy.libs").glob("libscipy_openblas-*.so")))')
make -C "$w/latest" -f makefile -f "$d/fresh.mk" FRESH="$d" OUT="$w" "$w/fresh" \
  DNN_LAPACK_DEFS="-DDNN_BLAS_PREFIX=scipy_ -DDNN_OPENBLAS" \
  DNN_LAPACK="$lib -Wl,-rpath,$(dirname "$lib")"
python3 -IB "$d/capture.py" "$w/fresh" "$w" "$pairs" "$pairs/new" "$a33" "$b39"
diff -u "$d/meta.csv" "$w/meta.csv"
python3 -IB "$d/check.py" "$w"
```

Each `key.bin` stores three signed 64-bit integers (m, offset, scale),
then three doubles (poly, shift, cutoff), the three reduced QAP matrices
A, B and C as row-major doubles, and the dense row-major certificate
as signed 64-bit integers of dimension `1+m*m`. The arrays have no
padding. The linear cost C uses the original A-row to B-column convention.
[The checker](check.py) matches all 20 digests and tests 165 completions,
including all five reference cases. It compares the reduced objective
with the full directed integer QAP and checks the certificate inequality
at each completion. Sampling alone cannot prove the inequality for
every permutation.
