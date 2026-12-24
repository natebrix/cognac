# tai80b reduced-cost experiments

## Count rows and the cost to finish, December 24

The [second-level survey](../../../infra/phase1/runs/tai80b-hyper-depth2/depth2.txt)
puts depth two at 3,873 CPU hours and its output at 60,397 depth-three
nodes (sampling SE 6,410). The earlier recipe gave 6,277 hours and
142,912 nodes. The [tail survey](tail.md) measures what it costs to
finish a depth-three subtree, including all the work below it, and
compares the forecast with one week on the current fleet.

## Branching studies, December 20–21

The [NBEST comparison](choices/panel.md) on three high-gap parents
estimated 2.80% more CPU through depth three with paid DNN selection
and 5.47% less with wider QPB alone. Sampling uncertainty exceeds both
effects. Rows 9 and 11 often led back to the same expensive assignments.

The [row comparison](choices/rows.md) favored the original row 75 at
both `6:36` and `6:20`. Row 11 generated fewer children, but the
estimated CPU through depth three rose 26% and 62% respectively.
Nearly all of the extra cost came from cutting planes. The
[warm-start controls](choices/inheritance/) examine initialization
and cheap predictors of difficult children.

The [depth-2 run](../../../infra/phase1/runs/tai80b-depth2/depth2.txt)
finished with all 270 warm draws and 433 previously known decisions.
The estimate for the level is 6,277 CPU hours and 142,912 generated
children. The [branching experiments](choices/README.md) compare
exponential QPB scoring, sampled warm DNN probes and the effect of
changing the order of two fixes. The solver and its production recipe are unchanged.

## Depth 2, December 19–20

The 04:54 UTC snapshot of `tai80b-frontier` had finished the root and
all 80 children. All 360 grandchildren in the merged traces had closed.
They came from only 11 of the 70 branching parents. None came from the
22 parents with a gap above ten million. The next question is how many
of the 5,457 grandchildren generate depth-3 nodes, especially there.

The original launch followed the scheduled shutdown of the source fleet.
The commands below document that run. For analysis use the archived records.

```bash
aws sso login &&
infra/phase1/start.sh --spec infra/phase1/specs/tai80b-depth2.spec
```

The [spec](../../../infra/phase1/specs/tai80b-depth2.spec) keeps the
same recipe, cutoff 818415044 and no guide. Six Spot workers use 288
vCPUs and 144 solver slots. The on-demand coordinator adds two slots.
The ten-hour limit includes setup. The launcher checks the source fleet
and its desired capacity because the ledger can still say running after
a timeout. Leave the source untouched during initialization.

The [sampler](../../../coord/level.py) counts all merged depth-2 results
exactly. It reconciles each parent's generated children with these records
and every unmerged input, including outstanding leases. A partial attempt
can repeat. Missing inputs, missing selected warm states or a changed
incumbent stop initialization. The new run gets independent copies of the
selected parent states and its own queues. It contributes no work to the
original proof.

Per parent, draw up to four remaining children uniformly without replacement
from sorted paths, seeding Python's random generator with `20261220:<parent>`.
Submit one draw per parent before second draws, largest parent gap first
within each pass. Each unit measures one decision through branching and
records how many children survive. No depth-3 child is scheduled.

Collect and publish the checked sample with the following command.

```bash
aws sso login &&
python3 -I experiments/triangle_slack/tai80b/depth2.py --collect --push
```

Omit `--push` for a progress report. Use `--collected --push` after a
successful collect to publish without AWS. The five records are the
draw with known outcomes, export manifest, node and DNN traces and
`depth2.txt`. Reproduce from a published run with
`python3 -I experiments/triangle_slack/tai80b/depth2.py infra/phase1/runs/tai80b-depth2`.

The [report](depth2.py) withholds estimates until every draw merges. It
adds the known results to each remaining sibling count times its sample
mean, reporting depth-2 node CPU, branching frequency and depth-3 fanout.
Sampling errors use the within-parent sample variance and the finite
population correction. Four observations per parent can miss rare branches.
The run cannot estimate the cost of the subtrees below these children.

## Pilot, December 13–14

