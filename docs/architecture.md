# Following a node through Cognac

Start at [`bnb()`](../latest/bnb.C). The full search and a Knuth dive both
bound the same node and build the same ordered list of children. The full
search pushes the survivors. A dive draws one and uses its probability to
weight later work.

## A root you can follow by hand

From the repository root, build the solver and stop after branching at the
root of nug12. The input bound is the known optimum of 578.

```sh
make solver
(
  cd latest
  work=$(mktemp -d)
  QAP_NODE_TRACE="$work/tree" ./bnbdrv -p PARAM/default.par -s SYM/nug12.sym \
    -u 578 -d 0 -o "$work/frontier" ../qaplib/nug12.dat
  head -1 "$work/tree"
  grep '^nodes ' "$work/frontier"
  echo "$work"
)
```

With the default recipe the root trace includes `B 0 r4 4`. The root
branched, used strategy block 0, chose row 4 in the original zero-based
numbering, and left four children. The saved frontier reports `nodes 4`.
The trace's final field is CPU seconds. The comment above `trace_fixes`
in [bnb.C](../latest/bnb.C) describes the fields. See
[RUNNING.md](../RUNNING.md) for the commands to resume.

## Where to read next

| Question | Start here | What to check |
|---|---|---|
| Which recipe applies? | [driver.C](../latest/driver.C), [params.C](../latest/params.C), [settings.C](../latest/settings.C) | `params_read` resolves named blocks. `params_select` picks the first match. Each solve takes a copy of its block's DNN settings before adding node-specific data. |
| How does an assignment reduce the problem? | [assign.C](../latest/assign.C), [qap.C](../latest/qap.C) | Follow `QAPAssignment::fix` and `reduceQAP`. Free rows and columns are numbered locally in the reduced matrices. |
| Where does a child's predicted bound come from? | [qpbnd.C](../latest/qpbnd.C), [fw.C](../latest/fw.C), [branch.C](../latest/branch.C) | The QPB value and its reduced costs come from the same relaxation. Keep that pair together even if DNN raises the node bound. |
| What proves a DNN bound? | [dnn.C](../latest/dnn.C), [dnncut.C](../latest/dnncut.C) | Follow `dnn_bound`, `CertObjective` and `certify`. The cut term uses scratch storage. The original objective remains available if refinement fails. |
| Which children can be skipped? | [branch.h](../latest/branch.h), [bnb.C](../latest/bnb.C), [rcbound.C](../latest/rcbound.C), [geo.C](../latest/geo.C) | `branch` returns the chosen row or column even when no child survives. Strong-branch reuse, reduced-cost screening and geographic packets filter children in order through `compact_children`. |
| How is work estimated? | [estimate.C](../latest/estimate.C), [dives.py](../coord/dives.py) | `draw_dive_child` samples from the survivors. Fresh child QPB scoring costs estimator CPU. `draw_survivor` implements the separate survivor estimator. |
| What survives a restart? | [state.h](../latest/state.h), [state.C](../latest/state.C), [state.py](../coord/state.py) | Check the problem identity, settings record and warm references. The coordinator and [local parallel runner](../bench/parallel.py) share the Python reader and writer. |
| Who owns unfinished work? | [coordinator.py](../coord/coordinator.py), [worker.py](../coord/worker.py) | Follow `init_run`, `Worker._run_unit` and `Coordinator.merge_ready`. A temporary local copy can go away once the backend owns the state and any referenced warm data. |

## Three review checks

1. **Will the same tree be searched?** For a refactor, compare the ordered
   node traces, ignoring CPU time. A change in the chosen line or the
   surviving children matters even if both runs find the same optimum.
   Use `make regression nodetrace`.
2. **Is every prune still valid?** Run `make bruteforce rcboundcheck`.
   For a certificate change, also run `make lapackcheck continuationcheck`.
   The LAPACK test deliberately injects failures and checks the saved bound.
3. **Can a run be stopped and resumed?** Run `make resume parallel coord`.
   For a change to warm-state storage, add `make shipcheck`. A change to
   the build flags can be checked with `make buildcheck` in an isolated copy.

See [CONTRIBUTING.md](../CONTRIBUTING.md) for the standard benchmark and
[the integration notes](solver_integration.md) for the measured recipes.
