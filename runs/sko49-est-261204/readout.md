# sko49-est-261204

**PART-WAY**: the estimate's dives run sko49-est-261204-dives is running, 4303 of 4395 dives units merged

- PART-WAY: 92 of 4395 dives units not merged; their open nodes are imputed, depth by depth, from the merged units' (10% of the rest's CPU)
- SLOW PENDING: 92 pending units have run longer than 90% of the merged ones took (1229 s): a unit runs long when its open nodes branch, so these likely hold the large subtrees, and the imputation stands in for them with small ones: read the estimate as a floor until they merge
- SETUP-BOUND: bounding the sampled open nodes took 533.7 CPU h, the dives 335.2 CPU h (sample fewer, or by depth: QAP_EST_SAMPLE_DEPTHS)
- DEEP TAIL: 24% of the dives at depth 8 went deeper, where few dives reached: the deep levels are thinly sampled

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
PART-WAY: 92 of 4395 dives units not merged; their open nodes are imputed, depth by depth, from the merged units' (10% of the rest's CPU)
SLOW PENDING: 92 pending units have run longer than 90% of the merged ones took (1229 s): a unit runs long when its open nodes branch, so these likely hold the large subtrees, and the imputation stands in for them with small ones: read the estimate as a floor until they merge
SETUP-BOUND: bounding the sampled open nodes took 533.7 CPU h, the dives 335.2 CPU h (sample fewer, or by depth: QAP_EST_SAMPLE_DEPTHS)
DEEP TAIL: 24% of the dives at depth 8 went deeper, where few dives reached: the deep levels are thinly sampled
done so far: 210,329 nodes, 2,294.6 CPU h
estimated rest: 2,489,154 nodes (5-95%: 2,123,884 to 2,929,151), 15,728.6 CPU h (13,839.1 CPU h to 18,051.3 CPU h)
estimated tree: 2,699,483 nodes (5-95%: 2,334,213 to 3,139,480), 18,023.2 CPU h (16,133.7 CPU h to 20,345.9 CPU h)
4350 open nodes (354 with children that branch), 708 dives in 354 of them, deepest dive node at depth 11; estimator 868.8 CPU h
4,350 of the 101,835 open nodes sampled (each weighted 1/pi)
jackknife over units: standard error 336,726 nodes, 1,825.9 CPU h
the largest dive makes 3% of the rest's CPU, the 10 largest 14%; 0 of 354 dived open nodes got one dive; estimator CPU: setup 533.7 CPU h, dives 335.2 CPU h
dives going deeper, by depth (reached, went on): 3: 12/12, 4: 356/346, 5: 632/426, 6: 472/142, 7: 162/42, 8: 42/10, 9: 10/2, 10: 2/1, 11: 1/0

```

| depth | nodes done | nodes estimated, rest | CPU h done | CPU h estimated, rest |
|---|---|---|---|---|
| 0 | 1 | 0 | 5.51 | 0.00 |
| 1 | 10 | 0 | 41.79 | 0.00 |
| 2 | 188 | 10 | 27.30 | 1.44 |
| 3 | 4,799 | 2,787 | 357.25 | 262.39 |
| 4 | 72,025 | 101,061 | 1,027.44 | 2,048.31 |
| 5 | 97,190 | 488,066 | 654.49 | 4,464.50 |
| 6 | 30,000 | 791,890 | 157.22 | 4,395.22 |
| 7 | 5,624 | 602,597 | 22.08 | 2,078.73 |
| 8 | 492 | 191,044 | 1.44 | 656.72 |
| 9 | 0 | 63,432 | 0.00 | 200.85 |
| 10 | 0 | 21,842 | 0.00 | 58.44 |
| 11 | 0 | 10,478 | 0.00 | 16.47 |
