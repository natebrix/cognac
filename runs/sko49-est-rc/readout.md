# sko49-est-rc

**PART-WAY**: the estimate's dives run sko49-est-rc-dives is running, 3275 of 3305 dives units merged

- PART-WAY: 30 of 3305 dives units not merged; their open nodes are imputed, depth by depth, from the merged units' (4% of the rest's CPU)
- SLOW PENDING: 30 pending units have run longer than 90% of the merged ones took (2619 s): a unit runs long when its open nodes branch, so these likely hold the large subtrees, and the imputation stands in for them with small ones: read the estimate as a floor until they merge
- SETUP-BOUND: bounding the sampled open nodes took 714.3 CPU h, the dives 188.7 CPU h (sample fewer, or by depth: QAP_EST_SAMPLE_DEPTHS)
- DEEP TAIL: 7% of the dives at depth 7 went deeper, where few dives reached: the deep levels are thinly sampled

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
PART-WAY: 30 of 3305 dives units not merged; their open nodes are imputed, depth by depth, from the merged units' (4% of the rest's CPU)
SLOW PENDING: 30 pending units have run longer than 90% of the merged ones took (2619 s): a unit runs long when its open nodes branch, so these likely hold the large subtrees, and the imputation stands in for them with small ones: read the estimate as a floor until they merge
SETUP-BOUND: bounding the sampled open nodes took 714.3 CPU h, the dives 188.7 CPU h (sample fewer, or by depth: QAP_EST_SAMPLE_DEPTHS)
DEEP TAIL: 7% of the dives at depth 7 went deeper, where few dives reached: the deep levels are thinly sampled
done so far: 238,428 nodes, 2,917.8 CPU h
estimated rest: 907,678 nodes (5-95%: 707,641 to 1,173,018), 7,793.2 CPU h (6,262.6 CPU h to 9,948.5 CPU h)
estimated tree: 1,146,106 nodes (5-95%: 946,069 to 1,411,446), 10,711.0 CPU h (9,180.4 CPU h to 12,866.4 CPU h)
9298 open nodes (299 with children that branch), 599 dives in 299 of them, deepest dive node at depth 8; estimator 903.0 CPU h
9,298 of the 60,449 open nodes sampled (each weighted 1/pi)
jackknife over units: standard error 138,291 nodes, 1,122.0 CPU h
the largest dive makes 7% of the rest's CPU, the 10 largest 22%; 0 of 299 dived open nodes got one dive; estimator CPU: setup 714.3 CPU h, dives 188.7 CPU h
dives going deeper, by depth (reached, went on): 3: 4/4, 4: 296/296, 5: 589/338, 6: 348/54, 7: 54/4, 8: 4/0


(nodes at depth 46 are in the solve's own part; the dives reached depth 8)
```

| depth | nodes done | nodes estimated, rest | CPU h done | CPU h estimated, rest |
|---|---|---|---|---|
| 0 | 1 | 0 | 3.16 | 0.00 |
| 1 | 10 | 0 | 17.79 | 0.00 |
| 2 | 310 | 2 | 222.60 | 0.31 |
| 3 | 9,477 | 2,810 | 655.80 | 261.92 |
| 4 | 145,406 | 127,369 | 1,530.98 | 2,320.43 |
| 5 | 78,072 | 387,613 | 456.89 | 2,821.96 |
| 6 | 4,655 | 275,363 | 26.86 | 1,725.85 |
| 7 | 301 | 72,843 | 2.15 | 346.44 |
| 8 | 113 | 10,586 | 0.91 | 40.80 |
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
