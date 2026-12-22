# ADMM measurements, December 12, 2026

**Keep the production norm change. Test the projection on the record Mac.
For Taillard, compare spectral work at the same certified target.**

All the measurements below used a Linux AMD EPYC 9V74, GCC 14.2 and
single-threaded OpenBLAS. The host also ran tests during the experiments.
Each cell represents one run. Load varied, even in the unchanged plain
phase, so absolute times and total speedups need replication. See the
[protocol and commands](README.md) for the settings and counters.

## Complete nug30 proofs

The [R5 driver](../nug30_record/next/) ran `both project --jobs 3` with
UB 6124 on `a454765f`. Both include selective norms and depth-two ordering.
Only the second adds the experimental projection.

| Build | Plain CPU s | Cut CPU s | Total CPU s | Wall s |
|---|---:|---:|---:|---:|
| R5 both | 552.52 | 185.97 | 754.29 | 406.19 |
| R5 project | 534.06 | 167.47 | 717.36 | 412.46 |

Both proved 6124 with empty frontiers and passed the tree check.
Matching by assignments gave the same 573 nodes, outcomes, 36 branching
lines and per-node iteration counts (21,581 plain and 5,841 CP).
The 32 differing printed plain bounds were all DNN-fathomed leaves where
the child and parent ran on different workers in just one run. This changes
whether the warm state travels at `ship.bits = 32`. The largest difference
was 0.0295. All 49 printed CP bounds agreed.

[45 of 49 cut calls](nug30-cuts.csv) used less CPU. The paired traces
round each time to hundredths of a second. The totals above come from
the solver's aggregate counters. Cut CPU fell 9.9%, while the unchanged
plain phase also fell 3.3%. Dividing the two ratios gives a rough 6.8%
cut saving, about 1.7% of the proof at the control's cut share. The whole
run used 4.9% less CPU and took 1.5% longer on the wall. A balanced
`both project project both` run on an idle laptop would be more informative.

## Root profiles

All four builds matched at fixed work on every root, including the Y and Z
hashes, lower bounds, exported pool, RC matrix and offset. These are
[fractions of the plain and cut CPU combined](pilot.csv). Filter plus
Rayleigh–Ritz is inside the eigen step, and W times basis is inside that
subspace work.

| Root | Eigen step | Filter + RR | W times basis | CP projection |
|---|---:|---:|---:|---:|
| nug30 | 68.6% | 59.0% | 34.3% | 8.1% |
| tai50b | 69.1% | 58.6% | 48.2% | 2.6% |
| sko42 | 75.0% | 65.6% | 47.7% | 4.5% |
| tai60b | 69.7% | 53.8% | 46.8% | 2.6% |

The P projections dominate the cut hook. The H passes together took
under 0.03 CPU seconds per control root. Below, the first pair of times
is for the whole hook, including separation. All times are CPU seconds.

| Root | Projection CPU, prod → project | Reduction | CP phase CPU, prod → project | All CPU, prod / project / storage / both |
|---|---:|---:|---:|---:|
| nug30 | 0.891 → 0.451 | 49.4% | 6.39 → 6.12 | 10.99 / 10.63 / 10.94 / 10.23 |
| tai50b | 1.106 → 0.654 | 40.9% | 23.04 → 21.88 | 41.90 / 38.24 / 37.72 / 37.24 |
| sko42 | 1.342 → 1.020 | 24.0% | 19.11 → 18.20 | 29.97 / 29.12 / 30.18 / 30.06 |
| tai60b | 1.573 → 0.989 | 37.1% | 32.55 → 32.71 | 60.46 / 58.67 / 58.17 / 55.24 |

The large change in projection time survived on both region sides.
The complete tai60b cut phase was slightly slower. Even halving a
2.6% component would save only 1.3% of overall CPU at that root.

The storage experiment has a clearer memory result than speed result.
On tai60b the highest observed Linux `VmHWM` was about 2,400 MiB for
production and 1,925 MiB for storage. The corresponding pair with the
projection enabled was 2,400 and 1,925 MiB. These are process readings
sampled every half second, including the incoming and outgoing states.
The two deferred or omitted arrays alone account for 278 MiB. A double
projection can still trigger allocation of the larger workspace.

## A separate change to the filter

One way to reduce W times basis work is to drop one Chebyshev product
in the cut phase. Degree three normally uses three filter products and
one Rayleigh–Ritz product per successful subspace step. Degree two uses
two and one. That changes the approximate eigenspace and the subsequent
ADMM trajectory. This experiment stays separate from the equality tests.

In [these paired probes](degree.csv) the starting plain Y and Z hashes
matched within each pair. The last column is the ratio of the two
improvements over the common plain lower bound, (LB₂ − LB₀)/(LB₃ − LB₀).

| Instance | CP iters | Degree 3 LB | Degree 2 LB | Gain retained |
|---|---:|---:|---:|---:|
| nug30 | 120 | 5,962.31 | 5,961.17 | 98.9% |
| tai50b | 40 | 355,973,227 | 353,949,199 | 98.3% |
| sko42 | 60 | 15,033.27 | 14,999.29 | 98.9% |
| tai60b | 25 | 419,213,883 | 415,139,906 | 97.5% |

Degree two used less CPU in all four short probes and finished with
weaker bounds. The degree-three controls for the larger instances ran
earlier on the shared host. A 4.07 million lower bound difference on
tai60b could easily cost more downstream than the saved products.
Next, replay identical difficult children with inherited cut pools to
measure CPU to a common cutoff, counting failures to reach it. Compare
the surviving children after RC screening too.

To repeat the degree comparison, use separate output files so the driver
checks equality only across variants running the same polynomial.

```sh
for d in 3 2; do
  python3 -I experiments/admm_loop/run.py nug30 tai50b sko42 tai60b \
    --variants prod --cut-degree "$d" --out "/tmp/admm-degree-$d.csv"
done
```
