# Frozen RC on warm tai60b children with 46–55 free assignments

**Try one 100,000-visit check at frozen exit on fresh frontiers.**
The [deep-node result](../) at iteration 50 did not transfer to this
sample. The live check proved none of the 39 eligible children even
with a larger retry. At frozen exit the retry proved one child.
Acting on that proof reduced this node's CPU from 281.94 to 51.33
seconds. The solver defaults and production recipes are unchanged.
The [follow-up](../validation/) tests that policy in the solver.

## Exposure and cost

| Group | Candidates | Retained | Closed by 50 | Open at 110 | Unprobed frozen CPU s | Live checks CPU s | Exit checks CPU s |
|---|---:|---:|---:|---:|---:|---:|---:|
| 46 | 47 | 4 | 0 | 4 | 116.01 | 2.45 | 2.29 |
| 46b | 47 | 2 | 0 | 2 | 60.89 | 1.19 | 1.00 |
| 49 | 50 | 6 | 0 | 6 | 250.95 | 5.41 | 5.06 |
| 50 | 51 | 8 | 1 | 7 | 357.05 | 6.12 | 5.65 |
| 55 | 56 | 56 | 36 | 20 | 2,486.72 | 27.47 | 26.65 |
| **All** | **251** | **76** | **37** | **39** | **3,271.62** | **42.63** | **40.65** |

All 76 paired frozen results matched, with 38 in each arm order. The
37 ordinary closes occurred at iterations 20–44. The other 39 stayed
open until the normal stop at 110, including all four published-solution
controls. This leaves 35 eligible children off the published path.
The number of eligible children is the same at both checkpoints. Count
each child once when evaluating a policy.

The last two columns include a 20,000-visit test followed by a separate
100,000-visit retry on the same reduction. All 78 first attempts hit
the cap. At exit, 17.13 CPU seconds went to certification, 9.00 to
reduction, 2.73 to the first search and 11.79 to retries. Skipping
the first search looks attractive given the setup cost. The 40.65
seconds for **all** exit checks, including misses, were less than the
232.40 seconds of CP avoided on the one hit. This compares components
of work. We measured complete node times only on that hit.

One parent supplied 56 of 76 children and 20 of 39 exit checks. On
all 20, outer costs ruled out just 36 of 3,025 assignments, with at
least 43 affordable choices in every column. All 20 retries exhausted
100,000 visits without reaching a leaf. The proof at 50 free had
only six choices in the tightest column. Several misses at 46 free
had only three, so a small domain alone is insufficient.

The hit also had the smallest ordinary frozen gap (277,399) and the
next smallest was 513,308. A gap threshold chosen here would fit one
case. For validation, keep the single exit test on all open warm nodes
across independent parents, record the gap before certification, and
compare the cost of misses with actual CP work saved. Prefer parents
reached from the root under the same RC policy. One selected proof
cannot predict the whole-tree speedup.

## What changed on 50.13:23?

The first proof we saw was a warm 50-free child. We replayed this
case at ten-step intervals with a separate million-visit budget per
check. This [follow-up](detail.csv) uses the same certificate construction
and search. Its extra checks leave the final frozen result unchanged.

| Step | Frozen running best | Fresh GL | Visits with pairs | Proof |
|---:|---:|---:|---:|:---|
| 50 | 604,220,849 | 607,685,937 | 1,000,000 | No |
| 60 | 604,220,849 | 607,745,018 | 1,000,000 | No |
| 70 | 604,220,849 | 607,799,841 | 1,000,000 | No |
| 80 | 604,220,849 | 607,836,060 | 1,000,000 | No |
| 90 | 604,220,849 | 607,869,058 | 519,488 | Yes |
| 100 | 604,220,849 | 607,900,306 | 159,830 | Yes |
| 110 | 607,937,655 | 607,937,655 | 47,503 | Yes |

Through step 100 even the maximum of the frozen best and the inherited
607,107,004 stayed flat. Lazy certification let the reported value lag
behind the current multiplier. The fresh scalar moved up, and the cost
of proving the node fell more than tenfold from step 90 to 110.
Step 90 is the first **tested** success at a million visits. At a
100,000 cap it took until the ordinary exit.

At exit the rounded scalar was 607,937,648.2109375. Outer costs alone
ruled out 181 of 2,500 assignments. With a common 100,000-visit cap
the full search proved the node without evaluating a single leaf.
We then [zeroed only the pair costs](detail.patch) on the same integer
reduction. That search hit the cap after evaluating 16,885 complete
permutations, with no proof. The outer-only column in the CSV always
uses 100,000, including at steps 90 and 100 where the full proof
exceeded that budget.

### Acting on the proof

We resumed the same one-node checkpoint twice through the driver.
The [unmodified solver](baseline.csv) needed 460 CP steps to reach
608,216,908.19. The [temporary test build](stop.patch) made just
one RC call at the end of the frozen solve with a limit of 100,000.
It reproduced the frozen bound, rounded scalar and 47,503 visits,
then returned the integer target as the proved bound. Both solves
closed the node without improving the incumbent.

