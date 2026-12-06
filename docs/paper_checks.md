# Checks for the solver paper (Dec 5, 2026)

The solver paper's verification paragraph (`docs/solver_paper/sec6_results.tex` on `claude/solver-paper`) has a
todo before submission. This note answers the parts that need no new run: the trees, tai60b's second solve and
the final leaves. The nug30 row from 6,126 is being run as `nug30-261206` (`infra/phase1/specs/nug30.spec`).

## The trees: no node without a parent, no unit missing

`tools/tree_check.py` reads a run's per-node trace (`infra/phase1/runs/RUN/nodes.txt.gz`). For each node but the
root, it finds the branched node whose fixes are its own less one pair. It also checks that no node appears twice
and that every branched node has exactly as many children as the trace says it made (the trace's kids field,
after column elimination). A unit the coordinator lost would show up as a branched node short of children. The
check catches one node dropped from tai50b-261116's trace.

| run | records | nodes (`results.txt`) | discarded (P) | no parent | twice | short of children | from |
|---|---:|---:|---:|---:|---:|---:|---|
| tai50b-261116 | 8,225 | 8,216 | 9 | 0 | 0 | 0 | the trace |
| sko42-261120b | 128,540 | 128,431 | 109 | 0 | 0 | 0 | the trace |
| tai60b-261117 | 331,154 | 331,149 | 5 | 0 | 0 | 0 | the trace |
| tai60b-261205 | 99,947 | 99,947 | 0 | 0 | 0 | 0 | the trace; the published tree agrees |
| tho40-261122 | 2,720,525 | 2,720,424 | 101 | 0 | 0 | not checked | the published tree |
| wil50-261126 | 3,269,975 | 3,269,588 | 387 | 0 | 0 | not checked | the published tree |

- **The published tree** is the coordinator's own tree (`coord/tree.py`), and its `meta.json` holds the counts.
  It was final for all three runs: tho40 on Nov 23 at 15:47 Pacific, wil50 on Dec 1 at 12:26, and tai60b-261205
  on Dec 5 at 16:04. In all three it counts 0 orphans, 0 duplicates and 0 missing units.
- **The child counts for tho40 and wil50** need their traces, which are not in the repository.
- **Records and nodes:** in every run the records are the run's nodes plus its P records, exactly. P records are
  nodes discarded without a bound after the incumbent improved; each has a branched parent in the tree.
- **wil50's 387 discarded nodes**, inferred in the paper, are the 387 P outcomes on its published tree.

## tai60b's second solve (tai60b-261205)

tai60b-261205 differs from tai60b-261117 in one setting: the last row of `tai60b.par` uses rule 9 where it used
rule 2. Both runs branch by rule 9 through depth 6. Compared node by node from the traces:

| depths | 261117 nodes | 261205 nodes | in common | 261117 CPU h | 261205 CPU h |
|---|---:|---:|---:|---:|---:|
| 0-7 | 12,449 | 12,449 | all, with the same bounds and outcomes | 346 | 326 |
| 8 | 5,141 | 5,141 | 48 | 182 | 109 |
| 9 and below | 313,559 | 82,357 | none | 3,069 | 653 |

- **Depths 0-7:** the same nodes, with the same QPB, DNN and cut-phase values to the four decimals the trace
  prints, and the same outcomes. The CPU difference there is timing alone.
- **Depth 8:** each run has 97 branchings at depth 7, with 53 children each. Rule 2 and rule 9 choose differently,
  so only 48 nodes at depth 8 are the same.
- **Below depth 8:** no node in common.

As a check, the second solve repeats the first through depth 7 and is independent below it. Below depth 7 lie 96%
of tai60b-261117's nodes and 90% of its CPU. The todo asks for "another row at the root or another family of
regions", and this run does not meet that at the top of the tree.

The identical values at 12,449 nodes also bear on the todo's statement about code versions. The bounding code at
Dec 5's commit (73e2f382) gave the same bounds as tai60b-261117's two commits (316361fc, and 8df95737 after the
coordinator was replaced) at every node of depths 0-7. The trace does not say which of those nodes were bounded
after the replacement.

The rule's effect, for the paper's rule 9 paragraph: 99,947 nodes against 331,149, and 1,088 CPU h against 3,597.
That is 3.3 times fewer, all of it below depth 7.

## The final leaves

Each run that found the best known value did so at one enumerated leaf (outcome E). That leaf's fixed locations
agree with QAPLIB's published permutation (`QAPSOLN/*.sln`) in every location:

- **tai50b-261116 and tai50b-261202-r9:** 47 of 47.
- **tai60b-261117 and tai60b-261205:** 57 of 57.

The remaining three locations were enumerated. These are runs on instances without a symmetry file. On the grid
instances, the leaf can be an image of the published permutation under the grid's symmetries.

The whole permutation each run found is in the coordinator's `incumbent.json` (`coord/coordinator.py`,
`_candidate`). The coordinator checks its objective value against the instance before accepting it. `collect.sh`
fetches this file from Dec 5 on. For earlier runs, fetch it from the laptop:

```
cd ~/dev/cognac
B=qap-coord-$(aws sts get-caller-identity --query Account --output text)-eu-north-1
for r in tai50b-261116 sko42-261120b tai60b-261117 tai60b-261205 tho40-261122 wil50-261126; do
  aws s3 cp --only-show-errors s3://$B/runs/$r/incumbent.json infra/phase1/runs/$r/incumbent.json
done
```
