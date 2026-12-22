# Held-out warm sibling protocol

Fixed before observing new certificates. Use only archived branching nodes
with recorded CP bounds. Exclude parents on any pilot path and last fixes
already probed at the same depth. At each size, choose the largest remaining
sibling group straddling a 100,000 gap (break ties by parent key) and test its
smallest and largest gap (tie-break on the fix). Keep early prunes and failures
in the report. Do not replace them.

Use the original warm diagnostic, including its 300-iteration cold parent first
solve and fp32 transfer. The archive contains no warm states. Replay from the
immediate parent, not all the way from the root. Compare the staged search
(+100k, then +50k to cutoff, no explicit triangle term) with continued CP
on every open child. Allow five wall seconds including raw input preparation
and GL per search and five additional CPU seconds of CP, one BLAS thread.
Count a prune only if the bound passes the archived cutoff. Record completed
gains, interruptions and time including unsuccessful attempts. Separately
compare against an outer-only search on the same staged targets and budget.

## Separate lookahead diagnostic

On each open node, take the actual archived branching row or column. Compare
four nested screens at the full cutoff, always before seeing any child DNN
bound. Test the forced assignment's outer reduced cost, then the constrained
outer LAP, then the same LAP including all pair costs incident to the forced
assignment, then at most 20,000 two-level search visits per surviving child.
A budget exit leaves that child open. Count children proved and charge the
entire line including failures. Count the historical CPU in the corresponding
child subtrees separately, with no extrapolation to speedup. Do not combine
those counts with the parent search. In particular, the lookahead arm can
give useful information even when the parent target is too hard.