**[Grouped branching](grouped/replay.md)** recovered 11.3% of the root
gap for a 20-row group on column 25, with no assignments proved. On a
tighter tai40b root the same machinery proved four children together.
[Below-root replays on tai35b](grouped/below.md) tested the same idea
after two assignments and measured direct CPU on all three lines.

**The [largest marginal on row 6](cp_lines.md#root-diagnostic),
`6:49`, kept all 79 children on row 9.** Its 13.68 million gap was
the largest among the [seven depth-one replays](peak.txt). The
[peak analysis](#peak-analysis) compares bound progress and CPU.

**The [four nearby siblings](nearby.md) kept all 316 grandchildren
and used 2.45 solver CPU hours.** Two surviving grandchildren have the
same 78 free rows and columns. Swapping their fixed assignments changes
every completion's cost by at most 128,462 in absolute value. This
suggests testing whether one certificate can help bound both nodes. The
[paired baseline](nearby.md#optional-paired-baseline-on-the-original-mac)
replays just those two grandchildren with the unchanged Mac build.

**Keep row 6.** In the [column 7 versus row 6 replay](c7.md), both
samples kept all 474 grandchildren. The immediate CPU estimate was 3.33%
higher for c7. One heavily weighted pair accounts for the apparent
improvement in its mean bound.

## A day on AWS, tai80b-frontier

**How much of the first level actually branches?** Nine of ten selected
row-6 children kept all 79 grandchildren in earlier replays. Selection
favored hard cases. Our first target is every child of the actual root
decision. Count children closed, remaining gaps and grandchildren generated.
The second target is to observe how quickly the grandchildren close and
where the first geographic packets fire. Report coverage by parent, since
the most expensive nodes can be missing at the deadline.

This is a [bounded solve](../../../infra/phase1/specs/tai80b-frontier.spec)
with a resumable frontier. The [recipe](../../../infra/phase1/recipes/tai80b_frontier.par)
keeps the pilot's 3,000-step CP ceiling, unrestricted root, Rule 9,
32-bit warm shipping and 138 comb7 regions. It extends the tai60b
geographic recipe to 80 free assignments, including 2M live probes,
selective child RC retries and the existing packet rule. No line is forced.
Start at 818415044 with no guide. No solver or coordinator changes.

From the repository root, launch once.

```bash
infra/phase1/start.sh --spec infra/phase1/specs/tai80b-frontier.spec
```

The 14 hours include boot, gates and the serial root. The on-demand
r7a.2xlarge coordinator does that work alone. Budget several hours for
the root. Four r7a.12xlarge Spot workers start only after initialization,
with 24 solver slots each, plus two coordinating slots. This reserves
16 GiB per worker slot against 8.83 GiB measured on a short warm child.
Depth one has queue priority. The 600 s unit budget is checked between
nodes, so individual nodes can take hours.

The launcher shows current Spot pricing before confirmation. At constant
prices the nominal full window is 56 worker instance-hours plus 14
coordinator hours, before storage and requests. Boot time, reclaims,
capacity and prices vary. The timer schedules coordinator shutdown and
worker group scale-down. Status is private, so the email monitor can
report startup and boot issues but cannot track ordinary solve progress.
The launch record on the branch is public.

After the window, collect the partial export and summarize it locally.

```bash
infra/phase1/collect.sh tai80b-frontier &&
python3 -IB experiments/triangle_slack/tai80b/frontier.py
```

The ledger can still say `running` after the fleet has shut down. Look at
the instance list and group capacity in the collection output. Unfinished
nodes may repeat on resumption. The report counts only the root and merged
units. Their CPU excludes interrupted work and cannot be used as the AWS
bill or a whole-tree estimate. Keep the exported traces for analysis.
Use `finish.py` only for a completed solve.

## Full pilot on the Mac

| Node, zero-based | CP steps | Final lower bound | Solver CPU s | Of which RC s | Children kept |
|---|---:|---:|---:|---:|---:|
| Root, 60 limit | 3,000 | 801,860,630.31 | 7,052.44 | 0 | 80 |
| Root, 80 limit | 3,000 | 801,960,631.00 | 6,884.63 | 94.74 | 80 |
| Reference child `6:0` | 1,000 | 806,012,956.41 | 2,042.75 | 109.90 | 79 |
| First off-path child `6:1` | 724 | 818,415,215.25 | 1,474.07 | 22.66 | 0 |

The only policy change between roots was `cut.rc_max_free`. Both chose
row 6. All 300 CP samples, the active cut count (11,669) and the digest
of the 218,555,764-byte DNN state agree. The frontier digests differ.
The parent search used all five million visits and proved the first
stage, closing 0.604% of the shortfall to the published 818,415,043.
The relative gap fell from 2.02274% to 2.01052%. The last 500 CP steps
had gained 359,721. Although the second root ran faster overall, the
arms did the same CP work before the extra search. One timing each
cannot establish a speedup.

**The two children were deliberately selected.** The published permutation
goes through `6:0`. The give-up rule fired at step 1,000 with a shortfall
of 12,402,087. The parent search added nothing. Row 11 retained every
remaining assignment. The short pilot used another parent line and
iteration budget, so its gain of 3.95 million at 79 free assignments
does not carry over to this node.

The first sibling in checkpoint order, `6:1`, was 600,513 below the
cutoff at step 500. Its last live check missed. Ordinary CP crossed
818,415,043.05 by 172.20 at step 724. Neither child had a paired
control. Both frozen and all seven live attempts missed. RC took
227.30 of the 10,401.45 CPU seconds across the three 80-limit runs
(2.19%), including the unsuccessful screens. The largest reported
peak was 4.74 GiB for a single Mac process.

[Original data-only ZIP](full.zip), SHA-256
`56567dc96f46d8ee860b804f80391b3087dac0d53c822e5ff79e97f215e53cf7`,
from [5cd9e8df](https://github.com/natebrix/cognac/tree/5cd9e8df8b1e832d34e21be7c2af0cd1dd337d9d).
The five tracked input hashes match that revision. The archive records
the binary and state digests. Those files remain on the Mac. The
checks below compare recorded traces and rescore feasible permutations.
They do not reconstruct the numerical certificates.

## Peak analysis

The [peak archive](peak.zip) matches the [full pilot](full.zip)
and [nearby replays](nearby.zip) byte for byte on the root record,
input manifest and policy. Each child used its own exported fix and
the same warm root. The [audit](peak.py) compares all seven recorded
nodes. RC time is included in solver CPU. The bounds are rounded to
whole objective units.

| Fix | Warm bound | CP step 500 | Final bound | CP steps | Outcome | CPU s | RC s |
|---|---:|---:|---:|---:|---|---:|---:|
| `6:0` | 802,131,858 | 805,286,494 | 806,012,956 | 1,000 | 79 on r11 | 2,042.75 | 109.90 |
| `6:1` | 812,725,506 | 817,814,530 | 818,415,215 | 724 | CP closed | 1,474.07 | 22.66 |
| `6:37` | 802,173,048 | 805,282,234 | 805,972,182 | 1,000 | 79 on r11 | 2,176.84 | 117.09 |
| `6:51` | 802,890,835 | 806,597,869 | 807,516,547 | 1,000 | 79 on r11 | 2,327.98 | 101.17 |
| `6:33` | 802,237,520 | 805,368,557 | 806,263,878 | 1,000 | 79 on r9 | 2,157.21 | 113.28 |
| `6:19` | 802,436,128 | 804,996,520 | 805,651,010 | 1,000 | 79 on r9 | 2,159.29 | 110.13 |
| **`6:49`** | 802,202,123 | 804,089,567 | 804,739,796 | 1,000 | 79 on r9 | 2,365.41 | 113.38 |

The peak child started 70,266 above the reference child's warm bound.
Its first recorded improvement came at step 160. By step 500 it
trailed the reference child by 1,196,927. Steps 750–1,000 gained
another 242,919, with the final value first sampled at 960. The
give-up rule fired at 1,000 with 13,675,247 left to the cutoff.

The frozen and four live checks missed. The parent spent its five
million visits without a bound increase, and all 79 screens exhausted
their 20,000 visits. RC took 4.79% of node CPU. Across seven selected
children we spent 14,703.55 solver CPU seconds including 687.61 on
RC (4.68%). Six branched and retained all 474 grandchildren.

This replay rules out a cheap closure of `6:49` with these settings.
Both row 6 and column 49 contain that same mathematical child. For
a comparison between those lines, check that the inherited states
agree before taking credit for any shared work. Column 20 or row 9
would give a distinct partition. The seven observations are deliberate
selections without paired no-RC controls or measured descendants, so
they cannot rank the root lines by total CPU or estimate the solve.

SHA-256 of `peak.zip` is
`4f2bbb4b4cefbdae68b2f200f1b9216b025dc5e42b0507917f4cd0c3bb0f8d4f`.

## How the nearby siblings were selected

The [CP marginal and lookahead replay](cp_lines.md) still favors
row 6 among the five leading rows and columns. The strongest marginal,
`6:49`, links two distant groups. The optional `--peak` replay below
isolates this child.

The [root branching comparison](branching.md) projects the same
permutations onto other rows and columns and checks the candidates
with a second search across all 80 rows. Column 20 is the first
alternative to test against row 6.

The [tai60b-live audit](../../admm_loop/early_rc/dec13/frozen-check.txt)
shows why the distinction between siblings matters. Only four of the
52 children branched. Of two branches with 38 children, `44:29` used
1.90 CPU hours including its descendants and `44:58` used 35.31.
The latter and the reference branch `44:45` together used 66.44 hours.
Swapping the reference assignments of rows 43 and 44 gives a feasible
permutation on `44:58` just 2,786 above optimum.

On tai80b, consider the ten rows within distance 200 of row 6 in the
first matrix. They are rows 3 through 12. The farthest is at 185 and
the nearest outside is at 480. This is an exploratory choice after
inspecting the data. Holding the other 70 assignments at their published
values, we enumerated all 10! permutations of those ten images. Each
winning permutation was rescored on the full integer matrices. Of these
3,628,800 permutations, 129 lie within 0.05% of the reference, including
the reference itself. Four other children contain such a permutation.

| Child | Smallest excess with 70 assignments fixed | Feasible objective |
|---|---:|---:|
| `6:37` | 37,478 | 818,452,521 |
| `6:51` | 178,180 | 818,593,223 |
| `6:33` | 231,526 | 818,646,569 |
| `6:19` | 362,540 | 818,777,583 |

These are **upper bounds** on the four unrestricted child optima.
The direct swap for the tested `6:1` costs 28,617,766. That number alone
says little about the child's minimum. The [enumeration](neighbors.txt)
includes every winning assignment change and the analogous two-row
calculation for tai60b.

Run the checks from the repository root with Python 3.

```sh
d=experiments/triangle_slack/tai80b
python3 -I "$d/evidence.py"
python3 -I "$d/peak.py" | diff -u "$d/peak.txt" -
python3 -I "$d/neighbors.py" | diff -u "$d/neighbors.txt" -
```

### Replay the four siblings

Keep the original full pilot folder and its `wide/warm` data in place.
Use the same checkout and solver, without rebuilding. The [runner](run-nearby.py)
matches the archived full root, verifies the solver and input hashes,
then processes just those four children sequentially. Their feasible
permutations never enter the solver. Use `--check` for validation alone.
If needed, pass the original `tai80b-full-XXXXXX` directory as an argument.

```sh
caffeinate -i python3 -I experiments/triangle_slack/tai80b/run-nearby.py
```

Use `--peak` to run just `6:49` and write `peak.zip` in a fresh directory.

Allow a few hours. The runner prints a new output directory and updates
`nearby.zip` after each completed child. No cloud calls or uploads.
Record total CPU, closure mechanism, remaining gaps, the number and
identity of survivors, and in particular whether `6:37` leaves `11:0`
open on the next line. If it branches on another line, follow the
feasible permutation for that line. This targeted test measures how
the solver handles near-optimal alternatives. A first-level census
would still be needed to measure aggregate work at depth one.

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

## Reproducing the full pilot one node at a time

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

## Earlier root comparisons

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

The evidence script above also checks both integer objectives, the
archived comparisons and the short run's frontier hashes and stage arithmetic.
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
