# Can a warm geographic group actually save CPU?

## tai80b, full Mac root, column 25

**Keep row 6.** [The Mac pair](c25.json) used the [saved wide root](../full.zip).
The frontier, 32-bit warm token and diagnostic source hashes match. Both
probes retained the same 11,669 cuts and ran for 200 steps. The inherited
bound after RC was 801,960,631. The cutoff was 818,415,043.05.

| 20-row restriction | Bound | Gain over parent | Gap recovered | Still short | Members proved | CPU s | Wall s |
|---|---:|---:|---:|---:|---:|---:|---:|
| Two geographic components | 803,819,313 | 1,858,682 | 11.30% | 14,595,730 | 0 | 370.64 | 374.51 |
| Lowest marginal mass | 802,362,827 | 402,196 | 2.44% | 16,052,216 | 0 | 386.79 | 388.78 |

The geographic lower bound was 1,456,486 higher. Even the best member
bound, at 6:25, fell 14,550,687 short. Testing both cost 757.43 CPU s
with zero pruning. A group bound applies only to its members. Neither
result raises the bound on the unrestricted root. There is no unmasked
200-step continuation here to isolate the effect of extra iterations.

The groups share rows 3, 4, 5, 6, 7, 9, 11 and 12. All eight member
bounds are higher in the geographic group by 1.454M–1.488M. Each
member inherits its group's bound, so those differences largely repeat
the same group advantage. The comparison of these two particular sets
also mixes membership and geography.

An example explains why marginal rank can be misleading. The control
includes row 29. Swapping rows 13 and 29 of permutation 10,557
(one-based line in the [pool](../c7-pool.txt.gz), zero-based rows)
gives a feasible solution at 29:25 only **817,340** above the reference.
The smallest excess found for the two [geographic components](group_geometry.md)
was **29,133,386**. These are attained objectives. They establish
neither the constrained optima nor how quickly a lower bound should rise.
The Mac launcher computed the marginal ranking locally. The JSON
records its selection but omits the full warm matrix.

## tai40b, after the existing row screen

The smaller-gap follow-up reuses the [archived root](../../child_witness/tai40b-warm-root.zip).
It was worth testing because its gap was only 0.168%, and it records
exactly which children survived on the solver's chosen row. The saved
policy has a 20,000-visit child screen and no parent RC search. This is
an exploratory case with previously known outcomes.

Cognac selected row 23. After RC, 13 of 40 labels remained. Apply the
same [row rule](README.md#small-root-experiments) as on the smaller
instances. The components at one tenth of the distance diameter are
0–8, 9–15, 16–27 and 28–39. For each surviving label, sum its marginal
mass in each component. Keep labels whose maximum lies outside the
component of row 23. This picks labels 18, 21, 27 and 29 without
using a known permutation. The other screens use the four, six or
twelve smallest row marginals among the 13 survivors.

| Alternative screen | Size | Steps | Bound minus cutoff | Proved | CPU s |
|---|---:|---:|---:|---:|---:|
| Geographic | 4 | 193 | +22,519 | 4 | 37.96 |
| Same size by marginal | 4 | 200 | −119,330 | 0 | 37.56 |
| Lower half by marginal | 6 | 200 | −141,812 | 0 | 38.76 |
| All except largest marginal | 12 | 200 | −739,576 | 0 | 38.85 |

Each [request](tai40b/arms.txt) started from the same parent with 3,346
cuts. These [four exploratory probes](tai40b/probes.txt) ran concurrently
with one BLAS thread per process. They are alternatives. Running all
four would cost about 153 CPU s to prove the same four children.

### How much CPU did the successful proof displace?

In a separate **serial** replay we processed exactly those four
[ordinary children](tai40b/direct.node), then repeated only the
[geographic proof](tai40b/serial.txt) from the unchanged saved parent.
One Linux worker and one BLAS thread, same build and machine.

* All four children closed in the [first DNN phase](tai40b/direct.dnn),
  using 141, 55, 65 and 90 iterations. Node CPU totaled **52.54 s**.
* The repeat group bound agreed with the original through all recorded
  digits. It needed 193 iterations and **33.20 s** of CPU in the bound.
* The difference is **19.34 CPU s (36.8% of these four children)**.
  This excludes group selection, process startup, root and other children.
  One serial pair gives a local comparison. It cannot establish a
  percentage for the full solve or for a new policy that will also miss.

This case keeps Cognac's original line and the other nine assignments
intact. It supports testing one geographic packet **after** the usual
screen on an already promising line. The two roots differ in size,
convergence, line orientation and surviving domains. They do not identify
a gap threshold. There is no evidence here for a root switch on tai80b
or for adding a persistent group node to the distributed search.

## Reproduction

Run `python3 -I experiments/triangle_slack/tai80b/grouped/audit.py` from
the checkout for both records. It checks the recorded hashes against the
wide root, recomputes the control witness, reconstructs the tai40b groups
from Y and verifies the traces and CPU arithmetic. It does not regenerate
the numerical certificates. See the [Mac procedure](README.md#replaying-the-pair-on-the-original-mac)
for the original c25 probe.

For the serial tai40b comparison, use the [same scratch build](README.md#reproducing-the-small-study)
through the two make commands. From that scratch directory with `d`
still pointing to the checked-out grouped directory, run the following.
The archived root predates the build. The override allows its old settings
record to be read with the archived child parameter file.

```bash
unzip -q "$d/../../child_witness/tai40b-warm-root.zip"
p="$PWD/tai40b-warm-root"
python3 -I - "$d" "$p" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).parents[3] / 'bench'))
from parallel import State
p = Path(sys.argv[2])
s = State(p / 'root.state')
s.zero_stats()
keep = [(x, w) for x, w in s.nodes if int(x.split()[28]) in (18, 21, 27, 29)]
assert len(keep) == 4
s.write(str(p / 'geo-in.state'), nodes=keep)
PY
solver="$PWD/latest/bnbdrv"
# The region list is read relative to the original latest directory.
(cd "$d/../../../../latest" &&
  QAP_DNN_WARM_DIR="$p/warm" QAP_NODE_TRACE="$p/direct.node" QAP_DNN_TRACE="$p/direct.dnn" \
  "$solver" -p "$p/child.par" --allow-settings-change -r "$p/geo-in.state" \
  -d 1 -o "$p/direct.state" ../qaplib/tai40b.dat)
head -1 "$d/tai40b/arms.txt" | ./group_probe qaplib/tai40b.dat "$p/root.state" 637250948.05
```

For all four alternatives use the complete `arms.txt` as input. The
recorded concurrent comparison ran one invocation per line. CPU can
differ under contention.
