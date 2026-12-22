# Four competing lines on tai20b

This is a single-root check of B on the same shortened solver settings
as [the order experiment](../order/demo.par). The verified objective
122,455,319 supplies a fixed cutoff. No permutation is given. All four
full solves score two rows and two columns by QPB at the root, then
force one of these four lines. Below it every solve uses ordinary Rule 9.
The separate stock solver check identifies the default choice with one
candidate per side. Its root choice is the baseline in the table.

Separate scratch runs use Cognac's native strong branching at 30 and 50
iterations. All 76 distinct cells start warm with the cut pool. For each
line keep the two children with the lowest QPB lookahead bounds. Divide
the remaining 18 in rank order into bins of size 4, 5, 4 and 5. Use one
rank per bin, matched across lines, weighting each shortfall by bin size.
Take the minimum estimated sum of shortfalls, breaking ties in display
order. The replay evaluates all 400 draws exactly.

Each tree time is a single measured process CPU total, including the
root and its QPB work. Add the CPU of each distinct selected warm probe
once. No probe state is reused in the forced solves. These sums estimate
policy cost from recorded solves and omit the overhead of dispatching
the probes. The draws all reuse this one root.

Run `python3 -IB live.py` in this folder to verify and replay the stored
records. Use `--run` to regenerate them after building the stock solver.
The test builds an instrumented copy in a temporary directory. Supply
`OPENBLAS32_DIR` to point make at a SciPy OpenBLAS32 installation if
the wheel is outside the current Python environment.

The archived QPB ranks come from a separate replay of this same root
after fixing a logging condition. The root bounds and cutoff match on
all four arms. Regeneration records the QPB ranks in the four solves
and checks that they agree. Ties follow the displayed line order.

| First line | Nodes | Process CPU seconds |
|---|---:|---:|
| r18 (stock choice) | 98 | 6.34 |
| r16 | 88 | 5.45 |
| c17 | 98 | 7.23 |
| c12 | 106 | 10.57 |

| Warm steps | Probes per line | Frequency of r16 | Tree CPU s | Probe CPU s | Sum CPU s |
|---:|---:|---:|---:|---:|---:|
| 30 | 6 | 64% | 5.95 | 2.36 | 8.31 |
| 30 | 20 | 100% | 5.45 | 7.06 | 12.51 |
| 50 | 6 | 80% | 5.73 | 3.10 | 8.84 |
| 50 | 20 | 100% | 5.45 | 8.99 | 14.44 |

**Even perfect selection could save only 0.89 CPU s here.** The six
probes per line cost more than that. This small example illustrates
why the size of the remaining tree matters to the decision to probe.
