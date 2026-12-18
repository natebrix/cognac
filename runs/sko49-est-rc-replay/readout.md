# sko49-est-rc-replay

A second estimate of sko49-est-rc: its paused frontier dived again (its own readout has its first).

**PART-WAY**: the estimate's dives run sko49-est-rc-replay is running, 3301 of 3305 dives units merged

- PART-WAY: 4 of 3305 dives units not merged; their open nodes are imputed, depth by depth, from the merged units' (0% of the rest's CPU)
- SLOW PENDING: 4 pending units have run longer than 90% of the merged ones took (20509 s): a unit runs long when its open nodes branch, so these likely hold the large subtrees, and the imputation stands in for them with small ones: read the estimate as a floor until they merge
- HEAVY TAIL: the 10 largest dives make 60% of the rest's nodes and 53% of its CPU (the largest 38%, 35%): more dives where they come from
- SETUP-BOUND: bounding the sampled open nodes took 1,086.3 CPU h, the dives 378.5 CPU h (sample fewer, or by depth: QAP_EST_SAMPLE_DEPTHS)
- DEEP TAIL: 13% of the dives at depth 7 went deeper, where few dives reached: the deep levels are thinly sampled
- WIDE: the jackknife over units gives a standard error of 42% of the rest's CPU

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
PART-WAY: 4 of 3305 dives units not merged; their open nodes are imputed, depth by depth, from the merged units' (0% of the rest's CPU)
SLOW PENDING: 4 pending units have run longer than 90% of the merged ones took (20509 s): a unit runs long when its open nodes branch, so these likely hold the large subtrees, and the imputation stands in for them with small ones: read the estimate as a floor until they merge
HEAVY TAIL: the 10 largest dives make 60% of the rest's nodes and 53% of its CPU (the largest 38%, 35%): more dives where they come from
SETUP-BOUND: bounding the sampled open nodes took 1,086.3 CPU h, the dives 378.5 CPU h (sample fewer, or by depth: QAP_EST_SAMPLE_DEPTHS)
DEEP TAIL: 13% of the dives at depth 7 went deeper, where few dives reached: the deep levels are thinly sampled
WIDE: the jackknife over units gives a standard error of 42% of the rest's CPU
done so far: 238,428 nodes, 2,917.8 CPU h
estimated rest: 3,904,102 nodes (5-95%: 1,762,295 to 7,489,932), 28,017.9 CPU h (14,347.8 CPU h to 51,602.8 CPU h)
estimated tree: 4,142,530 nodes (5-95%: 2,000,723 to 7,728,360), 30,935.7 CPU h (17,265.6 CPU h to 54,520.6 CPU h)
9648 open nodes (512 with children that branch), 1025 dives in 512 of them, deepest dive node at depth 9; estimator 1,464.9 CPU h
9,648 of the 60,995 open nodes sampled (each weighted 1/pi)
jackknife over units: standard error 1,857,861 nodes, 11,757.5 CPU h
the largest dive makes 35% of the rest's CPU, the 10 largest 53%; 0 of 512 dived open nodes got one dive; estimator CPU: setup 1,086.3 CPU h, dives 378.5 CPU h
dives going deeper, by depth (reached, went on): 3: 10/10, 4: 552/550, 5: 1015/566, 6: 574/114, 7: 114/15, 8: 15/1, 9: 1/0


(nodes at depth 46 are in the solve's own part; the dives reached depth 9)
```

| depth | nodes done | nodes estimated, rest | CPU h done | CPU h estimated, rest |
|---|---|---|---|---|
| 0 | 1 | 0 | 3.16 | 0.00 |
| 1 | 10 | 0 | 17.79 | 0.00 |
| 2 | 310 | 5 | 222.60 | 3.74 |
| 3 | 9,477 | 4,018 | 655.80 | 393.35 |
| 4 | 145,406 | 181,369 | 1,530.98 | 3,923.05 |
| 5 | 78,072 | 740,482 | 456.89 | 6,074.25 |
| 6 | 4,655 | 795,584 | 26.86 | 4,755.09 |
| 7 | 301 | 444,554 | 2.15 | 2,583.85 |
| 8 | 113 | 834,328 | 0.91 | 5,885.66 |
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
