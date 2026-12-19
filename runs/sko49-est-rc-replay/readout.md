# sko49-est-rc-replay

A second estimate of sko49-est-rc: its paused frontier dived again (its own readout has its first).

**COMPLETE**: the estimate (sko49-est-rc-replay finished)

- HEAVY TAIL: the 10 largest dives make 58% of the rest's nodes and 52% of its CPU (the largest 34%, 31%): more dives where they come from
- SETUP-BOUND: bounding the sampled open nodes took 1,117.9 CPU h, the dives 403.3 CPU h (sample fewer, or by depth: QAP_EST_SAMPLE_DEPTHS)
- WIDE: the jackknife over units gives a standard error of 43% of the rest's CPU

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
the estimate's cost: 770.1 CPU h of estimator CPU, 2% of the estimated rest of the tree (30,968.2 CPU h)
HEAVY TAIL: the 10 largest dives make 58% of the rest's nodes and 52% of its CPU (the largest 34%, 31%): more dives where they come from
SETUP-BOUND: bounding the sampled open nodes took 1,117.9 CPU h, the dives 403.3 CPU h (sample fewer, or by depth: QAP_EST_SAMPLE_DEPTHS)
WIDE: the jackknife over units gives a standard error of 43% of the rest's CPU
done so far: 238,428 nodes, 2,917.8 CPU h
estimated rest: 4,325,605 nodes (5-95%: 2,117,682 to 8,182,524), 30,968.2 CPU h (16,799.3 CPU h to 55,575.2 CPU h)
estimated tree: 4,564,033 nodes (5-95%: 2,356,110 to 8,420,952), 33,886.1 CPU h (19,717.2 CPU h to 58,493.0 CPU h)
9680 open nodes (535 with children that branch), 1071 dives in 535 of them, deepest dive node at depth 9; estimator 1,521.2 CPU h
Reused 3030 first draws from sko49-est-rc-dives. New merged work took 770.1 CPU h. The estimator total includes reused records.
9,680 of the 61,100 open nodes sampled (each weighted 1/pi)
jackknife over units: standard error 2,068,335 nodes, 13,276.9 CPU h
the largest dive makes 31% of the rest's CPU, the 10 largest 52%; 0 of 535 dived open nodes got one dive; estimator CPU: setup 1,117.9 CPU h, dives 403.3 CPU h
dives going deeper, by depth (reached, went on): 3: 10/10, 4: 564/562, 5: 1061/608, 6: 616/128, 7: 128/20, 8: 20/1, 9: 1/0


(nodes at depth 46 are in the solve's own part; the dives reached depth 9)
```

| depth | nodes done | nodes estimated, rest | CPU h done | CPU h estimated, rest |
|---|---|---|---|---|
| 0 | 1 | 0 | 3.16 | 0.00 |
| 1 | 10 | 0 | 17.79 | 0.00 |
| 2 | 310 | 5 | 222.60 | 3.74 |
| 3 | 9,477 | 4,058 | 655.80 | 397.73 |
| 4 | 145,406 | 183,159 | 1,530.98 | 4,017.12 |
| 5 | 78,072 | 783,156 | 456.89 | 6,610.81 |
| 6 | 4,655 | 914,752 | 26.86 | 5,876.60 |
| 7 | 301 | 620,949 | 2.15 | 3,525.54 |
| 8 | 113 | 929,970 | 0.91 | 6,239.04 |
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
