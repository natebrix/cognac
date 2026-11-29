# An estimate beside a run's progress on the website: design note (Nov 28 2026)

Status: a design to iterate on after wil50; nothing here is built. Nathan, Nov 28: "how to overlay an
estimate with the run progress on the website, without making things too cluttered."

## Why

wil50-261126 ran against `wil50-est-261124`: 10,145 CPU h (5-95%: 7,013 to 14,443), 1.02 million nodes.
By Saturday afternoon (56 h of wall) it had used 13,523 CPU h with 246,000 nodes still open, and a
projection from its own per-depth rates put the whole tree near 17,500 CPU h, rising about 700 CPU h
with every four hours of work. None of that was on the run page; it took the check-ins to see it.
What told the most was a table by depth-1 subtree: of the 14 branched, the 7 closed were the small
ones (under 1% of the work), and the open 7 held 95% of it, each at 1.0 to 3.6 times the estimate's
share (21:20: 2,499 CPU h against an estimated 7% of the rest). The finish is set by the last big subtree,
which no page showed.

## What the page shows (in order of value; each optional, all quiet by default)

1. **One line under the run's meta line**, only when the run names an estimate:
   `13,523 CPU h of an estimated 10,145 (7,013-14,443) · wil50-est-261124, without depth-1 strong branching`
   with a thin bar: the run's CPU as the fill, the estimate's 5-95% range as a shaded band, the centre as a
   tick. An overrun reads at a glance; nothing else changes.
2. **Ticks in the tree-by-depth view.** At each level, a hairline on the existing node and time bars
   (log scale) where the estimate puts that level's total (done + rest). No new column; the legend gains
   one entry, "estimate".
3. **"Where the work is", on the Tree tab** (folded by default): the depth-1 subtrees, one row each:
   CPU so far, the estimate's share, open or closed, CPU per hour over the last few publishes. Sorted by
   CPU; the closed ones collapse into one row ("7 closed, 213 CPU h"). For most runs this is the panel
   that says when the run ends.
4. **The projected total in the existing chart over time** (nodes and open nodes from history.json): a
   third series, the run's own projection (done + the open nodes' expected subtrees), with the estimate's
   band behind it. Its drift is the warning; while open nodes rise it is a lower bound, and the label says so.

Not shown: per-node estimates, dives, the estimator's diagnostics. They stay in the estimate's own readout.

## Data

**The estimate.** A dives run's `estimate.json` (written by `coord/dives.py`, collected into
`infra/phase1/runs/EST/`) already holds what 1 and 2 need: `total` (nodes, cpu, both 5-95%) and `by_depth`
(done and rest nodes and CPU per level). For 3, the rest split by depth-1 subtree: each stratum's estimate
added to its first fix's subtree (from `dives/dives.jsonl.gz`, as `experiments/wil50_sb`'s predict.py did
for wil50's shares), done CPU from the source run's node trace the same way.

**The link.** A run records its estimate: `ESTIMATE_FROM=EST` in `runs/RUN/recipe.sh` (start.sh asks for
it, defaulting to the newest dives run of the same problem), with the two params files' names and hashes.
When the hashes differ the line says so ("without depth-1 strong branching": a short note from the
recipe's comments, or just "another recipe").

**The run.** `status.json` and `history.json` (coord/publish.py) have CPU, nodes and open nodes by depth;
a `--trace` run's root shard (`tree/0.json`) has every depth-1 subtree's size and CPU, and
`nodes.subtrees_by_depth` the closed counts.

**Publishing.** The coordinator publishes a trimmed copy of the estimate beside the run's bundle,
`public/runs/RUN/estimate.json`: totals, by depth, by depth-1 subtree, the estimate's run name, recipe name
and hash, date. Written once at init (from the store, where the dives run left it), so the site needs
nothing from the repository and a run without an estimate simply has no file. The projection (4) and the
subtree rates (3) are computed by the coordinator at each publish and added to `status.json`
(`projection: {total_cpu, open_cpu, method}`, `subtrees: [{fix, cpu, nodes, closed}]`), not by the
browser: the page stays a reader.

## Site (brixius-web)

- `lib/qap/live.ts`: read `estimate.json` when `status.files.estimate` names it; types for `projection`
  and `subtrees`.
- The run page (`app/projects/qap/[run]/page.tsx`): the line in 1 under the meta line; nothing when there is
  no estimate.
- `components/bnb-levels-view.tsx`: the ticks in 2 (a prop, the estimate's levels; drawn only when given).
- `app/projects/qap/_components/tree-tabs.tsx`: the panel in 3, above the viewer, folded.
- `app/projects/qap/_components/charts.tsx`: the third series and the band in 4.
- Tests in `lib/qap/tests/`: the overrun line's numbers, a run without an estimate unchanged.

## Open questions

- Which estimate when there are several (a dives run per recipe)? The newest, or the one the recipe's
  comments cite; a run could name it explicitly.
- The projection's model is crude (per-depth averages of nodes done so far, children as
  (1 - fathom) x free facilities). It ran low all through wil50-261126. Better: per depth-1 subtree, or
  calibrated on finished runs (tho40-261122, sko42-261124). Until then, show it only once open nodes fall.
- Finished runs: keep the overlay (estimate against the actual) as the record of how good the estimate was.
  That comparison belongs in the readout too.
- The catalog page: one more column (actual / estimate) or nothing. Probably nothing.
