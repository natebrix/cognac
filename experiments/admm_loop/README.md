# ADMM inner loop

[Results and interpretation](RESULTS.md) cover the four root profiles, a
pair of nug30 proofs and an exploratory change to the CP filter degree.
The [warm-node follow-up](adaptive/) compares two switching schedules,
time to certified targets and child screening on tai50b and tai60b.
The [early RC study](early_rc/) compares live proof attempts at CP
iterations 10 and 50 with exit RC and with the frozen input certificate.
The [large-node follow-up](early_rc/large/) checks the frozen search
on warm tai60b children retained by the production RC screen.
The [production validation](early_rc/validation/) tests a single search
at frozen exit on further tai60b frontiers and four full tai25b solves.

The production change in `a454765f` computes the two residual norms at each
regular convergence check (including the final iteration) and at verbose
extra checks. All iterates, certificates and stopping rules remain in place.
The [Mac comparison](../nug30_record/next/) measured a 2.7–2.8% reduction in
CPU at fixed sibling order. The optimized CP projection is now also the
solver default. The storage changes remain experimental.

## Reproduce the experiment

From the repository root with the usual DNN build environment, run

```sh
python3 -I experiments/admm_loop/check_projection.py
python3 -I experiments/admm_loop/run.py nug30 tai50b sko42 tai60b \
  --variants prod project storage both --out /tmp/admm.csv
```

For a short paired run, use `nug30 --variants prod project project prod`
and choose a fresh output file. The runner builds `latest/` from HEAD, fixes
BLAS to one thread, and writes two rows per invocation. The labels retain
their meaning from [the original profiles](RESULTS.md). The `prod` control
uses the historical projection and `project` uses the new solver default.

| Name | Build with [profiling counters](profile.patch) |
|---|---|
| prod | Original CP projection |
| project | [Optimized CP projection](projection.patch) |
| storage | Original CP projection plus [workspace, basis and forward transform changes](storage.patch) |
| both | Optimized CP projection plus the storage changes |

All four builds include the residual norm optimization. On a revision with
the optimized projection, the runner reverses `projection.patch` in a
temporary archive to reconstruct the control. It then applies the patch
only to `project` and `both`. The [direct check](check_projection.py)
uses the working copy of `latest/dnncut.C` and builds the other version
in a temporary directory. Both scripts stop if neither patch direction
applies. Neither modifies the checkout.

Each [probe](probe.C) starts at a QAPLIB root, runs plain ADMM, then passes
both Y and Z into CP. The control and variants must hit both iteration limits,
separate cuts, retain active multipliers and produce an RC certificate. The
driver checks bounds at 17 significant digits, iteration and projection
counts, and byte hashes of Y, Z, the serialized outgoing pool and RC matrix.
It also compares the plain primal value and the integer RC offset. These
comparisons are within a run on the same hardware and BLAS.

| Instance | Plain + CP iterations | Region side | Sweeps per iteration | Separation period |
|---|---:|---|---:|---:|
| nug30 | 140 + 120 | B, 5 by 6 grid | 3 | 50 |
| sko42 | 70 + 60 | B, 6 by 7 grid | 3 | 30 |
| tai50b | 50 + 40 | A, recipe regions | 1 | 20 |
| tai60b | 35 + 25 | A, recipe regions | 1 | 20 |

These are short, fixed-work profiles. The cutoffs, separation periods and
budgets are explicit in [run.py](run.py). For example, tai50b uses one
sweep here and two in the cloud RC recipe. Early stopping on a weak bound
is off. The small budgets emphasize cold starts and the first eigenbasis.
The complete nug30 proof uses the actual R5 recipe and is a separate test.

## What a cut iteration consumes

Each sweep alternates the box and structural-zero projection P with an H
pass over the cut multipliers. With three sweeps the sequence is
`P H P H P H P`. H needs only the regional sums of entries of the preceding
projection. After the last P, ADMM needs the projected matrix Y. Only cut
separation and verbose diagnostics consume the last regional sums.

The optimized projector clips contributing entries directly into the sums
during the first three projections in the original accumulation order. Blocks
outside every region can be skipped. The existing B-side code already
avoided storing the full intermediate Y. Here it also avoids the scratch row
of projected entries. The A-side path saves the intermediate matrix writes
and reads. With eliminations, the intermediate projections retain the original
masked path. The last projection always produces Y, including on separation
iterations. Certificates and pool export still use the same multipliers.

[The direct comparison](check_projection.C) drives both implementations on
the same input through 864 projections. It covers both sides, overlapping
regions, one and three sweeps, masks, diagnostic output, changes in beta,
extrapolation and cut separation. It compares the projected matrix,
multipliers, cut keys, required moments and certificate terms. Timers are
cleared for comparing the verbose trace.

## Memory and the eigen step

With `tight_lam > 0` the solver tracks the top eigenvector and never reads
the previous dense W for a Weyl estimate. The storage prototype omits that
array and allocates the double-precision LAPACK workspace on the first
double projection, including any refinement. At K = (m − 1)² + 1 this saves
8(3K² + 6K + 1) bytes until a double solve. It also swaps basis and warm
state buffers in place of copying them, combines two Householder loops
and gathers contiguous runs of kept entries. The storage timings cover
the bundle, so they cannot isolate a single change.

## Reading the counters

All times are CPU seconds. The two `cpu` rows give the total cost of the two
phases, including setup and exit work. `yz` excludes `project`. The P steps
(`pstep`, including rebuilding group sums) and halfspace passes (`hpass`)
are inside `project`. The difference includes separation. `certify` covers
the main loop's certificate work. The exit RC certificate has its own
`rc_cpu` counter.

The spectral counters are nested. `eig` includes the refreshes and subspace
iterations. `filter` includes the Chebyshev filter, QR and Rayleigh–Ritz
on successful subspace steps. `multiply` counts the W times basis products
in both filtering and Rayleigh–Ritz. `syrk` covers the rank update and
`mirror` covers its final addition and symmetric fill. Summing overlapping
columns would count work twice.
