# Where did 25% come from?

We chose a quarter **after inspecting the original replays**. The
[December 14 study](../../joint/README.md#how-much-should-we-spend-on-survivors)
had one particularly useful 40-free case, `h60m40.34-16`. Ten of its
40 first searches ran out of visits. At 10% the solver would skip the
whole line. At 25% it retried all ten and ruled out eight. The rule
decides how much work to attempt. The mathematical test for excluding
a child is unchanged.

On the 17 archived lines, the only nonzero first-pass miss counts were
1/50, 1/42, 1/40, 2/40 and 10/40. That last line alone distinguishes
10% from 25%. The [sensitivity replay](sensitivity.txt) makes the
selection effect explicit.

| Earlier sample | At 10% | At 25% |
|---|---:|---:|
| Unfinished searches across the 17 lines | 12 | 4 |
| Screen CPU on the 17 lines | 1.95 s | 5.98 s |
| Complete lines among 840 earlier CP alternatives | 739 | 740 |
| Screen CPU on those alternatives | 12.28 s | 21.83 s |

The 840 alternatives include every row and column, counting each cell
twice. A line is complete when every screen finished. The times exclude
the cost of descendants. In that sample 24% through 30% gave the same
decisions. Neither sample distinguishes a quarter alone from a quarter
with an absolute ceiling of ten. No general optimum follows from these
data.

## A new test at 57 free assignments

The [full solve](../full_solve.md) identified two 57-free cases just
above the absolute ceiling. A29 fixes `44:58,43:45,1:29`. B29 reverses
the first two columns, fixing `44:45,43:58,1:29`. Both choose row 22.
We kept the first screen at 20,000 visits per child and the retry at
500,000 additional visits. Both policies use the staged parent search
and the same frozen and live probes.

| Case | Limited after the first screen | Fraction | Excluded on retry | Still open | Extra visits | Retry CPU |
|---|---:|---:|---:|---:|---:|---:|
| A29 | 13 | 22.81% | 8 | 5 | 3,104,810 | 19.68 s |
| B29 | 14 | 24.56% | 9 | 5 | 3,475,876 | 21.13 s |

The old ceiling suppresses both retries. Removing it lets the solver
try up to 14 children. A hypothetical 24% gate admits only A29.
At 25% both qualify. The same five children survive in both cases,
assigning row 22 to columns 9, 12, 31, 48 or 56. The parent bounds,
branching lines, first-pass visit counts and shared child inputs match
between policies.

## Total solver CPU

| Case | With ceiling of ten | Quarter alone | Saving |
|---|---:|---:|---:|
| A29 | 5,991.78 s | 4,673.56 s | 22.00% |
| B29 | 5,785.88 s | 4,339.34 s | 25.00% |
| **Combined** | **11,777.66 s** | **9,012.90 s** | **23.47%** |

We ran the four parents independently on one Linux host. Both policies
started each case with the same warm state and a cutoff of 608,215,055.
We then solved every distinct child once, charging the same measured
cost to both policies for a shared leaf. All 27 children closed at their
initial node, before a further child screen could use the new setting.
The paired totals include the full parent and child solves. The common
work of generating the original depth-three inputs is outside the
comparison.

The extra RC walks cost 40.80 CPU seconds across both parents.
Total parent CPU rose by 69.12 seconds, including the walks and timing
variation elsewhere. The 17 omitted leaves took 2,833.88 seconds to
solve. After paying the entire parent increase, the saving was
**2,764.76 seconds**, or just over 46 CPU minutes.

Fifteen omitted leaves closed in the first DNN phase. The other two,
both `22:30`, needed the cut phase and accounted for 1,150.29 seconds.
The four leaves with `22:31` and `22:48` survived and cost 3,735.47
seconds. This concentration explains why removing 63% of the children
saved 23% of the total CPU.

## Interpretation

Use `cut.rc_child_retry_cap = 0` with `cut.rc_child_retry = 500000` for
the next Taillard test. The cap defaults to 10 to preserve existing
recipes. Zero keeps the quarter-line rule and removes only the absolute
ceiling. A zero visit budget still turns off retries. Keep the same
build for a running solve because adding this policy key changes the
settings hash.

These are related, deliberately selected cases. They support retrying
at 13/57 and 14/57. They tell us little about where to stop beyond a
quarter. A useful next comparison is the pair of 57-free `1:24` lines
in the previous cloud tree, which had 15 and 20 survivors, all leaves.
Hold the visit budgets fixed and measure the cost of misses before
widening the fractional limit.

[Reproduction](reproduce.md) · [Per-child CPU](leaves.csv) ·
[Summary](summary.txt) · [Parent and leaf traces](traces.zip) ·
[Input hashes](inputs.sha256)
