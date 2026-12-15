# Should the two-sided walk replace direct live probes?

**Keep the ordinary live walk as the control.** The true-QAP walk
advanced one tai60b proof by 250 CP iterations under the proposed
filter. This makes it worth measuring how much CP time that saves.
The grid checks showed no such gain.

## Comparison

All three walks receive the same integer reductions and the same target.
The [pilot](pilot.py) dispatches to existing code in a scratch build of
`66d9750a`. Kernel 0 is ordinary `direct`. Kernel 1 uses the two-sided
certificate prices and branching of the child retry, without forcing an
assignment. Kernel 2 uses the second walk of `improve_split` from the
start. It adds the flow tie-break and an incremental lower bound on the
true QAP. These last two changes move together in this test.

Each [certificate](../order/samples.csv) comes from one of four warm
tai60b paths or seven warm sko49t siblings. Checkpoints on one path
are correlated. We replayed them independently, including later ones
that would disappear after a proof. The [measurements](walks.csv) use a
million visits per walk, matching the archived control. Every direct
status, visit count and leaf count must match that control. The clock
measures CPU seconds in search alone, including unsuccessful walks.
Each certificate ran once per kernel with alternating forward and
reverse order, on a shared AMD EPYC 9V74 host with GCC 14.2. CP,
loading and common RC setup are excluded. There was no adaptive filter.
Timing uncertainty and the small selected sample limit extrapolation
to a full solve.

| 1M visits, all checks | Proofs / 30 | Hit CPU s | Miss CPU s | Total CPU s |
|---|---:|---:|---:|---:|
| Direct | 6 | 6.16 | 81.13 | 87.30 |
| Both sides | 6 | 5.87 | 110.78 | 116.65 |
| Joint | 5 | 8.65 | 200.36 | 209.01 |

## Follow-up at two million visits

We applied the [proposed thresholds](../overnight_results.md) on the recorded
[gaps](gaps.csv). Start when the CP best is within 0.125% and walk
only on a fresh GL high within 0.1%. This admits 19 of 30
certificates. We [reran](extended.csv) all admitted misses from scratch
with twice the allowance. We kept the timings of completed 1M walks,
replaced the timings of misses, and dropped all later walks after each
path's first proof. The original CP trajectories stay fixed. Extended
walks ran in kernel order 0, 1, 2 and CPU includes no setup.

| Filtered 2M, stop at first proof | tai60b CPU s | sko49t CPU s | All CPU s | Paths proved |
|---|---:|---:|---:|---:|
| Direct | 39.39 | 53.18 | 92.57 | 4 of 11 |
| Both sides | 41.07 | 74.30 | 115.37 | 4 of 11 |
| Joint | 91.11 | 126.99 | 218.09 | 4 of 11 |

All three methods prove the same four paths. Two grid siblings have
no eligible checkpoints. The only grid proof is `c22` at step 250.

On tai60b `b24/31` at step 500 the direct search saw zero leaves and
the two-sided search saw 71. Both stopped at the cap. The joint walk
proved the target in 1,086,060 visits. Waiting for a nonzero leaf
count before trying joint would miss this opportunity. On `a24/31`
at step 750 joint eliminated all 6,155 leaves of the direct walk but
still ran out of visits. On `a24/48` at step 500 joint needed
1,067,688 visits to match a 695,190-visit direct proof.

Across the four Taillard paths joint needs to save more than 51.71 CPU
seconds in that earlier stop to cover the extra search cost. The 250
skipped iterations have not been timed here. The grid gives a separate
reason to avoid switching every live walk to the joint search.

## Reproduce

Check the archived data from the repository root.

```sh
d=experiments/triangle_slack/probe_budget/joint_live
python3 -IB "$d/report.py"
```

For fresh timings use Bash and follow the [capture instructions](../reproduce.md) to
prepare `TAI` with `a24` and `b24` and `GRID` with the seven `c*` directories.
The pilot checks the SHA-256 of every binary before use. It writes all
temporary sources and binaries outside the checkout.

```sh
w=$(mktemp -d)
git archive 66d9750a latest | tar -x -C "$w"
python3 -IB "$d/pilot.py" "$w" "$TAI" "$GRID" > "$w/walks.csv"
diff -u <(cut -d, -f1-7 "$d/walks.csv") <(cut -d, -f1-7 "$w/walks.csv")
python3 -IB "$d/gaps.py" "$TAI" "$GRID" | diff -u "$d/gaps.csv" -
python3 -IB "$d/report.py" extend "$w/pilot" "$TAI" "$GRID" > "$w/extended.csv"
diff -u <(cut -d, -f1-7 "$d/extended.csv") <(cut -d, -f1-7 "$w/extended.csv")
```
