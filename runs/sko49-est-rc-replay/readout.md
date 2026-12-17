# sko49-est-rc-replay

A second estimate of sko49-est-rc: its paused frontier dived again (its own readout has its first).

**PART-WAY**: the estimate's dives run sko49-est-rc-replay is running, 3118 of 3305 dives units merged

- PART-WAY: 187 of 3305 dives units not merged; their open nodes are imputed, depth by depth, from the merged units' (14% of the rest's CPU)
- SLOW PENDING: 48 pending units have run longer than 90% of the merged ones took (9343 s): a unit runs long when its open nodes branch, so these likely hold the large subtrees, and the imputation stands in for them with small ones: read the estimate as a floor until they merge
- HEAVY TAIL: the 10 largest dives make 67% of the rest's nodes and 61% of its CPU (the largest 44%, 42%): more dives where they come from
- SETUP-BOUND: bounding the sampled open nodes took 671.8 CPU h, the dives 188.4 CPU h (sample fewer, or by depth: QAP_EST_SAMPLE_DEPTHS)
- DEEP TAIL: 15% of the dives at depth 7 went deeper, where few dives reached: the deep levels are thinly sampled
- WIDE: the jackknife over units gives a standard error of 58% of the rest's CPU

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
PART-WAY: 187 of 3305 dives units not merged; their open nodes are imputed, depth by depth, from the merged units' (14% of the rest's CPU)
SLOW PENDING: 48 pending units have run longer than 90% of the merged ones took (9343 s): a unit runs long when its open nodes branch, so these likely hold the large subtrees, and the imputation stands in for them with small ones: read the estimate as a floor until they merge
HEAVY TAIL: the 10 largest dives make 67% of the rest's nodes and 61% of its CPU (the largest 44%, 42%): more dives where they come from
SETUP-BOUND: bounding the sampled open nodes took 671.8 CPU h, the dives 188.4 CPU h (sample fewer, or by depth: QAP_EST_SAMPLE_DEPTHS)
DEEP TAIL: 15% of the dives at depth 7 went deeper, where few dives reached: the deep levels are thinly sampled
WIDE: the jackknife over units gives a standard error of 58% of the rest's CPU
done so far: 238,428 nodes, 2,917.8 CPU h
estimated rest: 3,323,106 nodes (5-95%: 1,253,909 to 7,848,242), 23,240.7 CPU h (9,978.0 CPU h to 52,516.9 CPU h)
estimated tree: 3,561,534 nodes (5-95%: 1,492,337 to 8,086,670), 26,158.5 CPU h (12,895.8 CPU h to 55,434.8 CPU h)
8917 open nodes (275 with children that branch), 551 dives in 275 of them, deepest dive node at depth 9; estimator 860.2 CPU h
8,917 of the 57,803 open nodes sampled (each weighted 1/pi)
jackknife over units: standard error 2,138,257 nodes, 13,524.9 CPU h
the largest dive makes 42% of the rest's CPU, the 10 largest 61%; 0 of 275 dived open nodes got one dive; estimator CPU: setup 671.8 CPU h, dives 188.4 CPU h
dives going deeper, by depth (reached, went on): 3: 2/2, 4: 286/286, 5: 543/302, 6: 310/47, 7: 47/7, 8: 7/1, 9: 1/0


(nodes at depth 46 are in the solve's own part; the dives reached depth 9)
```

| depth | nodes done | nodes estimated, rest | CPU h done | CPU h estimated, rest |
|---|---|---|---|---|
| 0 | 1 | 0 | 3.16 | 0.00 |
| 1 | 10 | 0 | 17.79 | 0.00 |
| 2 | 310 | 1 | 222.60 | 0.14 |
| 3 | 9,477 | 2,740 | 655.80 | 257.79 |
| 4 | 145,406 | 124,300 | 1,530.98 | 2,231.25 |
| 5 | 78,072 | 358,560 | 456.89 | 2,835.16 |
| 6 | 4,655 | 363,588 | 26.86 | 2,565.50 |
| 7 | 301 | 298,657 | 2.15 | 1,959.81 |
| 8 | 113 | 817,080 | 0.91 | 5,821.12 |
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
