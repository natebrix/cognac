# Can the parent tell us which warm start or child to favor?

**Keep the conditioned start.** Choosing between two primal starts by assignment
feasibility changed 47 of 598 starts and zero branching decisions. The more
interesting signal was already in the parent. Large entries on the diagonal
of the inherited primal matrix often picked out hard siblings. On tai25b
they were worse than QPB at predicting who branched, but better at ranking
the gaps of the children that did branch. This suggests a way to choose
which children to probe. A better line or lower total tree CPU remains unproven.

## Matched starts

Use [the small recipe](../order/demo.par), verified QAPLIB objective cutoff,
one thread and no symmetry reductions. Reproduce the four [tai20b root
lines](../warm/) through depth one and both [forced orders](../order/)
on three instances through depth two. Stop at the target depth after
deciding whether each node branches. Each regular run matches its archived
complete tree through that depth, including bounds, outcome and fanout.

For each target keep the upstream decisions, QPB, dual start and cut pool
fixed. The second run changes only the target primal initializer. Alternate
which arm runs first across the ten cases. For a fixed cell r, write
m = Y[r,r] for the diagonal mass in the parent's saved warm state. Score the
two proposed vectors on the surviving cells k before either child solve.

* R uses the restricted vector Y[0,k].
* C uses Y[r,k] / m when m is at least 0.05. Below 0.05 it uses the same
  vector as R. The two starts can still differ in the lifted block. C
  sets its diagonal to the new vector and rescales the off-diagonals.
* Both vectors are clipped to [0,1]. Sum the squared deviations of their row
  and column sums from one. Pick R only if its sum is smaller. This uses
  O(n²) work per fixed cell and no child bounds.

| Start | Branches | Children generated | Target node CPU s |
|---|---:|---:|---:|
| Native C | 14 | 217 | 23.451 |
| Always R | 16 | 254 | 24.362 |
| Smaller defect | 14 | 217 | 23.550 |

The third row replays the selected observations at fixed cutoff. Both
measured arms include the scoring work, about 2.8 ms in aggregate for C
using per-call clock readings. Total process CPU across both arms with
prefixes was 86.47 s. These single timings are noisy and omit descendants.
The 598 observations include overlapping paths and lines. Only four
outcomes changed under R. Two closures moved from the cut phase to the
first DNN solve. The other two became branches, including the
[earlier 9:8,6:13 example](../order/path.txt). The feasibility rule chose
C on all four. It also chose C on the reverse path, which still branched.

## Ranking siblings before a solve

Use the same four tai20b lines as a pilot. Take the two rows and two columns
offered by the same width-two root shortlist on each of tai12b, tai15b
and tai25b. Force each line separately with the native start. Compare every
pair of generated siblings where one branches and one closes. The predictor
wins if it rates the brancher harder, with half credit for ties.

| Root | Generated | Branch | Pairs | Lower QPB lookahead | Higher mass | First xbar | Final xbar |
|---|---:|---:|---:|---:|---:|---:|---:|
| tai20b pilot | 80 | 5 | 93 | 41 | 84 | 74 | 84 |
| tai12b | 48 | 4 | 44 | 26 | 43 | 42 | 43 |
| tai15b | 45 | 30 | 28 | 12 | 28 | 28 | 28 |
| tai25b | 100 | 48 | 446 | 443 | 344 | 323 | 330 |

The first xbar comes from row zero of the initial DNN solve and sets the
shortlist here. Final xbar comes from row zero of the saved warm state,
the source available via `cut.xbar = 1`. Mass uses that same state's
diagonal. All three signals are available without extra DNN solves.
The comparison holds the original slates fixed. Enabling the parameter
could change those slates. Root replays verify the mass at every emitted
cell. On tai15b, r14 offered one child and c7 offered fourteen. Excluded
cells receive no credit. A child can occur on both a row and a column.
These pairs are highly dependent, with only three additional roots.

Two exploratory checks clarify the difference.

* Pick up to two children per line. On the three additional roots, mass
  and final xbar each found 18 branchers in 23 picks, first xbar 17 and QPB 15. This is the closest
  comparison to selecting a few probes. On tai25b alone, both QPB and
  mass found eight of eight despite the reversal on all pairs.
* Among two branchers, rank the larger shortfall from the cutoff to the
  best recorded child bound as harder. On tai15b, QPB, mass, first and final xbar
  ordered 92.5, 123, 100 and 116 of 182 pairs correctly. On tai25b they
  ordered 226, 264, 262 and 264 of 353. On its two columns alone mass got
  76 of 90 versus 42 for QPB. This conditions on both siblings surviving.
  It measures neither subtree CPU nor a deployable selection policy.

Additional process CPU was 134.88 s for three root shortlists and their
twelve arms, plus 0.51 s for a tai20b root replay. These are shortened
depth-limited controls. No result here is a tai80b measurement.

## Reproduce

Run from this directory at Cognac solver revision `9069a7a4`. The scripts
use the standard library and the existing temporary DNN build helper in
`../order`. Set `OPENBLAS32_DIR` if the library is outside the environment.

```sh
python3 -IB report.py
out=$(mktemp -d)
python3 -IB replay.py --run "$out"
python3 -IB report.py "$out"
```

The two compressed JSON files hold process CPU, native node trace fields
and parent observations. Each observation gives the path, mass, R and C
defects, squared vector distance and score CPU seconds. The panel also
stores root QPB lookaheads and triples of first xbar, mass and final xbar. The archived panel
uses matching separate root replays for the marginal vectors. Different
linear algebra libraries may change decisions and fail the exact checks.
