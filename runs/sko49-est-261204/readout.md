# sko49-est-261204

**PART-WAY**: the estimate's dives run sko49-est-261204-dives is running, 3030 of 4395 dives units merged

- PART-WAY: 1365 of 4395 dives units not merged; their open nodes are imputed, depth by depth, from the merged units' (35% of the rest's CPU)
- SLOW PENDING: 295 pending units have run longer than 90% of the merged ones took (168 s): a unit runs long when its open nodes branch, so these likely hold the large subtrees, and the imputation stands in for them with small ones: read the estimate as a floor until they merge
- SETUP-BOUND: bounding the sampled open nodes took 98.1 CPU h, the dives 21.0 CPU h (sample fewer, or by depth: QAP_EST_SAMPLE_DEPTHS)
- DEEP TAIL: 36% of the dives at depth 7 went deeper, where few dives reached: the deep levels are thinly sampled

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
PART-WAY: 1365 of 4395 dives units not merged; their open nodes are imputed, depth by depth, from the merged units' (35% of the rest's CPU)
SLOW PENDING: 295 pending units have run longer than 90% of the merged ones took (168 s): a unit runs long when its open nodes branch, so these likely hold the large subtrees, and the imputation stands in for them with small ones: read the estimate as a floor until they merge
SETUP-BOUND: bounding the sampled open nodes took 98.1 CPU h, the dives 21.0 CPU h (sample fewer, or by depth: QAP_EST_SAMPLE_DEPTHS)
DEEP TAIL: 36% of the dives at depth 7 went deeper, where few dives reached: the deep levels are thinly sampled
done so far: 210,329 nodes, 2,294.6 CPU h
estimated rest: 373,630 nodes (5-95%: 339,278 to 410,524), 2,607.8 CPU h (2,390.3 CPU h to 2,834.6 CPU h)
estimated tree: 583,959 nodes (5-95%: 549,607 to 620,853), 4,902.4 CPU h (4,684.9 CPU h to 5,129.2 CPU h)
2809 open nodes (43 with children that branch), 86 dives in 43 of them, deepest dive node at depth 8; estimator 119.1 CPU h
2,809 of the 72,438 open nodes sampled (each weighted 1/pi)
jackknife over units: standard error 38,206 nodes, 221.5 CPU h
the largest dive makes 1% of the rest's CPU, the 10 largest 5%; 0 of 43 dived open nodes got one dive; estimator CPU: setup 98.1 CPU h, dives 21.0 CPU h
dives going deeper, by depth (reached, went on): 4: 18/18, 5: 58/40, 6: 58/18, 7: 28/10, 8: 10/0

```

| depth | nodes done | nodes estimated, rest | CPU h done | CPU h estimated, rest |
|---|---|---|---|---|
| 0 | 1 | 0 | 5.51 | 0.00 |
| 1 | 10 | 0 | 41.79 | 0.00 |
| 2 | 188 | 2 | 27.30 | 0.27 |
| 3 | 4,799 | 867 | 357.25 | 67.66 |
| 4 | 72,025 | 25,113 | 1,027.44 | 314.78 |
| 5 | 97,190 | 81,260 | 654.49 | 650.56 |
| 6 | 30,000 | 90,902 | 157.22 | 470.30 |
| 7 | 5,624 | 41,755 | 22.08 | 169.60 |
| 8 | 492 | 9,655 | 1.44 | 26.96 |
