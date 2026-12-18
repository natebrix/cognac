# sko49-est-rc-replay

A second estimate of sko49-est-rc: its paused frontier dived again (its own readout has its first).

**PART-WAY**: the estimate's dives run sko49-est-rc-replay is running, 3234 of 3305 dives units merged

- PART-WAY: 71 of 3305 dives units not merged; their open nodes are imputed, depth by depth, from the merged units' (6% of the rest's CPU)
- SLOW PENDING: 36 pending units have run longer than 90% of the merged ones took (12514 s): a unit runs long when its open nodes branch, so these likely hold the large subtrees, and the imputation stands in for them with small ones: read the estimate as a floor until they merge
- HEAVY TAIL: the 10 largest dives make 67% of the rest's nodes and 60% of its CPU (the largest 44%, 41%): more dives where they come from
- SETUP-BOUND: bounding the sampled open nodes took 872.4 CPU h, the dives 265.9 CPU h (sample fewer, or by depth: QAP_EST_SAMPLE_DEPTHS)
- DEEP TAIL: 13% of the dives at depth 7 went deeper, where few dives reached: the deep levels are thinly sampled
- WIDE: the jackknife over units gives a standard error of 51% of the rest's CPU

## The run

| | |
|---|---|
| problem | sko49t.dat -s SYM/sko49t.sym |
| params | sko49_rc_both.par |
| incumbent | 23388.0 |
| slots | 295; units of 1200.0 CPU s, traced |
| created | 2026-12-16 02:45 UTC |
| status | paused |
| estimate | dives run sko49-est-rc-replay: a0.03, sample 1.0 (unif), QAP_EST_MIN_DIVES=2, QAP_EST_SAMPLE_DEPTHS=2:1,3:0.15,4:0.25,5:0.03,6:0.03,7:0.03,8:0.03,9:0.03,10:0.03,11:0.03,12:0.03 |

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
PART-WAY: 71 of 3305 dives units not merged; their open nodes are imputed, depth by depth, from the merged units' (6% of the rest's CPU)
SLOW PENDING: 36 pending units have run longer than 90% of the merged ones took (12514 s): a unit runs long when its open nodes branch, so these likely hold the large subtrees, and the imputation stands in for them with small ones: read the estimate as a floor until they merge
HEAVY TAIL: the 10 largest dives make 67% of the rest's nodes and 60% of its CPU (the largest 44%, 41%): more dives where they come from
SETUP-BOUND: bounding the sampled open nodes took 872.4 CPU h, the dives 265.9 CPU h (sample fewer, or by depth: QAP_EST_SAMPLE_DEPTHS)
DEEP TAIL: 13% of the dives at depth 7 went deeper, where few dives reached: the deep levels are thinly sampled
WIDE: the jackknife over units gives a standard error of 51% of the rest's CPU
done so far: 238,428 nodes, 2,917.8 CPU h
estimated rest: 3,323,202 nodes (5-95%: 1,299,869 to 7,427,144), 23,850.0 CPU h (10,963.4 CPU h to 51,408.0 CPU h)
estimated tree: 3,561,630 nodes (5-95%: 1,538,297 to 7,665,572), 26,767.8 CPU h (13,881.2 CPU h to 54,325.8 CPU h)
9365 open nodes (391 with children that branch), 783 dives in 391 of them, deepest dive node at depth 9; estimator 1,138.3 CPU h
9,365 of the 59,760 open nodes sampled (each weighted 1/pi)
jackknife over units: standard error 1,944,429 nodes, 12,270.8 CPU h
the largest dive makes 41% of the rest's CPU, the 10 largest 60%; 0 of 391 dived open nodes got one dive; estimator CPU: setup 872.4 CPU h, dives 265.9 CPU h
dives going deeper, by depth (reached, went on): 3: 6/6, 4: 430/430, 5: 775/402, 6: 410/62, 7: 62/8, 8: 8/1, 9: 1/0


(nodes at depth 46 are in the solve's own part; the dives reached depth 9)
```

| depth | nodes done | nodes estimated, rest | CPU h done | CPU h estimated, rest |
|---|---|---|---|---|
| 0 | 1 | 0 | 3.16 | 0.00 |
| 1 | 10 | 0 | 17.79 | 0.00 |
| 2 | 310 | 3 | 222.60 | 0.45 |
| 3 | 9,477 | 3,441 | 655.80 | 332.18 |
| 4 | 145,406 | 156,710 | 1,530.98 | 3,109.63 |
| 5 | 78,072 | 526,738 | 456.89 | 3,925.77 |
| 6 | 4,655 | 405,014 | 26.86 | 2,809.91 |
| 7 | 301 | 308,776 | 2.15 | 2,012.63 |
| 8 | 113 | 819,242 | 0.91 | 5,832.68 |
| 9 | 34 | 889,556 | 0.23 | 4,297.66 |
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
