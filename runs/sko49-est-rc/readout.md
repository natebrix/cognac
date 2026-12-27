# sko49-est-rc

**COMPLETE**: solved, best objective 23386 (and its estimate, sko49-est-rc-dives, below)

- HEAVY TAIL: the 10 largest dives make 65% of the rest's nodes and 61% of its CPU (the largest 32%, 32%): more dives where they come from
- SETUP-BOUND: bounding the sampled open nodes took 877.2 CPU h, the dives 300.5 CPU h (sample fewer, or by depth: QAP_EST_SAMPLE_DEPTHS)
- DEEP TAIL: 16% of the dives at depth 7 went deeper, where few dives reached: the deep levels are thinly sampled
- WIDE: the jackknife over units gives a standard error of 39% of the rest's CPU

## The run

| | |
|---|---|
| problem | sko49t.dat -s SYM/sko49t.sym |
| params | sko49_rc_both.par |
| incumbent | 23388.0 |
| slots | 295; units of 1200.0 CPU s, traced |
| created | 2026-12-16 02:45 UTC |
| finished | 2026-12-27 13:08 UTC |
| estimate | dives run sko49-est-rc-dives: a0.03, sample 1.0 (unif), QAP_EST_MIN_DIVES=2, QAP_EST_SAMPLE_DEPTHS=2:1,3:0.15,4:0.25,5:0.03,6:0.03,7:0.03,8:0.03,9:0.03,10:0.03,11:0.03,12:0.03 |

## The work

| | |
|---|---|
| wall | 274 h 23 min |
| nodes | 3,208,076 (3,208,075 DNN, 2,916,766 DNN-fathomed) |
| CPU | 30,922.0 h |
| units | merged 150788 |
| status written | 2026-12-27 13:08 UTC |

## Results

```
Nodes: 3208076 / 3117981 / 1
DNN bound: 3208075 nodes, 2916766 fathomed, 71388440.76 s
coordinator: 295 slots, 150788 units, wall 987781.73 s, CPU 111319283.46 s (x112.70), slots busy 38.3%, best objective 23386
Total Time: 111319283.461326 seconds
```

## The estimate

```
the estimate's cost: 1,177.6 CPU h of estimator CPU, 4% of the estimated rest of the tree (30,188.7 CPU h)
HEAVY TAIL: the 10 largest dives make 65% of the rest's nodes and 61% of its CPU (the largest 32%, 32%): more dives where they come from
SETUP-BOUND: bounding the sampled open nodes took 877.2 CPU h, the dives 300.5 CPU h (sample fewer, or by depth: QAP_EST_SAMPLE_DEPTHS)
DEEP TAIL: 16% of the dives at depth 7 went deeper, where few dives reached: the deep levels are thinly sampled
WIDE: the jackknife over units gives a standard error of 39% of the rest's CPU
done so far: 238,428 nodes, 2,917.8 CPU h
estimated rest: 4,514,608 nodes (5-95%: 2,081,883 to 8,237,792), 30,188.7 CPU h (14,713.4 CPU h to 54,105.6 CPU h)
estimated tree: 4,753,036 nodes (5-95%: 2,320,311 to 8,476,220), 33,106.6 CPU h (17,631.2 CPU h to 57,023.5 CPU h)
9443 open nodes (389 with children that branch), 779 dives in 389 of them, deepest dive node at depth 9; estimator 1,177.6 CPU h
9,443 of the 61,100 open nodes sampled (each weighted 1/pi)
jackknife over units: standard error 1,876,913 nodes, 11,801.2 CPU h
the largest dive makes 32% of the rest's CPU, the 10 largest 61%; 0 of 389 dived open nodes got one dive; estimator CPU: setup 877.2 CPU h, dives 300.5 CPU h
dives going deeper, by depth (reached, went on): 3: 10/10, 4: 360/358, 5: 767/500, 6: 510/112, 7: 112/18, 8: 18/2, 9: 2/0


(nodes at depth 46 are in the solve's own part; the dives reached depth 9)
```

| depth | nodes done | nodes estimated, rest | CPU h done | CPU h estimated, rest |
|---|---|---|---|---|
| 0 | 1 | 0 | 3.16 | 0.00 |
| 1 | 10 | 0 | 17.79 | 0.00 |
| 2 | 310 | 5 | 222.60 | 3.78 |
| 3 | 9,477 | 3,194 | 655.80 | 297.04 |
| 4 | 145,406 | 142,671 | 1,530.98 | 2,855.21 |
| 5 | 78,072 | 598,324 | 456.89 | 5,175.32 |
| 6 | 4,655 | 848,065 | 26.86 | 5,780.66 |
| 7 | 301 | 881,104 | 2.15 | 4,560.29 |
| 8 | 113 | 1,013,858 | 0.91 | 6,817.69 |
| 9 | 34 | 1,027,386 | 0.23 | 4,698.75 |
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
