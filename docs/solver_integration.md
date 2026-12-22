# Starting a new run after the December 2026 integration

Use `main` for new work. It combines the reduced-cost search, branching and
survey tools from `research/triangle-slack` with the coordinator fixes, both
families of cut extensions and the ADMM memory changes. Existing recipes and
the phase 1 defaults are unchanged.

## Which settings to use

For a new sko49 comparison, start with
[`sko49_rc_both.par`](../infra/phase1/recipes/sko49_rc_both.par).
It screens children with two-sided reduced costs, automatic scaling and a
20,000-visit limit. It leaves live probes off. Change one option at a time
and measure total solver CPU for a checked tree. Wall time also depends on
the hosts and the distribution of work.

| Question | Where to start |
|---|---|
| How much do regional count rows help? | [tai80b_hyper.par](../infra/phase1/recipes/tai80b_hyper.par) adds `cut.hyper` to [tai80b_frontier.par](../infra/phase1/recipes/tai80b_frontier.par). |
| Can we separate across different clusters? | `cut.clusters` defines a partition. `cut.cc` budgets triangles and five-point rows across clusters. `cut.pent` searches within a region. [tai80b_transform.par](../infra/phase1/recipes/tai80b_transform.par) combines several experiments. |
| Can we spend less per iteration? | [sko42_admm.par](../infra/phase1/recipes/sko42_admm.par) changes `dnn.cheb_adapt`, `dnn.refresh`, `cut.warm_basis` and `cut.cp_lazycert` together. |
| Can we reduce the memory cost of RC? | [`cut.rc_compact`](../experiments/triangle_slack/frontier_review/packing/production/) streams the residual and widens the pair table to 64 bits if needed. |

The regional and cluster searches share one projector, certificate calculation
and warm cut pool. The solver keeps the first solve's state for children when
the cut phase exports no pool. If projection fails while checking a certificate,
the solver restores the original objective before checking any saved multiplier.

**Interchange rows require special care.** An optimum cannot improve by
swapping two assignments. A swap can move a permutation outside the current
subtree. A bound using `cut.swap` can prune in a search for a global optimum,
but it need not bound the minimum over all completions of a particular node.
Leave it off when the latter is the claim to be checked.

## What the experiments support

Both sko42 runs reached 15,812. The [fast run](../infra/phase1/runs/sko42-admm-fast/compare.txt)
used 185.7 CPU hours against 201.3 for the
[replacement control](../infra/phase1/runs/sko42-admm-base2/compare.txt).
The 7.8% saving fell short of the [15% threshold](../infra/phase1/specs/sko42-admm.spec).
The runs used different hosts, and CPU per DNN iteration also differed.
The fast recipe remains an option.

The [frontier review](../experiments/triangle_slack/frontier_review/) explains
why there is only one RC implementation. The two-sided first pass and lossless
packing are already available. A proposed cache had
[no hits](../experiments/triangle_slack/frontier_review/coverage/) in two
complete tai60b trees. A [gap limit](../experiments/triangle_slack/frontier_review/gap/)
would also have skipped three useful parent bound increases on seven tai80b
nodes. Neither observation measures a whole-solve gain from the proposed change.

## Existing runs

Keep the original solver, parameters and symmetry files for work in progress.
The v11 checkpoint checks the problem and effective symmetries. The settings
hash is a separate check. Earlier DNN builds can have a different hash even
when new RC controls are off. Compare `--print-blocks` and `--print-settings`
before moving a run. Only use `--allow-legacy-state` after independently
verifying the instance and symmetries of a pre-v11 file.

For the solve pinned to `335c554e`, the coordinator-only retention change
at `db24ab58` preserves that solver. The [coordinator guide](../coord/README.md)
covers recovery and optional retention. Retention requires a paused, drained
solve. It protects files still present and cannot recover earlier deletions.

## Rechecking the integration

Run `make test` for the standard checks. Its `make rows` target compares the
grouped projector with dense matrices, exercises both assignment axes and
checks mixed-cut bounds against enumeration through a checkpoint round trip.
Use `make continuationcheck`, `make dnncheck`, `make transform` and
`python3 tests/rcbound_integration.py` for the additional DNN, memory and
reduced-cost checks. `make lapackcheck` deliberately makes the double refinement fail.
The two LAPACK diagnostics are expected. Each recovered bound must match the
previous check and stay below the optimum of 396 computed by enumeration.
See [RUNNING.md](../RUNNING.md) for the settings table.
