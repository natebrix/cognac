# Frontier RC ideas tested against the current solver

Gemini Carbon's December 14 note and the
[rc-frontier experiments](https://github.com/natebrix/cognac/tree/40133b4d/experiments/triangle_slack/frontier)
suggested several changes for sko49 and tai80b. We tested the most
promising ideas against [the percentage build](https://github.com/natebrix/cognac/tree/ed22e872).
The branches diverged before the latest retry controls. We carried
one change into the solver and kept the remaining experiments separate.

## What to run

1. Keep [tai60b-p36](../../../infra/phase1/specs/tai60b-p36.spec)
   unchanged. Compare total solver CPU with
   [tai60b-retry](../selective/full_solve.md). The new experiment
   allows [36% of the line](../selective/threshold/) and removes the
   ten-child ceiling. It retains the original first pass and CP probes.
2. Run [sko42-rc-screen](../../../infra/phase1/specs/sko42-rc-screen.spec)
   as an independent paired comparison. Both arms use automatic
   scaling and 20,000 visits per child. Only the second sets
   `cut.rc_child_two_sided = 1`. Compare total solver CPU, including
   unsuccessful screens, and report elapsed time separately.

The two-sided option retains the dual prices of the forced assignment
problem and can branch on a row or column. Cognac already had that
routine for retries. Making it available on the first pass reaches
wide lines where the retry rule would skip every child. The default
is off. The [setting](../../../RUNNING.md) changes the search within
the initial visit allowance. It grants no additional visits. As with
other settings changes, use the original build to resume old checkpoints.

## What changed the decision

| Study | Evidence | Implication |
|---|---|---|
| [Warm sko49t](grid/) | Across two 43-child lines, first-pass exclusions rose from 5 to 16. The eleven extra children all closed in their first DNN phase. Their CPU less the screening cost difference was 69.55 s. | Test the first pass on a full solve before changing defaults. Ten of the eleven gains came from one line. |
| [Four expensive tai60b leaves](twins/) | Transferring a certificate worked on two of four targets. At matched CP progress and search limits each successful target was easier using its own certificate. | First test a larger local probe at step 500. Keep transfer in mind when a source can finish well ahead of its twin. |
| [Twin availability](coverage/) | In the completed retry tree, 184 of 185 pairs through depth six crossed root children. There were zero opportunities for reuse inside a single solver process on committed work in either completed tree. | A useful cache needs communication or a different work partition. |
| [Packed initialization](packing/) | Streaming and compact pairs cut incremental heap from 164 to 43 MiB on two 57-free certificates. The synthetic 80-free test went from 629 to 160 MiB and initialized 1.66 times as fast. | Prioritize this for tai80b memory tests. Measure whole-worker memory and CPU before increasing concurrency. |
| [Probe and gap audit](gap/) | CP step 250 made no proofs in 418 live and 348 retry attempts on overlapping trees. The checks used about 0.2% of each run's CPU. Seven open tai80b pilot nodes spent 759.69 CPU seconds on RC, with no child exclusions and three improved parent bounds. | Test moving the step-250 allowance to step 500. Test a 1% shortfall limit separately on tai80b, accounting for lost parent improvements. |

The note's CP acceleration evidence comes from tai25b through tai35b.
Check it against a matched warm tai80b trajectory before combining
it with any RC changes. Convergence determines which certificates
are available to the probes. The proposed 0.3% grid shortfall gate
also needs a fresh check under two-sided screening.

The small warm replays estimate marginal effects. They cannot
establish a speedup for a complete cloud solve. Each study above
includes its data, checks and reproduction instructions.