| Treatment | Frozen steps | Exit RC CPU s | CP steps | CP CPU s | Whole node CPU s |
|---|---:|---:|---:|---:|---:|
| Production | 110 | — | 460 | 232.40 | 281.94 |
| Single frozen exit test | 110 | 0.851 | 0 | 0 | 51.33 |

These are one run per arm on a case selected for its proof. The
230.60 CPU seconds saved here measure the benefit on this node.
The two frozen solves also differ slightly in timing. No descendant
savings enter this comparison since production closed it too.

## Which children qualify?

In the [December 5 run](../../../../infra/phase1/runs/tai60b-261205/),
this size range accounted for 441.60 of 567.73 cut-phase CPU hours.
That run predates exit RC. It tells us where to look, but its traces
contain neither the matrices nor the search tree of the new policy.

We took four [ordered assignment histories](parents.txt) from that
run. Three agree with the published solution. The second 46-free group
(`46b`) diverges at `4:57`. We solved one parent at each history from
a cold start with unmodified Cognac at `bbe3bce3`, the
[tai60b RC recipe](../../../../infra/phase1/recipes/tai60b_rc.par)
and upper bound 608,215,055. Each parent could use the full cut phase,
5 million parent RC visits and 20,000 visits per candidate child.
For a second generation, we also resumed the surviving child on the
published solution in group 50 (`13:36`) in the same unmodified solver.
Its children form group 49.

We took **every survivor** of each actual branch. We split its frontier
into one-node checkpoints with the original prediction, history, shared
fp32 Y and Z, cut pool and settings. On resume the solver reduces the
QAP, runs QPB, conditions the warm start and remaps the cuts. A control
is a child containing the published permutation. Any proof on a control
would be an error.

These siblings share parents, and the first four parents lack their
ancestors' warm states. Branch choices can change. For example, group
50 branched on row 13 here and column 53 in the archive. Historical
annotations in [nodes.csv](nodes.csv) require an identical ordered
history. They play no role in the proof or the comparison.

## Paired measurement

The [observer](observe.patch) lives in a temporary build. At the first
pooled DNN call it runs two arms from the same inputs in alternating
order. The control runs to its normal stop. The other arm makes two
independent observations without acting on them.

1. At iteration 50, after ordinary stopping checks, if the solve continues.
2. At the natural frozen exit, if the node is still open, before any
   retry or cut phase (CP).

Each uses the current R-step multiplier, a fresh Cholesky check and
exact GL assignment solves. The frozen objective already includes
the inherited cuts. We subtract their constant once, include the
certificate margin, deduct one extra unit and round down as for CP
handover. Integer leaves use the original reduced QAP shift.
The target is 608,215,055 because the cutoff is 608,215,054.05.
The value 608,215,054 must remain admissible.

Each check first tries 20,000 visits. After an inconclusive search at
the cap, a second search starts from scratch on the same integer
reduction with a limit of 100,000. A budget miss says nothing about
whether the node can eventually be proved. We check that both arms
return the same bounds, status, iterations, certificate statistics,
scale, cut counts, encoded pool and byte-identical Y and Z. Both stop
after the frozen call. The observer never prunes.

* [parents.csv](parents.csv) records the actual parent solves and
  screens. The group number gives the child's free count, one below
  the parent's `m`. In production traces `cp_s` includes the handover
  certificate and the parent RC search, excluding child screening.
* [nodes.csv](nodes.csv) gives the bound after QPB (`inherited`), the
  first pooled solve's own bound (`first`) and CPU (`base_s`). That
  clock excludes pool remapping, CP and the search above this node.
* [probes.csv](probes.csv) gives the running best, fresh GL and rounded
  scalar (`fixed`). The `excluded` count is how many of the m² individual
  assignments already exceed the remaining budget on outer cost
  alone. `smallest` is the smallest number of affordable A indices for
  any B index. These counts differ from the parent's full child screen.
  `cpu` covers certification, reduction and the first search. The
  retry has its own clock. Exit `before_s` includes earlier diagnostics.

## Reproduction

Use the usual [LAPACK build environment](../../../../RUNNING.md) and a
checkout containing `bbe3bce3`. Run from the repository root. The
first command just checks and summarizes the archived CSVs. The full
experiment needs a fresh output path, several CPU cores for a parallel
run, and roughly 2 GB of RAM per active large solve. BLAS uses one
thread. To run a smaller subset, append `--groups 46 46b` to the
runner. Include group 50 when requesting 49.

```sh
d=experiments/admm_loop/early_rc/large
python3 -I "$d/report.py"
out=$(mktemp -d)/large
python3 -I "$d/run.py" "$out" --jobs 4
python3 -I "$d/baseline.py" "$out" 50.13:23
python3 -I "$d/detail.py" "$out" 50.13:23
```

The last two commands apply to a full rerun producing that same
child and proof. Each builds a separate temporary variant for one
follow-up. Different BLAS builds can change the branch and
visits. Use `report.py --collect "$out"` to regenerate the three main
CSVs from completed logs and checkpoints. Add `--collect` to either
follow-up command to parse its existing log without solving again.
