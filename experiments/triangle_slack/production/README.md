# Two-level reduced costs in the solver

Use **tai25b** for a full laptop test and **tai50b** for the first cloud
comparison. The latter has a recent exact control, a
known optimum, and a maximum of 50 free assignments. The two-level search
can run even at the root. The earlier [held-out probes](../heldout/README.md)
used reconstructed parents. A full solve tests the actual ancestry, retries,
CP stopping policy, warm starts and cost of unsuccessful attempts.

The two arms use the same checkout. The treatment adds only these visit
limits to the control, keeping the CP accelerators, branching and pool
settings intact.

| Setting | cp | rc |
|---|---:|---:|
| `cut.rc_nodes` | 0 | 5,000,000 |
| `cut.rc_child_nodes` | 0 | 20,000 |

These are deterministic search budgets. Time per attempt will vary.
The node budget is shared by the stages. Each child on the selected
branching line gets its own child budget.

## What the solver proves

At an open CP exit, [dnn.C](../../../latest/dnn.C) recomputes a full
certificate at a single iterate, including the semidefinite penalty,
cut contribution and rounding margin. This is important with lazy
checks and extrapolation. The running best can come from another iterate.
Let `y` contain a leading one and the permutation indicators. Rounding
the residual matrix down in units of `1/S` gives an integer matrix `M`.
All historical comparisons on this page use the default `S = 256`.
The [scale experiment](../sko49/) adds an opt-in per-certificate
choice with `cut.rc_auto_scale = 1`.
Subtracting one further objective unit before rounding the offset down
gives an integer `b` with

    f(p) >= b + y' M y / S.

[rcbound.C](../../../latest/rcbound.C) solves the inner and outer
assignment problems in integers. For every permutation the selected
entries of each assignment problem use every row and column potential
once. Thus, with `T` the set of selected assignments,

    y' M y = G + sum_{a in T} r[a] + sum_{a<c in T} r[a,c].

Here `G` is the GL value in ticks. The outer reduced costs `r[a]`
and the sums `r[a,c]` of the two directed inner reduced costs are
nonnegative. A permutation of integer cost below target `K` must pay
at most `S * (K - 1 - b) - G` in reduced costs. The search assigns
the most constrained remaining location first and evaluates the true
reduced QAP objective at surviving leaves.

* The first stage targets the ceiling of the current bound plus 100,000.
  Later stages add 50,000. Each target is capped at
  `floor(incumbent - DELTA) + 1`. A finished stage proves either the
  target or an exact minimum below it. For the latter, [bnb.C](../../../latest/bnb.C)
  restores the fixed assignments and verifies the full permutation
  against the original QAP before updating the incumbent. An interrupted
  stage leaves all earlier proofs intact.
* After ordinary branching and strong-branch reuse, fixing a child
  turns its incident pair costs into linear costs. An assignment bound
  and, if needed, a limited search test that child against the cutoff.
  An unfinished child search keeps the child. This never selects the line.
  The optional [child witness experiment](../child_witness/) reuses
  verified minima from completed screens. All historical comparisons
  on this page used the original behavior, now `cut.rc_child_witness = 0`.

Both options default to zero. Unsupported data, failed checks and
nodes with more than 60 free assignments fall back to ordinary CP.
The original implementation stopped at 50. See the
[tai60b replay](../tai60b/README.md) for the extension and the separate
early handoff experiment.
The solver writes no residual matrices into checkpoints. Start both
arms afresh because the new policy keys change DNN settings hashes.

## Laptop check

Build with accelerated BLAS as in [RUNNING.md](../../../RUNNING.md), then
run the following at the repository root.

```sh
make
out=$(mktemp -d)
python3 -B experiments/triangle_slack/production/smoke.py "$out" --case tai25b
```

Omit `--case` to run all three pairs, or add `--arm rc` to run just the
treatment. Use fresh output paths for repeated runs. The helper runs
each pair serially with one BLAS thread. The initial incumbent is the
published objective plus one. The driver receives no guide. The two
subtrees start cold at their listed pilot fixes with `-F`. Descendants
inherit their actual parent states. Each search ends when the stack empties.

| Case | Pilot tag and last fix | Expected incumbent update |
|---|---|---|
| tai25b, full tree | No fixes | Both arms must find 344,355,646. |
| tai60b, 21 free | t60m21, 37:22 | None. The subtree excludes the published assignment. |
| tai50b, 20 free | t50m20, 43:45 | Both arms must find 458,821,517. |

For tai25b the helper adapts the tai50b pair identically, using the
tai25b combined regions, a 2,000-iteration CP limit, a 1,000-iteration
give-up check below the root and a last DNN depth of 23.
The [pilot manifest](../warm/cases.csv) contains the zero-based fixes.
The helper checks the two parameter files differ only by the budgets,
checks both outcomes, and requires at least one usable certificate in
each treatment. It checks the final stack and recomputes any improved
incumbent from the input matrices. It writes a solver log, solver state,
a node trace and, for rc, a
`QAP_RC_TRACE` file ending in `.rc`. Use total CPU seconds and nodes for
these small checks. The extra diagnostic trace is local to the laptop test.

