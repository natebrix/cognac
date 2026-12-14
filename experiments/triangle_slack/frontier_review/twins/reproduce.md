# Reproducing the 56-free comparison

Use Bash on little-endian Linux, GCC with C++17, Python 3.11 or later,
NumPy and SciPy. Run from the repository root. Keep the two versions
of `rcbound.h` separate. The solver that produces the observations is
the [original percentage build](https://github.com/natebrix/cognac/tree/ed22e872).
Only the offline searches use the
[frontier build](https://github.com/natebrix/cognac/tree/40133b4d).
No persistent cache or second-branch code runs in the solver.

## Check the recorded searches

```sh
set -eo pipefail
d=experiments/triangle_slack/frontier_review/twins
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -IB "$d/summary.py" | diff -u "$d/summary.txt" -
```

## Rebuild the two executables

Fetch the second revision if it is absent from the checkout. Use the
usual DNN BLAS and LAPACK build options for your machine. The measured
runs used SciPy OpenBLAS, `-march=native` and `-ffp-contract=off`.
Floating point differences can change when a probe succeeds.

```sh
git fetch origin research/rc-frontier
w=$(mktemp -d)
mkdir "$w/source" "$w/other"
git archive ed22e872 latest | tar -x -C "$w/source"
git archive 40133b4d latest | tar -x -C "$w/other"
patch -d "$w/source/latest" -p1 <"$d/capture.patch"
make -C "$w/source/latest" -j2 bnb
c="$w/other/latest"
g++ -std=gnu++17 -O3 -march=native -ffp-contract=off -I"$c" \
    "$d/probe.cpp" "$c/rcbound.C" -o "$w/probe"
```

## Capture the actual production probes

The four inputs are row 22 assignments 31 and 48 from the A24 and
B24 parents. Every assignment survived both policies in the
[percentage comparison](../../selective/threshold/). The first method
uses the optional archive of portable checkpoints.

```sh
unzip -q tai60b-56-free-twins.zip -d "$w/inputs"
manifest="$PWD/$d/inputs.sha256"
(cd "$w/inputs" && sha256sum -c "$manifest")
python3 -IB "$d/capture.py" "$w/inputs" "$w/cases" "$w/source/latest/bnbdrv" --prepared --jobs 4
```

Alternatively, reproduce the [parent phase](../../selective/threshold/reproduce.md)
with the original uninstrumented solver at `ed22e872`. Set `PARENTS`
to that study's work directory and use this command in place of the
three commands and capture above.

```sh
python3 -IB "$d/capture.py" "$PARENTS" "$w/cases" "$w/source/latest/bnbdrv" --jobs 4
```

Each solver needs about 2.1 GiB of memory here. Reduce `--jobs` on
smaller machines. The dump adds a binary write following each existing
certificate pack and changes no decision. Step 0 denotes the exit
certificate. Only A24 at column 31 reaches it. Compare the four node
records, numerical diagnostics and RC visit counts with the original
uninstrumented traces before pricing any saved work.

## Run the searches

```sh
for step in 100 250 500 750 0; do
    python3 -IB "$d/replay.py" "$w/cases" "$w/probe" --steps "$step" >"$w/cases/replay$step.csv"
done
python3 -IB "$d/collect.py" "$w/cases" >"$w/probes.csv"
python3 -IB "$d/summary.py" "$w/probes.csv"
```

`replay.py` independently reconstructs the reduced objectives from the
QAPLIB instance. It recomputes the nested LAP values with SciPy, adding
the objective change directly to the outer cost matrix before dual
reduction. Both initial integer bounds must agree with the frontier
implementation. Only the source certificate is read by the transfer.
The target file supplies the reduced problem, available from its fixed
assignments alone.

## Arithmetic stress test

`chain.cpp` exercises a separate boundary of the frontier API. It
uses large synthetic values, 1,300 successive transfers and a very low
initial target for the staged search. On the original revision the
undefined-behavior sanitizer diagnoses signed overflow in `budget`.
The [small patch](stages.patch) computes the difference in 128 bits
and maps all negative budgets to the same infeasible value. The
positive endpoint at the goal is already range checked. Test on the
temporary copy only, after the experiments above.

```sh
check_chain() {
    g++ -O1 -g -std=gnu++17 -fsanitize=undefined -fno-sanitize-recover=undefined \
      -I"$c" "$d/chain.cpp" "$c/rcbound.C" -o "$w/chain" || return
    "$w/chain"
}
if check_chain 2>"$w/sanitizer.log"; then exit 1; fi
grep 'signed integer overflow' "$w/sanitizer.log"
patch -d "$w/other" -p1 <"$d/stages.patch"
check_chain
```

## Recheck the visit boundary on the shipping search

The independently compiled control calls the original `direct`
routine on the same four step-500 snapshots. Each cap starts from
scratch. Timings cover only the walk, excluding setup, packing and CP.

```sh
g++ -std=gnu++17 -O3 -march=native -ffp-contract=off -DREPLAY_CURRENT \
    -Ilatest "$d/probe.cpp" latest/rcbound.C -o "$w/direct"
echo 'src,col,cap,outcome,visits,cpu_s' >"$w/direct.csv"
for src in a24 b24; do
    for col in 31 48; do
        "$w/direct" "$w/cases/$src/$col/500.bin" | sed "s/^/$src,$col,/" >>"$w/direct.csv"
    done
done
python3 -IB "$d/summary.py" "$w/probes.csv" --direct "$w/direct.csv"
```
