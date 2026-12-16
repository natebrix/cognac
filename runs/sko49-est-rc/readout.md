# sko49-est-rc

**PART-WAY**: the estimate's dives run sko49-est-rc-dives is running, 3171 of 3305 dives units merged

- PART-WAY: 134 of 3305 dives units not merged; their open nodes are imputed, depth by depth, from the merged units' (8% of the rest's CPU)
- SLOW PENDING: 56 pending units have run longer than 90% of the merged ones took (2057 s): a unit runs long when its open nodes branch, so these likely hold the large subtrees, and the imputation stands in for them with small ones: read the estimate as a floor until they merge
- GAP: 5 open nodes of pending units are at depths no merged unit has open nodes at yet (depth 2: 5): not counted, so the estimate is low by their share until one is merged
- SETUP-BOUND: bounding the sampled open nodes took 538.7 CPU h, the dives 98.9 CPU h (sample fewer, or by depth: QAP_EST_SAMPLE_DEPTHS)

## The run

| | |
|---|---|
| problem | sko49t.dat -s SYM/sko49t.sym |
| params | sko49_rc_both.par |
| incumbent | 23388.0 |
| slots | 295; units of 1200.0 CPU s, traced |
| created | 2026-12-16 02:45 UTC |
| status | paused |
| estimate | dives run sko49-est-rc-dives: a0.03, sample 1.0 (unif), QAP_EST_MIN_DIVES=2, QAP_EST_SAMPLE_DEPTHS=2:1,3:0.15,4:0.25,5:0.03,6:0.03,7:0.03,8:0.03,9:0.03,10:0.03,11:0.03,12:0.03 |

## The work

| | |
|---|---|
| wall | 14 h 10 min |
| nodes | 238,428 (238,427 DNN, 218,152 DNN-fathomed) |
| CPU | 2,917.8 h |
| units | merged 14078, queued 3305 |
| status written | 2026-12-16 16:55 UTC |

## The estimate

```
PART-WAY: 134 of 3305 dives units not merged; their open nodes are imputed, depth by depth, from the merged units' (8% of the rest's CPU)
SLOW PENDING: 56 pending units have run longer than 90% of the merged ones took (2057 s): a unit runs long when its open nodes branch, so these likely hold the large subtrees, and the imputation stands in for them with small ones: read the estimate as a floor until they merge
GAP: 5 open nodes of pending units are at depths no merged unit has open nodes at yet (depth 2: 5): not counted, so the estimate is low by their share until one is merged
SETUP-BOUND: bounding the sampled open nodes took 538.7 CPU h, the dives 98.9 CPU h (sample fewer, or by depth: QAP_EST_SAMPLE_DEPTHS)
done so far: 238,428 nodes, 2,917.8 CPU h
estimated rest: 435,126 nodes (5-95%: 398,142 to 472,412), 4,071.6 CPU h (3,766.0 CPU h to 4,392.7 CPU h)
estimated tree: 673,554 nodes (5-95%: 636,570 to 710,840), 6,989.4 CPU h (6,683.9 CPU h to 7,310.6 CPU h)
8922 open nodes (189 with children that branch), 379 dives in 189 of them, deepest dive node at depth 8; estimator 637.6 CPU h
8,922 of the 58,454 open nodes sampled (each weighted 1/pi)
jackknife over units: standard error 18,455 nodes, 155.6 CPU h
the largest dive makes 1% of the rest's CPU, the 10 largest 5%; 0 of 189 dived open nodes got one dive; estimator CPU: setup 538.7 CPU h, dives 98.9 CPU h
dives going deeper, by depth (reached, went on): 4: 184/184, 5: 369/198, 6: 208/20, 7: 20/1, 8: 1/0


(nodes at depth 46 are in the solve's own part; the dives reached depth 8)
```

| depth | nodes done | nodes estimated, rest | CPU h done | CPU h estimated, rest |
|---|---|---|---|---|
| 0 | 1 | 0 | 3.16 | 0.00 |
| 1 | 10 | 0 | 17.79 | 0.00 |
| 2 | 310 | 0 | 222.60 | 0.00 |
| 3 | 9,477 | 2,287 | 655.80 | 209.02 |
| 4 | 145,406 | 104,724 | 1,530.98 | 1,660.35 |
| 5 | 78,072 | 216,909 | 456.89 | 1,423.35 |
| 6 | 4,655 | 64,114 | 26.86 | 384.86 |
| 7 | 301 | 12,291 | 2.15 | 62.31 |
| 8 | 113 | 1,147 | 0.91 | 5.03 |
| 9 | 34 | 0 | 0.23 | 0.00 |
| 10 | 13 | 0 | 0.13 | 0.00 |
| 11 | 1 | 0 | 0.03 | 0.00 |
| 12 | 1 | 0 | 0.03 | 0.00 |
| 13 | 1 | 0 | 0.02 | 0.00 |
| 14 | 1 | 0 | 0.02 | 0.00 |
| 15 | 1 | 0 | 0.03 | 0.00 |
| 16 | 1 | 0 | 0.02 | 0.00 |
| 17 | 1 | 0 | 0.02 | 0.00 |
| 18 | 1 | 0 | 0.04 | 0.00 |
| 19 | 1 | 0 | 0.01 | 0.00 |
| 20 | 1 | 0 | 0.02 | 0.00 |
| 21 | 1 | 0 | 0.02 | 0.00 |
| 22 | 1 | 0 | 0.01 | 0.00 |
| 23 | 1 | 0 | 0.01 | 0.00 |
| 24 | 1 | 0 | 0.01 | 0.00 |
| 25 | 1 | 0 | 0.01 | 0.00 |
| 26 | 1 | 0 | 0.00 | 0.00 |
| 27 | 1 | 0 | 0.00 | 0.00 |
| 28 | 1 | 0 | 0.00 | 0.00 |
| 29 | 1 | 0 | 0.00 | 0.00 |
| 30 | 1 | 0 | 0.00 | 0.00 |
| 31 | 1 | 0 | 0.00 | 0.00 |
| 32 | 1 | 0 | 0.00 | 0.00 |
| 33 | 1 | 0 | 0.00 | 0.00 |
| 34 | 1 | 0 | 0.00 | 0.00 |
| 35 | 1 | 0 | 0.00 | 0.00 |
| 36 | 1 | 0 | 0.00 | 0.00 |
| 37 | 1 | 0 | 0.00 | 0.00 |
| 38 | 1 | 0 | 0.00 | 0.00 |
| 39 | 1 | 0 | 0.00 | 0.00 |
| 40 | 1 | 0 | 0.00 | 0.00 |
| 41 | 1 | 0 | 0.00 | 0.00 |
| 42 | 1 | 0 | 0.00 | 0.00 |
| 43 | 1 | 0 | 0.00 | 0.00 |
| 44 | 1 | 0 | 0.00 | 0.00 |
| 45 | 1 | 0 | 0.00 | 0.00 |
| 46 | 1 | 0 | 0.00 | 0.00 |
