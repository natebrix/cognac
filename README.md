# cognac
A branch-and-bound solver for the Quadratic Assignment Problem: the code of the 2000 nug30 solve
(Anstreicher, Brixius, Goux and Linderoth), grown since October 2026 with the DNN bound, strong
branching and a coordinator for runs on EC2. Until Dec 2, 2026 it was the `cognac` branch of
[natebrix/qap](https://github.com/natebrix/qap), which keeps the 2000 code (`master`) and the
experiment branches (`claude/*`, `research/*`). This repository's history is that branch's, commit
for commit. The tag `run/nug30-2026-11-16-m2pro` preserves the nug30 run at `5f644a13`.

See [RUNNING.md](RUNNING.md) for how to build, run, and benchmark the branch-and-bound solver, and [CONTRIBUTING.md](CONTRIBUTING.md) for how collaborators measure and log the impact of changes.

Start new work from **`main`**. The [solver integration notes](docs/solver_integration.md)
cover the sko49 recipe, optional cuts, and how to resume runs from earlier builds.

[Follow one node through the solver](docs/architecture.md) from the nug12 root to a saved frontier.

## Archived branches

Each annotated tag preserves the last commit of the branch named after the `archive/` prefix.
To inspect a snapshot without switching branches, run `git fetch origin --tags` and
`git show archive/cheap-branch:experiments/cheap_branch/README.md`.

| Tag | Commit | Contents |
|---|---|---|
| [`archive/cheap-branch`](https://github.com/natebrix/cognac/tree/archive/cheap-branch) | `f245405a` | Branching rules, strong branching benchmarks, recipes and laptop logs |
| [`archive/sb-continuation-reuse`](https://github.com/natebrix/cognac/tree/archive/sb-continuation-reuse) | `c9d4381e` | ADMM continuation experiments and three rounds of sko49 laptop results |
| [`archive/claude/solver-paper`](https://github.com/natebrix/cognac/tree/archive/claude/solver-paper) | `da1128dd` | Early solver paper draft, reviews and fact checks |
| [`archive/deploy/wil50-261126`](https://github.com/natebrix/cognac/tree/archive/deploy/wil50-261126) | `2b81342a` | Deployed wil50 coordinator and worker history, including `125ff0f7` |
