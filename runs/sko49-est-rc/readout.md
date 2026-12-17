# sko49-est-rc

**PART-WAY**: the estimate's dives run sko49-est-rc-dives is running, 3301 of 3305 dives units merged

- PART-WAY: 4 of 3305 dives units not merged; their open nodes are imputed, depth by depth, from the merged units' (0% of the rest's CPU)
- SLOW PENDING: 4 pending units have run longer than 90% of the merged ones took (2917 s): a unit runs long when its open nodes branch, so these likely hold the large subtrees, and the imputation stands in for them with small ones: read the estimate as a floor until they merge
- HEAVY TAIL: the 10 largest dives make 66% of the rest's nodes and 61% of its CPU (the largest 41%, 40%): more dives where they come from
- SETUP-BOUND: bounding the sampled open nodes took 842.5 CPU h, the dives 271.2 CPU h (sample fewer, or by depth: QAP_EST_SAMPLE_DEPTHS)
- DEEP TAIL: 15% of the dives at depth 7 went deeper, where few dives reached: the deep levels are thinly sampled
- WIDE: the jackknife over units gives a standard error of 47% of the rest's CPU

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
PART-WAY: 4 of 3305 dives units not merged; their open nodes are imputed, depth by depth, from the merged units' (0% of the rest's CPU)
SLOW PENDING: 4 pending units have run longer than 90% of the merged ones took (2917 s): a unit runs long when its open nodes branch, so these likely hold the large subtrees, and the imputation stands in for them with small ones: read the estimate as a floor until they merge
HEAVY TAIL: the 10 largest dives make 66% of the rest's nodes and 61% of its CPU (the largest 41%, 40%): more dives where they come from
SETUP-BOUND: bounding the sampled open nodes took 842.5 CPU h, the dives 271.2 CPU h (sample fewer, or by depth: QAP_EST_SAMPLE_DEPTHS)
DEEP TAIL: 15% of the dives at depth 7 went deeper, where few dives reached: the deep levels are thinly sampled
WIDE: the jackknife over units gives a standard error of 47% of the rest's CPU
done so far: 238,428 nodes, 2,917.8 CPU h
estimated rest: 3,544,912 nodes (5-95%: 1,397,855 to 7,093,323), 24,448.4 CPU h (10,830.6 CPU h to 47,780.6 CPU h)
estimated tree: 3,783,340 nodes (5-95%: 1,636,283 to 7,331,751), 27,366.2 CPU h (13,748.4 CPU h to 50,698.4 CPU h)
9416 open nodes (369 with children that branch), 739 dives in 369 of them, deepest dive node at depth 9; estimator 1,113.6 CPU h
9,416 of the 60,990 open nodes sampled (each weighted 1/pi)
jackknife over units: standard error 1,827,585 nodes, 11,568.8 CPU h
the largest dive makes 40% of the rest's CPU, the 10 largest 61%; 0 of 369 dived open nodes got one dive; estimator CPU: setup 842.5 CPU h, dives 271.2 CPU h
dives going deeper, by depth (reached, went on): 3: 10/10, 4: 350/348, 5: 727/462, 6: 472/94, 7: 94/14, 8: 14/1, 9: 1/0


(nodes at depth 46 are in the solve's own part; the dives reached depth 9)
```

| depth | nodes done | nodes estimated, rest | CPU h done | CPU h estimated, rest |
|---|---|---|---|---|
| 0 | 1 | 0 | 3.16 | 0.00 |
| 1 | 10 | 0 | 17.79 | 0.00 |
| 2 | 310 | 5 | 222.60 | 3.78 |
| 3 | 9,477 | 3,161 | 655.80 | 293.75 |
| 4 | 145,406 | 141,247 | 1,530.98 | 2,771.05 |
| 5 | 78,072 | 557,787 | 456.89 | 4,537.48 |
| 6 | 4,655 | 649,483 | 26.86 | 3,985.72 |
| 7 | 301 | 463,043 | 2.15 | 2,606.25 |
| 8 | 113 | 825,215 | 0.91 | 5,847.45 |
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