## Local results, December 12

| Search completed | CP nodes | RC nodes | CP CPU s | RC CPU s | Open CP bound at first node | RC bound |
|---|---:|---:|---:|---:|---:|---:|
| tai25b, full instance | 226 | 1 | 205.18 | 33.08 | 343,762,331.17 | 344,355,646 |
| tai50b, 20 free | 75 | 1 | 206.74 | 36.04 | 458,799,819.43 | 458,821,517 |
| tai60b, 21 free | 195 | 1 | 167.00 | 17.70 | 608,173,343.59 | 608,215,055 |

On **tai25b**, 3,504 visits and 171 leaf evaluations sufficed to find
and prove the optimum at the root. The extra work including the fresh
certificate cost 0.026 CPU seconds. Both arms returned the QAPLIB
permutation. The 6.2× CPU ratio is for this one full instance.
A separate guided run through the local coordinator also finished at
the root. Its stored incumbent passed independent verification, and
`tools/tree_check.py` found no errors in the one-node trace.

The selected **tai50b** node needed just 22 visits and one leaf. This
matters because a bound of 458,821,517 alone leaves the node open with
the initial incumbent of 458,821,518. Returning the permutation lowers
the incumbent and closes the node. The **tai60b** node proved there was
no improvement after 758 visits and 67 leaves.

These are single runs on Linux with OpenBLAS, one BLAS thread per solve.
Each pair ran serially while other tests ran on the machine. Times
include the initial DNN and CP work, and counts use the solver's node
counter, which excludes nodes pruned on pop. The two selected subtrees
say little about the total CPU for a full tai50b or tai60b run.

### A larger node that stays open

At [h60m45](../heldout/cases.csv) plus `33:16`, start cold with 45
assignments free. Stop at depth 15, immediately after processing that
one node. To reproduce from the repository root, use a new directory.

```sh
out=$(mktemp -d)
cd latest
fix=44:45,43:58,1:33,6:24,7:19,0:32,10:39,11:59,3:35,36:53,8:23,32:40,9:0,22:31,33:16
for name in tai60b tai60b_rc; do
  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
    QAP_NODE_TRACE="$out/$name.nodes" QAP_RC_TRACE="$out/$name.rc" \
    ./bnbdrv -p "../infra/phase1/recipes/$name.par" -u 608215055 \
    -F "$fix" -d 15 ../qaplib/tai60b.dat > "$out/$name.log"
done
cat "$out"/*.nodes "$out"/*.rc
cd ..
```

The control branched on row 13 with 45 children. RC raised the bound
from 607,244,986.71 to 607,794,987, used all five million parent visits
and kept four children on the same row. The 41 exclusions required
80,944 child visits in total. The parent remained below the
608,215,054.05 cutoff. The node took 296.48 CPU seconds with CP and
311.04 with RC. The RC trace attributes 10.71 seconds to the new work.
This node had closed in the earlier warm replay.
The cold start changes the available certificate. Only a full solve
will tell how much time the surviving children take.

## Cloud A/B

The [spec](../../../infra/phase1/specs/tai50b-rc.spec) starts a fresh
[tai50b_cp.par](../../../infra/phase1/recipes/tai50b_cp.par) control and
[tai50b_cp_rc.par](../../../infra/phase1/recipes/tai50b_cp_rc.par) treatment.
Both arms use the same 458,821,518 incumbent, QAPLIB guide, 600 CPU-second
units, and tracing. Each gets a seven-slot on-demand coordinator and one
48-slot Spot worker, with a 16-hour limit.

The [Dec 11 CP control](../../../infra/phase1/runs/tai50b-261211-cp/readout.md)
at 56003eeb took 5,105 nodes and 327,697 CPU seconds (91.0 CPU hours).
Its reported wall time was 5 hours 10 minutes after the root. Allow
roughly 6½ hours from launch for a similar run, including the serial
root and startup. The pair runs concurrently and would consume about
182 CPU hours if both match that control. Billable instance time depends
on utilization, worker availability and current prices.

Run from the committed checkout with the [Phase 1 AWS setup](../../../infra/phase1/README.md).
The preview performs AWS lookups. The second command prompts before
launching billable resources. The launcher defaults to public status and
commits and pushes the new run records.

```sh
spec=infra/phase1/specs/tai50b-rc.spec
infra/phase1/start.sh --spec "$spec" --dry-run --yes
infra/phase1/start.sh --spec "$spec"
```

After both runs finish, collect the records and compare the traces.

```sh
for arm in cp rc; do
  infra/phase1/collect.sh "tai50b-rc-$arm"
  cat "infra/phase1/runs/tai50b-rc-$arm/compare.txt"
done
python3 -I experiments/sko42_ab/arms_by_depth.py \
  infra/phase1/runs/tai50b-rc-cp infra/phase1/runs/tai50b-rc-rc
```

Verify both solves complete with objective 458,821,517. Compare total
CPU including the root, node count and wall time. Check the CPU by
depth and the host-speed correction if the arms run on different hosts.
Use the fresh cp arm for the comparison. A handful of surviving children
can account for most of the work.
