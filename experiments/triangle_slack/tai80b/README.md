# tai80b readiness, December 13

**Start with a root and warm-child pilot.** The archive establishes a root bound.
It leaves the cost of the tree unknown. Judge progress by total CPU seconds
including failed probes. Record elapsed time separately.

## What the archive shows

The [November 25 comparison](https://github.com/natebrix/cognac/tree/d9f2a5295277b8f0a3f178af17370919b414fa7a/experiments/bound_lab/tai80b_2d)
and [December 5 tai60b solve](https://github.com/natebrix/cognac/tree/438c4b33a5ffcdcbfccdf422e839f369ca16d97d/infra/phase1/runs/tai60b-261205)
give these historical root bounds before reduced-cost (RC) search. The gap uses
the listed QAPLIB objective as denominator.

| Instance | Verified permutation cost | Root bound | Shortfall | Gap |
|---|---:|---:|---:|---:|
| tai60b | 608,215,054 | 605,315,696.64 | 2,899,357 | 0.477% |
| tai80b | 818,415,043 | 801,397,334.42 | 17,017,709 | 2.079% |

The tai80b shortfall is 5.87 times as large in objective units. The
[138-region comb7 run](../../bound_lab/tai80b_2d/runs/root80/live.txt)
reached its best recorded value at CP iteration 2,290. The trace ends at
2,320 with 10,460.9 CPU seconds on a modified four-thread build. At iteration
500 the 350-region alternative trailed by 1,396,463 and cost about twice
as much per iteration over steps 250–500. These timings are specific to the
historical builds. The permutation check establishes feasibility only.

Run `python3 -I experiments/triangle_slack/tai80b/evidence.py` from the
repository root to check both integer objectives and the archived comparisons.
[tai80b.comb7.txt](tai80b.comb7.txt) is the exact location-side file from
[49873a7d](https://github.com/natebrix/cognac/tree/49873a7d9505596d3b153d7deb3997c77e52c5f5/experiments/bound_lab/tai60b).
Its generator specification is `line:1,top:7,linegap:4:0.03`.

## Proposed pilot

1. At [c81a33ae](https://github.com/natebrix/cognac/blob/c81a33aeabae62a4bbbd1c9d476009307c894547/latest/rcbound.h)
   RC requires at most 60 free assignments. Parent, child and frozen tests
   would first be eligible at depth 20. Extend the 64-bit search masks and
   review arithmetic and policy limits before testing RC at the root. Exercise
   63, 64, 65, 79 and 80 free assignments and repeat the smaller cases.
2. Use comb7, guide-free start 818,415,044, rule 9 through depth 78 and
   `ship.bits = 32`. Save the root state, CP history and peak resident memory.
   Compare the same terminal certificate with and without RC. Record parent
   gains, child exclusions, visits and CPU. A narrow first frontier alone
   cannot establish a cheap proof.
3. Replay a fixed sample of warm children including the published solution
   path, screened siblings and survivors. Count the CPU saved on excluded
   children against the full screening cost. Check surviving descendants
   and measure checkpoint sizes before estimating a whole tree.

## Memory and Spot capacity

The earlier root tests used about 7.3–8 GB per process. At 80 free assignments
the integer certificate and pair costs alone would occupy 625 MiB, up from
198 MiB at 60. Measure warm children too. Size slots to the smallest host in
each group with room for inherited states, the coordinator and the OS.

With all [500 Standard Spot vCPUs](../../../infra/phase1/README.md) free in
`eu-north-1`, seven 64-vCPU workers use 448 and eight require 512. For
illustration, 32 solver slots per 512-GiB `r7a.16xlarge` would give 224
worker slots on seven hosts, pending measured memory and actual capacity.
A separate on-demand coordinator has its own quota and memory constraints.
