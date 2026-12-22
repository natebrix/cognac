# Sampled DNN lookahead on archived subtrees

**Shortlist quality mattered more than probe accuracy.** On three tho30 parents,
six paired 30-step probes per finalist selected 1,239.5 CPU s of descendant
work. Probing every child improved the selection by 31.2 s but added 194.5 s
of probe time. A cheap alternative, Rule 11 across the same eight initial
candidates, selected 1,234.1 s of work with no DNN probes.

## Line choices

These are retrospective choices from the
[tho30](../../../../tho30_solve/line_truth/README.md) and
[tho40](../../../../tho40_line_truth/README.md) studies. Each has three
parents, eight alternatives at each parent, and measured CPU for every
child subtree to completion. Each table entry sums those descendant CPU
seconds over the three parents. Selection costs are excluded here.

| Candidates | tho30 Rule 9 | tho30 Rule 11 | tho40 Rule 9 | tho40 Rule 11 |
|---|---:|---:|---:|---:|
| 1 row + 1 column | 1,337.8 | 1,505.4 | 1,752.1 | 1,796.6 |
| 2 + 2 | 1,353.9 | 1,416.9 | 1,721.1 | 1,995.9 |
| 3 + 3 | 1,353.9 | 1,522.7 | 1,650.6 | 1,650.6 |
| All 8 archived | 1,353.9 | 1,234.1 | 1,650.6 | 1,650.6 |

The first three lists take each side's leaders by the archived marginal
ranking. The last uses all available lines, sometimes five rows and three
columns. The 1+1 score reproduces every archived Rule 9 choice. The
[QPB replay](qpb.py) calls the solver's exponential size score with
`branch.la_exp = 32` for Rule 11. The gain depends on which alternatives
are present. At tho30 `5:3`, 3+3 selected row 19 at 513.5 s. Adding the
fourth column and row switched the choice to column 9 at 224.9 s.

## Sampling

Take the best three of eight by the archived QPB lookahead score. Apply
the same child scoring rule to each finalist, the sum of positive DNN
shortfalls. Minimize this sum, breaking ties in QPB order. All six parents
had three columns as finalists. We tested these designs on the
[stored warm trajectories](../../../../line_signals/README.md) for tho30.

- **Uniform** draws six children without replacement.
- **Stratified** always takes the two hardest QPB predictions, then one
  uniform child in each quarter of the remaining ordered children. Each
  draw represents its stratum size in the sum. The QPB order uses the
  child's contribution to lookahead including its prospective next line.
- **Paired** uses those same strata and matching random ranks across
  finalists to reduce noise in differences. The other designs draw
  independently per line.
- **Mixed** repeats paired with the third column replaced by the best
  QPB row. Its probe time counts shared assignments once.

| tho30 design | Child CPU s | Probe CPU s | Sum |
|---|---:|---:|---:|
| Uniform 30 | 1,262.9 | 51.3 | 1,314.2 |
| Stratified 30 | 1,251.2 | 53.6 | 1,304.8 |
| Paired 30 | 1,239.5 | 53.6 | 1,293.0 |
| Mixed 30 | 1,359.0 | 52.3 | 1,411.3 |
| Every child 30 | 1,208.3 | 248.1 | 1,456.4 |
| Paired 50 | 1,242.5 | 77.5 | 1,319.9 |
| Every child 50 | 1,208.3 | 342.7 | 1,551.0 |

[Per-parent results](replay.txt) give selection frequencies over 2,048
seeds and mean Spearman correlation with descendant CPU across all eight
lines (`rho8`, zero assigned to all-tied scores). The three finalists alone
are charged for probes. There are still only three warm parents. The
probe and subtree CPU measurements came from separate runs, with an
uncut warm probe and cold subtree starts. The sum is illustrative. It
omits QPB selection time, gives no credit for reuse, and cannot establish
a live speedup. The 30-step paired saving vs Rule 9 was concentrated at
`5:1` and `5:2`. At `5:3` it cost 18.6 s extra.

Tho40 has only cold first solves, so its probe results are a separate
stress test. Paired sampling selected 1,775.3 s of descendant work even
before adding 741.3 s of probe CPU. The older
[Tai experiments](../../../../line_signals/README.md) also found 30
warm iterations inadequate on larger instances. Before spending on
sampled DNN, compare against broad QPB scoring and measure how early
the warm bounds separate lines on the intended family.

## Reproduction

From this directory, Python 3.10+ with the standard library suffices
for the stored [QPB ranks and size scores](order.txt).

```bash
python3 -IB replay.py
```

To regenerate the ranks, use the solver build prerequisites. The script
builds a temporary copy, checks the six QPB bounds against the archived
dumps, and prints the parent, line, Rule 11 score and hardest-first
assignment order.

```bash
python3 -IB qpb.py | diff -u order.txt -
```
