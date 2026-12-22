# Initialization cost of the packed RC certificate

**Streaming with compact pairs reduced the incremental heap peak by
121 MiB on each real 57-free certificate and 469 MiB on the synthetic
80-free case.** The median CPU saving was about a third of a second
per initialization on this host. The experiment covers a single RC
operation. A comparison of total solve CPU would require timing the
entire solver.

| Input | Baseline CPU s | Stream CPU s | CPU change | Baseline heap MiB | Stream heap MiB |
|---|---:|---:|---:|---:|---:|
| tai60b A33 | 0.729 | 0.384 | −47.3% | 164.10 | 43.30 |
| tai60b B39 | 0.797 | 0.473 | −40.7% | 164.10 | 43.30 |
| Synthetic 80 | 0.891 | 0.537 | −39.7% | 629.20 | 160.45 |

The 80-free median speedup was **1.66×**. Individual baseline times
ranged from 0.75 to 1.89 seconds. The observed heap reduction was
stable across repeats. The 629.20 MiB measurement includes scratch
space above the 625.10 MiB of the two large arrays. Dividing a
worker host's memory by the smaller RC peak alone would substantially
overstate how many concurrent solves it can run.

## Scope

The [frontier benchmark](https://github.com/natebrix/cognac/blob/40133b4d0f933fc4f08a71b7a09f6787cba2d358/experiments/triangle_slack/frontier/mem_and_modes_bench.C)
computes the legacy byte count analytically. Its two timed paths
both use compact pairs. To isolate each change we measured three
paths, including the existing solver, on identical inputs.

| Path | Solver revision | Residual | Pair storage |
|---|---|---|---|
| baseline | `ed22e872` | dense | signed 64-bit |
| compact | `40133b4d` | dense | saturated unsigned 32-bit |
| stream | `40133b4d` | one row at a time | saturated unsigned 32-bit |

A33 and B39 are [tai60b CP certificates](../../joint/fresh/) at step
ten, each with 57 free assignments. The original capture retained
integer ticks at scale 256. For both packing paths we supply the exact
dyadic values ticks / 256 with a zero dual argument to recreate the
same residual. The 80-free case uses the synthetic generator from
the frontier benchmark. None of these measurements includes ADMM,
forming the floating certificate, validating its spectral margin, or
searching descendants.

We use GCC 14.2, Linux x86-64 and an AMD EPYC 9V74. Each measurement
runs in its own process, one process at a time. Three repetitions rotate
execution order. The [summary](summary.txt) reports median process CPU for packing and
initialization. Other jobs shared the host. The [raw timings](timings.csv)
show run-to-run variation. The incremental peak tracks live C++ heap
allocations above the already loaded floating input arrays. The last
column measures the largest process RSS through initialization across
repeats, including those arrays. An actual solver worker also holds
its DNN, CP and warm-start storage.

## Validation

After timing, compare GL loss, one direct search with 100,000 visits,
and three forced searches with 20,000 visits per assignment. The
[driver](run.py) checks status, value, cumulative visits and leaves,
and any witness permutation across all paths. The forced searches use
the first, middle and last columns of the recorded branching row,
or row zero for the synthetic case. The four calls on each 57-free certificate
hit their visit limits. The 80-free direct search returned the same
value and witness on each path. These checks cannot establish general
arithmetic correctness.

## Reproduction

Use Python 3.11 or later. From the repository root, check the archived
measurements with

```sh
d=experiments/triangle_slack/frontier_review/packing
python3 -IB "$d/summarize.py" | diff -u "$d/summary.txt" -
```

To time new runs, fetch the pinned frontier revision if absent.
Set `FRESH` to the directory containing `a33-1-33-10.bin` and
`b39-1-39-10.bin` from the [CP replay](../../joint/fresh/).
The driver verifies both SHA-256 digests and compiles the two sets
of archived solver sources in a temporary directory. Linux and GCC
with C++17 are required for this harness.

```sh
git fetch origin research/rc-frontier
(ulimit -v 1400000
 python3 -IB "$d/run.py" "$FRESH" > /tmp/rc-timings.csv)
python3 -IB "$d/summarize.py" /tmp/rc-timings.csv
```
