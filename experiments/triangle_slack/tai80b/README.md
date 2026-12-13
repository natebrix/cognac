# tai80b reduced-cost pilot, December 13

**Cognac can now run the two-level search at the root of tai80b.**
Both builds kept the same 80 children in the short root check. With 79
assignments free, the parent search raised the lower bound by 3.95
million on the published solution path. No child was excluded. A longer
run is needed to measure pruning near convergence.

## Setting the size limit

[The implementation](https://github.com/natebrix/cognac/commit/d2d1a2004ba32bb0c525348306fbc317abab02b2)
checks the number of unassigned pairs at the current node. In a policy that
already sets the desired visit budgets, use the following keys in
`[settings]` or in a named `[dnn]` section.

```ini
cut.rc_max_free = 80
cut.rc_probe_max = 80
```

The first limit applies to all RC searches. At its default of 60, tai80b
first becomes eligible at depth 20. The second sets an additional limit
on live CP checks (default 30). Both have range 0 through 80. Setting
the first to zero turns off all RC. Setting only the second to zero
turns off live checks. Frozen and live probes require inherited data, so
only parent search and child screening are eligible at a cold root.
[RUNNING.md](../../../RUNNING.md) describes all budgets and conditions.

We dispatch once per search. Up to 64 assignments use one 64-bit mask
per set. The wider path uses both halves of an unsigned 128-bit mask for
the first set bit and population count. The latter also indexes the
recursion scratch array. The objective and all costs still use signed
64-bit integers. At 80 free assignments the worst-case absolute sum
before division by four is 25,924,000,000,000,000. The final integer
fits exactly in a double. Compile-time checks protect both properties.

The [kernel tests](../../../tests/rcbound_test.C) leave six possible
permutations on three movable indices at 60, 61, 63, 64, 65, 79 and 80
free assignments. They exercise exact and interrupted proofs, directed
pair costs, forced pairs, and recovery of a three-cycle as the optimum.
In particular, the 65 case branches across bits 0, 63 and 64.
[Integration tests](../../../tests/rcbound_integration.py) check the
global cap, block overrides and an independently lower live cap.

## Short root and warm-child checks

One solver process per node with one OpenBLAS thread on Linux. No guide.
The upper bound was 818,415,044. [Records](short.json) contain node,
DNN and RC traces, total solver CPU, process timings and peak resident
memory, and SHA-256 digests of the ordered frontier and warm start.
The solver CPU includes all RC attempts. Process CPU includes startup
and checkpoint I/O. Other jobs shared the machine.

| Node | Solver CPU s | RC CPU s | Peak GiB | Children kept |
|---|---:|---:|---:|---:|
| Root, original 60 limit | 358.87 | 0 | 7.73 | 80 |
| Root, 80 limit | 373.96 | 8.35 | 8.03 | 80 |
| Warm child, 79 free | 612.09 | 17.98 | 8.83 | 79 |

The control used [fc0c8de2](https://github.com/natebrix/cognac/tree/fc0c8de2b1e8e166ff7e644296f02ca08ef7743a)
with its built-in 60 limit and `cut.rc_probe_max = 60`. The new runs used
`d2d1a200` with both limits at 80. All other policy choices matched.
We shortened the first solve with a 60-step give-up and a small
gap-ratio threshold, and capped CP at 12 steps. The short policy uses the
10/50 probe schedule to fit one live check before the cap. It allows
25,000 parent visits, 1,000 per child, and 5,000 each for frozen and live
checks. On both roots CP reached 539,704,392.85, below even the QPB value
of 610,181,274.16. The 80-free certificate was accepted. Both the parent
and all child searches hit their limits without reaching a leaf. Both
arms chose column 49 and produced identical child records, cut pools,
FW starts and 218,555,764-byte DNN tokens. The first solve varied by
9.68 CPU seconds before either arm could do any RC work.

**A stronger lower bound at 79 free assignments.** The published
permutation selected `75:49` (indices start at zero). All 235 inherited
cuts survived. The frozen and step-10 probes each used 5,000 visits
without a proof, costing 5.75 and 5.72 CPU seconds. At step 12 the CP
history ended at 649,396,932.47. The parent search started there and
completed 78 stages, reaching **653,346,933** before its 25,000 visits
ran out. The first stage targeted 649,496,933. Each of the next 77
successful stages added 50,000. No leaf was evaluated.

The exit certificate, parent search and screens together cost another
6.51 CPU seconds. Column 25 retained all 79 children, including the
reference continuation `23:25`. Total RC time was 2.94% of node CPU.
The increase of 3.95 million is measured against the pre-RC bound at
the same node. We have no paired CPU control for this child. The
remaining gap of 165,068,110 and the short CP budget leave open the
question of how well RC will work near convergence.

## Run the full pilot on a Mac

From the repository root on `research/triangle-slack`, with the laptop
plugged in and the lid open, run

```sh
caffeinate -i bash experiments/triangle_slack/tai80b/run-full.sh
```

The launcher builds Cognac and uses the normal `latest/bnbdrv` in the
checkout. It runs the two roots, then the eligible warm children in
sequence. Allow hours per node. It checks the solver and input hashes
before each node, so avoid rebuilding the solver during the pilot.
Every run gets a fresh folder under `~/Downloads` for output data only.
The script prints its location and updates `results.zip` after each
completed node. Keep the large warm states locally for later replays.
There is no cloud launch or automatic upload.

## Reproducing the short pilot

Run each command from the repository root. Each invocation processes one
node and exits. Use a fresh output folder for each policy and the same
solver and options throughout a root and its descendants. The script
removes inherited diagnostic and experiment flags. The published
permutation only selects the saved child after branching.

```sh
make solver
pilot=experiments/triangle_slack/tai80b/pilot.py
out=$(mktemp -d)
python3 -I "$pilot" "$out/base" root --control
python3 -I "$pilot" "$out/wide" root
python3 -I "$pilot" "$out/wide" path
```

`--control` on the current build selects the 60 limit. Its settings
hash differs from the older control. The original root records above
have final bounds only. [867bef34](https://github.com/natebrix/cognac/commit/867bef34a375d0bc4bb063b6fd3dc1468173cb4a)
also records the requested CP history at roots where the stall,
give-up and handover rules are all off.

The separately distributed `tai80b-short-root.zip` contains the new
short root's checkpoint with relative warm data. Its SHA-256 is
`d04c0eff86a10ed001b4b6517c6699d8bda491becc1e7051f2bbf2f8f2c0f3c9`.
After extraction the `tai80b-short` directory can replace `"$out/wide"`
in the path command above. Use a fresh root for the long experiment.

## Next experiment

The [full pilot policy](pilot.par) uses comb7, a guide-free start,
rule 9 through depth 78, 32-bit warm shipping, a 3,000-step CP ceiling,
five million parent visits and 20,000 per child. It keeps the 100,000
frozen and 200,000 live budgets from tai60b-live. The root has no CP
give-up threshold. Allow hours per node.

```sh
python3 -I "$pilot" "$out/long-base" root --full --control
python3 -I "$pilot" "$out/long" root --full
python3 -I "$pilot" "$out/long" path --full
python3 -I "$pilot" "$out/long" sibling --full
```

Compare the two root bounds at the same CP exit, check the branch
choice and tally the exclusions. The sibling command picks the first
surviving off-path child in checkpoint order. Use the control frontier
to study any excluded children. Count CPU spent on all failed checks and
on survivors before estimating the cost of a larger solve.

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
repository root to check both integer objectives, the archived comparisons
and the short run's frontier hashes and stage arithmetic.
[tai80b.comb7.txt](tai80b.comb7.txt) is the exact location-side file from
[49873a7d](https://github.com/natebrix/cognac/tree/49873a7d9505596d3b153d7deb3997c77e52c5f5/experiments/bound_lab/tai60b).
Its generator specification is `line:1,top:7,linegap:4:0.03`.

## Memory and Spot capacity

The 80-free certificate and pair costs occupy 625 MiB, up from 198 MiB
at 60. These allocations need not coincide with the DNN memory peak.
At the warm child's observed peak, 64 concurrent processes would require
about 565 GiB. A worker can also retain several parent states. Start
with 32 processes on 512 GiB and measure longer runs before increasing
concurrency. Leave room for inherited states, the coordinator and the OS.

With all [500 Standard Spot vCPUs](../../../infra/phase1/README.md) free in
`eu-north-1`, seven 64-vCPU workers use 448 and eight require 512. For
illustration, 32 solver slots per 512-GiB `r7a.16xlarge` would give 224
worker slots on seven hosts, pending measured memory and actual capacity.
A separate on-demand coordinator has its own quota and memory constraints.
