# Early certificates with 57 free assignments

[Calls](stress.csv) · [Combined policy costs](stress.txt)

**No child retries triggered.** A33 kept 49 of 57 children and B39
kept all 57, above the ten-child gate. Every parent walk exhausted its
five-million-visit budget without improving the starting bound. The two
parent policies used 12,138,725 visits each, including screens.

| Policy | A33 CPU s | B39 CPU s | Combined CPU s | Open children |
|---|---:|---:|---:|---:|
| Staged | 36.14 | 37.66 | 73.81 | 106 |
| Staged and child retry | 36.14 | 37.66 | 73.81 | 106 |
| Split | 69.67 | 75.68 | 145.35 | 106 |
| Split and child retry | 69.67 | 75.68 | 145.35 | 106 |

This argues against applying the split walk at these early checkpoints.
The test cannot isolate the effect of dimension from the effect of
certificate quality at iteration 10.

These are the two 57-free tai60b snapshots from the [production CP
capture](../../joint/fresh/). A33 has `44:58,43:45,1:33` fixed, B39 has
`44:45,43:58,1:39` fixed. We use the certificate at **iteration 10**
and the best scalar bound reported then. Both start more than a million
units below 608,215,055. The later [depth-three study](../../tai60b/from_root/depth3.csv)
provides the historical branching lines, respectively r6 and r22.
Its 1,000-step CP solves reached different bounds and certificates.

For a stress test we give each of these two early certificates the full
parent and child budgets from the [validation panel](README.md). The
ordinary and split parent walks each get five million visits, every cell
on the line gets 20,000, and a retry receives 500,000 additional visits
if at most ten time out. We run each distinct call once and charge it to
the policies that would use it. Bounds appear to the nearest objective
unit. A completed first stage would gain at least 100,000 on these
inputs. The reported CPU includes integer setup and all screens.
Timing excludes file reads, CP, branching and any further work on open
children. A 57-free early probe is outside the default live probe gate.
This test measures the risk of spending that budget on a weak certificate.

## Reproduction

Use the [fresh input instructions](../../joint/fresh/) to regenerate the
two `.bin` files. The script verifies each SHA-256 against the tracked
metadata. Set `fresh` to that folder. From the repository root, run

```sh
d=experiments/triangle_slack/selective/validation
w=$(mktemp -d)
g++ -std=c++17 -O3 -march=native -Ilatest "$d/panel.cpp" latest/rcbound.C -o "$w/panel"
OPENBLAS_NUM_THREADS=1 python3 -IB "$d/stress.py" "$w/panel" "$fresh" > "$w/stress.csv"
python3 -IB "$d/stress_report.py" "$w/stress.csv"
python3 -IB "$d/stress_report.py" | diff -u "$d/stress.txt" -
```
