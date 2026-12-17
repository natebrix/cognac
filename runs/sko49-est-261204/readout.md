# sko49-est-261204

**PART-WAY**: the estimate's dives run sko49-est-261204-dives is running, 4382 of 4395 dives units merged

- STALE: the coordinator last wrote its status 17506 minutes ago (an interrupted coordinator? collect.sh shows the instances and why they stopped)
- PART-WAY: 13 of 4395 dives units not merged; their open nodes are imputed, depth by depth, from the merged units' (4% of the rest's CPU)
- SLOW PENDING: 13 pending units have run longer than 90% of the merged ones took (1598 s): a unit runs long when its open nodes branch, so these likely hold the large subtrees, and the imputation stands in for them with small ones: read the estimate as a floor until they merge
- HEAVY TAIL: the 10 largest dives make 54% of the rest's nodes and 43% of its CPU (the largest 32%, 23%): more dives where they come from
- SETUP-BOUND: bounding the sampled open nodes took 955.1 CPU h, the dives 690.2 CPU h (sample fewer, or by depth: QAP_EST_SAMPLE_DEPTHS)
- DEEP TAIL: 24% of the dives at depth 8 went deeper, where few dives reached: the deep levels are thinly sampled
- WIDE: the jackknife over units gives a standard error of 28% of the rest's CPU

## The run

| | |
|---|---|
| problem | sko49t.dat -s SYM/sko49t.sym |
| params | sko49_d2r10_sb.par |
| incumbent | 23388.0 |
| slots | 295; units of 1200.0 CPU s, traced |
| created | 2026-12-04 10:41 UTC |
| status | paused |
| estimate | dives run sko49-est-261204-dives: a0.03, sample 1.0 (unif), QAP_EST_MIN_DIVES=2, QAP_EST_SAMPLE_DEPTHS=2:1,3:0.15,4:0.1,5:0.03,6:0.03,7:0.03,8:0.03,9:0.03,10:0.03,11:0.03,12:0.03 |

## The work

| | |
|---|---|
| wall | 10 h 08 min |
| nodes | 210,329 (210,329 DNN, 194,996 DNN-fathomed) |
| CPU | 2,294.6 h |
| units | merged 17243, queued 4395 |
| status written | 2026-12-04 20:49 UTC |

## The estimate

```
PART-WAY: 13 of 4395 dives units not merged; their open nodes are imputed, depth by depth, from the merged units' (4% of the rest's CPU)
SLOW PENDING: 13 pending units have run longer than 90% of the merged ones took (1598 s): a unit runs long when its open nodes branch, so these likely hold the large subtrees, and the imputation stands in for them with small ones: read the estimate as a floor until they merge
HEAVY TAIL: the 10 largest dives make 54% of the rest's nodes and 43% of its CPU (the largest 32%, 23%): more dives where they come from
SETUP-BOUND: bounding the sampled open nodes took 955.1 CPU h, the dives 690.2 CPU h (sample fewer, or by depth: QAP_EST_SAMPLE_DEPTHS)
DEEP TAIL: 24% of the dives at depth 8 went deeper, where few dives reached: the deep levels are thinly sampled
WIDE: the jackknife over units gives a standard error of 28% of the rest's CPU
done so far: 210,329 nodes, 2,294.6 CPU h
estimated rest: 14,332,579 nodes (5-95%: 7,763,654 to 26,807,841), 63,576.7 CPU h (40,393.7 CPU h to 102,735.4 CPU h)
estimated tree: 14,542,908 nodes (5-95%: 7,973,983 to 27,018,170), 65,871.2 CPU h (42,688.3 CPU h to 105,030.0 CPU h)
4546 open nodes (501 with children that branch), 1002 dives in 501 of them, deepest dive node at depth 11; estimator 1,645.2 CPU h
4,546 of the 102,690 open nodes sampled (each weighted 1/pi)
jackknife over units: standard error 5,163,728 nodes, 17,735.1 CPU h
the largest dive makes 23% of the rest's CPU, the 10 largest 43%; 0 of 501 dived open nodes got one dive; estimator CPU: setup 955.1 CPU h, dives 690.2 CPU h
dives going deeper, by depth (reached, went on): 3: 164/164, 4: 594/538, 5: 880/608, 6: 654/231, 7: 251/74, 8: 74/18, 9: 18/4, 10: 4/1, 11: 1/0

```

| depth | nodes done | nodes estimated, rest | CPU h done | CPU h estimated, rest |
|---|---|---|---|---|
| 0 | 1 | 0 | 5.51 | 0.00 |
| 1 | 10 | 0 | 41.79 | 0.00 |
| 2 | 188 | 105 | 27.30 | 13.97 |
| 3 | 4,799 | 7,266 | 357.25 | 577.18 |
| 4 | 72,025 | 212,510 | 1,027.44 | 3,825.46 |
| 5 | 97,190 | 965,083 | 654.49 | 9,281.18 |
| 6 | 30,000 | 2,018,982 | 157.22 | 12,086.90 |
| 7 | 5,624 | 2,724,829 | 22.08 | 10,964.46 |
| 8 | 492 | 2,030,280 | 1.44 | 7,591.30 |
| 9 | 0 | 1,734,009 | 0.00 | 10,316.68 |
| 10 | 0 | 4,140,180 | 0.00 | 6,477.79 |
| 11 | 0 | 10,478 | 0.00 | 16.47 |
