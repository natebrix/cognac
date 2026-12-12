# Reproducing the held-out comparison

[Preselected cases](cases.csv) · [Protocol](protocol.md) · [Previous study and certificate derivation](../warm/README.md)

## Data and comparison

The manifest at cb4d2c31 was fixed before any measured child result. These
are new branches from the same two runs as the pilot. Nodes can share
prefixes with the pilot. Siblings share a regenerated parent. Selection
uses the archived cut gaps to cover two regimes per size. The sample is
deliberately small and clustered. The original QAPLIB permutation is a
check on the result, never a search input.

The traces record fixes, bounds, branching lines and CPU, without the
iterates and cut pools. Use the [scratch driver](../warm/collect.patch) at
each immediate parent. Start the parent cold, project its final state in
fp32 and remap its pool at each child. Use 300 first-solve iterations,
then CP up to 1,000 iterations for tai60b or 2,400 for tai50b. The diagnostic
uses exact inner LAPs and full checks every ten iterations. Earlier ancestors,
QPB, retries, lazy certification and early give-ups are absent. This can change
the gap substantially. Use the best regenerated parent, first solve and
child CP bound as the common baseline. The test applies the archived
cutoff (best known plus 0.05) throughout.

Both postprocessors use the **current** matched CP certificate at handover.
The running best can set a target, but its value cannot be added to a
different iterate's reduced costs. The integer rounding reserve and checks
are those of the [pilot](../warm/README.md). The test assumes the validity
of Cognac's floating-point certificate and does not recertify the SDP.

For the parent-bound comparison the goal is the first integer above cutoff.
Start at the smaller of this goal and the ceiling of baseline plus 100,000,
then increase by 50,000 up to the goal, sharing a five-second wall limit.
Only completed stages count. The outer-only control uses the same integer
LAP reductions, then zeros the pair costs. It pays the same setup. For CP
use the best full check recorded by five more CPU seconds, without
interpolating between checks. The timed search includes loading and
converting the dense residual, the integer LAPs, subprocess overhead and
cleanup. Logging, exporting the residual and getting to the handover are
outside the budget. A killed process may take a little longer to return.
Time is machine-sensitive.

## A separate lookahead test

Take the row or column Cognac actually branched on at the archived node.
For each candidate assignment r on that line, seek a proof that there is
no completion strictly below the integer goal K. With the notation of the
pilot, the remaining integer budget is

    B = 256 (K − 1 − b) − G.

A completion pays outer costs u and pair costs p(r,t) = v(r,t) + v(t,r).
Try the following tests in order. The first successful test gets credit.

1. **outer** excludes r when u(r) > B.
2. **outer_lap** excludes r when u(r) + LAP(u on the remaining rows and columns) > B.
3. **pair_lap** solves the same constrained LAP with entries u(t) + p(r,t).
   Every completion containing r pays those terms. The omitted pairs among
   unassigned variables are nonnegative. This is one LAP of size m−1.
4. **search** starts with the same entries before LAP reduction and pays
   the other pairs as assignments are fixed. It evaluates the original QAP
   at affordable leaves. A completed search excludes the child only if
   every such leaf costs at least K. The search stops after 20,000 visits
   per child. An interrupted search always leaves the child open.

The measurements include all children on the line and repeat setup from
scratch. The line test uses no child DNN information. Its input line is
fixed by the trace. It cannot assess how well a different branching rule
would choose that line. The line results and parent results are alternatives.
The time in the archive includes the children themselves and all of their
descendants. That time describes the historical concentration of work and
cannot be interpreted as a measured saving on the replayed states.

## Commands

From the repository root, use Python 3 with NumPy and SciPy, GCC with C++17
and the usual BLAS/LAPACK setup from latest/makefile. Keep Python assertions
enabled. The scratch build is isolated from the working solver.

```sh
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
w=experiments/triangle_slack/warm
d=experiments/triangle_slack/heldout
work=$(mktemp -d)
python3 "$d/select_cases.py" | diff -u "$d/cases.csv" -
g++ -O3 -march=native -std=c++17 "$w/residual.cpp" -o "$work/rc"
python3 "$w/check_residual.py" "$work/rc"
python3 "$d/check_line.py" "$work/rc"
git archive 769f65dc latest | tar -xC "$work"
git -C "$work" apply "$PWD/$w/collect.patch"
make -C "$work/latest" dnntest
for tag in h60m40 h60m45 h60m50 h50m42; do
  python3 "$d/bench.py" collect "$work/latest/dnntest" "$work/data" "$tag"
done
python3 "$d/bench.py" measure "$work/rc" "$work/data" > "$work/staged.csv"
python3 "$d/bench.py" line "$work/rc" "$work/data" --details "$work/children.csv" > "$work/line.csv"
python3 "$d/bench.py" check "$work/rc" "$work/data" --results "$work/staged.csv"
python3 "$d/verify_line.py" "$work/rc" "$work/data" "$work/children.csv"
```

Each tag can be collected independently in the same fresh directory.
To run a subset, supply the same tag after the data directory to measure,
line and check, and after the child CSV to verify_line.py. Full collection
can take tens of minutes per pair. The verification run recalculates the
integer GL value with SciPy. It transposes the QAP sides before solving the
LAPs again and compares affordable leaf counts and decisions, allowing
up to 500,000 visits per child for verification only. When transposition
exceeds the check budget, try reversing both index orders. Interrupted
original children receive no credit even when the verification run closes them.

For a quicker check of both 40-free siblings, the committed data directory
includes their two post-LAP fixtures. From the same shell, run the following
after compiling the search. These timings omit the conversion and LAPs.
The child decisions and leaf counts are deterministic. The last stage completed
under a wall deadline may vary.

```sh
python3 "$d/bench.py" line "$work/rc" "$d/data" h60m40 --cached
python3 "$d/bench.py" measure "$work/rc" "$d/data" h60m40 --cached
python3 "$d/bench.py" line "$work/rc" "$w/data" --cached --manifest "$w/cases.csv"
```

The last command reruns [the pilot control](pilot_line.csv) and checks that
the assignment on each known-solution path remains open. For fresh caches
run `bench.py cache` with the same arguments as `bench.py measure` on the
original dense data. Use only trusted matching inputs.
