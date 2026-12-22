# A new cost estimate for sko49

**Size the tree under the intended solve settings before spending more
cloud time tuning live probes.** This is a proposed experiment. There
is no new sko49 estimate yet.

## How much room is there?

* On [sko42](../../triangle_slack/probe_budget/next/sko42.md), all
  failed adaptive walks together cost 2.60 CPU hours, 1.21% of the
  solve. The least promising shallow group cost 0.98 hours in misses,
  or 0.46%. These are gross savings if we identify misses perfectly
  and keep every proof at its current step. They do not bound the
  potential of a new proof that changes the tree.
* The [old sko49 study](../../../docs/next_runs.md) assigned about
  91% of CPU to depth five and deeper, excluding imputation. On sko42
  that part of the tree took 1.27% less CPU with adaptive probes, or
  5.46% less after the DNN speed adjustment. Weighting both parts of
  sko42 by the old 9/91 split yields a hypothetical saving of 0.70%
  raw or 4.91% adjusted. Neither is a forecast. The instances can
  differ at the same depth and the old deep sample was thin.
* Changing branching lines could have a larger effect. Take parents
  from depth three on with final child count above 36% of free
  assignments. The threshold comes from the [retry study](../../triangle_slack/selective/threshold/p36.md)
  and serves only to describe width. Direct terminal children cost
  6.69 CPU hours on tai60b (11.4% of the trace) and 69.10 hours on
  sko42 (33.4%). Saving a tenth of that would yield 1.1% and 3.3%
  gross. The upside from steering away from whole difficult subtrees
  remains unknown. The [two changed tai60b lines](../../triangle_slack/probe_budget/next/tai60b.md)
  together saved 0.75 hours in one comparison that also changed CP.
  We would need a paired test on expensive parents to attribute it.

## Estimate design

The [December 4 run](../../../infra/phase1/runs/sko49-est-261204/readout.md)
read 65,871 CPU hours under an older recipe. Its reported 5th and 95th
percentiles were 42,688 and 105,030. Thirteen units were still missing.
One depth-four start contributed 17,684 CPU hours after inverse probability
weighting. That uncertainty is larger than the measured tuning effects.

Use a **fresh, resumable solve**. A second set of dives from the old
pause would inherit the old branching and bounds. The [new recipe](../../../infra/phase1/recipes/sko49_rc_both.par)
uses the December 9 sko49 settings plus automatic RC precision and the
two-sided 20,000-visit child screen tested on sko42. Live probes stay
off. It uses sko49t, its symmetry file, the solution guide and an initial
incumbent of 23,388. No solver defaults change.

The [spec](../../../infra/phase1/specs/sko49-est-rc.spec) uses Cognac's
[distributed estimate flow](../../../coord/dives.py) and
[weighted survivor dives](../../../latest/estimate.C), the same
`a0.03` variant used for the December 4 estimate. This variant bounds
all children, accounts for terminal ones exactly and continues down
one branching child using inverse probability weights. The earlier
[wil50 comparison](../README.md) shows why single-child `k1.5` dives
can miss the work deep in a grid tree.

* Solve for 12 hours of coordinator wall following root initialization.
  Units with remaining depth-two work get priority over deeper ordinary
  units via `--large-depth 2`. Eleven of the thirteen outstanding units
  last time contained depth-two starts. The pause is time-based, so
  shallow work may still remain.
* Keep all starts through depth two, 15% at depth three and **25% at
  depth four**, up from 10%. Keep 3% at depths 5–12. Unlisted depths
  default to full inclusion. A sampled depth-four start now represents
  four starts instead of ten. Two dives minimum for starts with
  survivors. The 900 seconds per unit is a soft target after setup.
* The old run spent 2,295 CPU hours on reusable solve work and 1,645
  on estimation. Scaling only the depth-four sample on that merged
  frontier gives 2,254 estimator hours, an additional 609. Actual
  cost depends on the new frontier, depth mix, long units and timing.
  Worker rental also includes idle capacity.
* Use six 48-vCPU Spot workers (288 vCPUs) and a separate 8-vCPU
  on-demand coordinator. The 60-hour fleet limit allows for long dives.
  More workers help little once only a handful of units remain.
  Automatic conversion to a full solve is disabled. The solved prefix
  remains usable if we resume with this recipe.

## Run and assess

From the repository root on the launch machine, the following command
prompts for confirmation before starting paid instances.

```bash
git switch research/triangle-slack &&
git pull --ff-only origin research/triangle-slack &&
infra/phase1/start.sh --spec infra/phase1/specs/sko49-est-rc.spec
```

Collect the estimate with the ordinary collector. The full-solve
`finish.py` expects a finished proof.

```bash
infra/phase1/collect.sh sko49-est-rc
cat infra/phase1/runs/sko49-est-rc/readout.md
```

Check that the dives finished and all units merged. Inspect the
jackknife error, concentration in the largest starts and continuing
dives at the deepest costly levels. A partial estimate or a result
dominated by a single start warrants more sampling before committing
to a long solve. Use the largest contributing parent groups as targets
for branching experiments if the solve is still too expensive.

Reproduce the [historical arithmetic and recipe checks](refresh.txt)
with a built `latest/bnbdrv` and no cloud access.

```bash
d=experiments/estimates/sko49
python3 -IB "$d/refresh.py" | diff -u "$d/refresh.txt" -
```
