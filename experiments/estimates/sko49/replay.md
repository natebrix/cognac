# Recovering the original sko49 draws

[The December 17 estimate](../../../infra/phase1/runs/sko49-est-rc/readout.md) finished.
Its 3,305 units sampled 9,443 of 61,100 open starts. It projected 30,189 CPU
hours remaining. The solved prefix of 2,918 CPU hours is still paused.

A drain discarded all work from a partial unit. Its next attempt changed
both the starting sample and the random path through its survivors. A long
draw had more exposure to a Spot interruption, so the merged sample could
favor smaller trees. For instance, the 28 retried units containing only
depth-three starts selected 40 of their 119 starts from the initial seeds.
The final attempts selected nine, with 20 empty units. The costs of the lost
draws are unknown. The direction of the correction in this run is open.

## Replay

Use a different run name and the original estimate's seed namespace.
Every attempt of a unit now uses the same random seed, CRC32 of the old
run name, slash, unit ID and the literal suffix `/1`. The attempt still
identifies each lease and each output directory. Wall budgets can change
how many paths finish after the minimum.

The [spec](../../../infra/phase1/specs/sko49-est-rc-replay.spec) keeps the
solver, incumbent, warm inputs and sampling rules of the original run.
It requests two 48-slot Spot workers and an on-demand coordinator with
seven solver slots. The fleet limit is 60 hours. A long interrupted unit
will restart on the same draw. Keep the source paused until collection.

```bash
git switch research/triangle-slack &&
git pull --ff-only origin research/triangle-slack &&
infra/phase1/start.sh --spec infra/phase1/specs/sko49-est-rc-replay.spec
```

The coordinator checks the paused frontier against the completed estimate.
It copies the first-attempt records of 3,030 units, including empty samples.
Only the other 275 units are queued. Each starts over with the original
unit order and first seed. The previous merged attempts for those units
cost 426.6 CPU hours, which may underestimate recovery cost. Cached units
have zero new cost in units.tsv. Their measured times remain in the JSON
records and contribute to the estimator statistics. The replay readout
also shows CPU spent on newly merged attempts. Neither measure includes
discarded attempts or fleet idle time.

## Collection

Use the estimate collector. Read the new run by its own name. The original
solve and its first estimate remain available under their original names.

```bash
r=sko49-est-rc-replay
infra/phase1/collect.sh "$r" &&
cat "infra/phase1/runs/$r/estimate.txt"
```

Wait for all 3,305 units before interpreting the new estimate. Check for
61,100 open starts, zero pending units and 3,030 reused units. The sampled
count can change. Compare the top starts, the two depth-two prefixes
`45:1,27:0` and `45:0,27:1`, continuation counts at depths 7–9 and the
unit jackknife. The largest original draw was uninterrupted. If it still
dominates, measure all 75 directly open depth-three children of these two
parents separately with four fresh dives per surviving start. Do not add
that subtotal to the same children's weighted estimate.
