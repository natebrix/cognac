# Taillard full solves, December 13

See Sections 7–11 of the research note ([PDF](../note/two-level-reduced-costs.pdf), [LaTeX](../note/two-level-reduced-costs.tex)).
We use **total solver CPU** as the primary measure and record elapsed time separately. Each configuration ran once. CPU totals below include the root. Summing times from the node trace omits a little driver overhead.

## Post-CP search on tai60b

The two-level search after cutting planes (CP) reduced total CPU from 1,088.25 to 92.41 hours and nodes from 99,947 to 1,035. Every retained node has the same ordered fixing history as a node in the original tree. The 173 retained branches all chose the same lines. Solver revisions and host assignments differed, so the CPU ratio includes those effects.

## Separating the two post-CP searches

All ten Mac solves used eight workers and one BLAS thread per worker. Each run began one unit above the published optimum with no guide. The baseline used the tai50b CP policy, each instance’s combined region file and a final DNN depth of $n-2$. Parent search used up to 5 million visits per node. Screening used up to 20,000 visits per child. The last row added a 100,000-visit test at each eligible frozen exit.

| Configuration | tai35b CPU s | tai35b nodes | tai40b CPU s | tai40b nodes |
|---|---:|---:|---:|---:|
| CP | 2,775.7 | 996 | 2,951.3 | 686 |
| Parent only | 2,060.8 | 422 | 746.0 | 41 |
| Screen only | 2,220.8 | 179 | 2,005.8 | 50 |
| Both | 1,868.7 | 148 | 586.2 | 14 |
| Both plus frozen | 1,901.3 | 148 | 577.4 | 14 |

On tai40b, adding parent search to screening removed 36 nodes accounting for 1,414.61 CPU seconds in the screening run. Adding screening to parent search removed 27 first-solve leaves. With both active, the solver returned the optimum at depth one with 39 free assignments.

The screen-only run at the same node used 10,328 total visits, below the budget for a single child. It kept one child. These historical traces do not record the reason each child survived or any permutation discovered by screening. A [matched Linux replay](../../../triangle_slack/child_witness/) subsequently verified that both switch settings found the minimizing permutation on that input. Adopting it closed the last child. The same study tested a CP exit at 1,000 iterations.

## Frozen exit on tai60b

A check at the end of the warm solve with inherited cut multipliers fixed proved 125 of 569 nodes before CP. The same 1,035 ordered fixing histories remained. Total CPU fell from 92.41 to 80.86 hours. Those 125 nodes account for 9.85 hours of the observed reduction. The build also incorporated residual-norm and projection optimizations.

Skipping checks when the frozen gap exceeded 0.05% of the absolute cutoff would have saved 332.64 CPU seconds but missed five proofs. For each depth, take the smallest $k$ historical time differences among successful nodes, where $k$ is the number of successes the rule would lose there. This gives a conservative total of 1,440.12 seconds for the five nodes without assuming their identities. We keep the check ungated on this instance.

## Live tests on tai60b

The [full comparison](../late/README.md#full-solve-comparison) adds
[tai60b-live](../../../../infra/phase1/runs/tai60b-live/) to the three
earlier cloud runs. Live checks closed 143 nodes early on the same tree,
including one exact incumbent at CP step 750. Total CPU dropped another
9.13 hours. The audit below also checks this run.

## Reproduce the checks

Run from the repository root with Python 3. The scripts use only the standard library and read local data. They check node traces, rescore permutations with the integer QAPLIB matrices and reproduce the comparisons. They do not replay individual numerical certificates.

```sh
set -o pipefail
d=experiments/admm_loop/early_rc/dec13
python3 -I "$d/tai60b-tree-audit.py" | diff -u "$d/trees-check.txt" -
python3 -I "$d/audit-tai.py" "$d/laptop-data.zip" | diff -u "$d/laptop-check.txt" -
python3 -I "$d/audit-frozen.py" | diff -u "$d/frozen-check.txt" -
```

* The raw cloud records are [tai60b-261205](../../../../infra/phase1/runs/tai60b-261205/), [tai60b-rc](../../../../infra/phase1/runs/tai60b-rc/) and [tai60b-frozen](../../../../infra/phase1/runs/tai60b-frozen/). The [gap summary](../../../../infra/phase1/runs/tai60b-frozen/frozen.txt) gives counts by depth. Individual pre-probe scores are absent from the archive. The optional estimate from the old first bound agrees with those counts, but a retry can replace that bound, so individual identities remain inferred.
* [Laptop summary](summary.csv) gives solver totals and elapsed times. [Laptop data](laptop-data.zip) contains the archived parameters, node, DNN and RC traces, summary and solutions. Fixings in the traces are zero-based. Each saved solution is one-based. All data members are byte-identical to those from `tai-rc-yxvpc3f1.zip` (original SHA-256 `21fa997c5ba906d32c69c0659a57224a3e5da706491445cd33e78f9438b8e914`). The launcher is stored separately to keep the archive data-only.
* To repeat the ten solves, copy [the original launcher](tai-overnight.py) outside the checkout. In a clean checkout at `f9bdf6e5`, run `make solver` and then `caffeinate -i python3 -I /path/to/tai-overnight.py` on macOS. It writes a fresh directory and ZIP beside the script. Allow 7½ hours. It sets a soft per-run limit of 75 minutes. Different hardware or BLAS versions may affect both timing and the search tree.
* To rebuild the PDF, run `pdflatex -halt-on-error two-level-reduced-costs.tex` twice in the [note directory](../note/).
