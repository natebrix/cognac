# Run specs: a launch from a committed file

`infra/phase1/start.sh --spec infra/phase1/specs/NAME.spec` launches what the file says, with no
questions but the last ("Launch?"; `--yes` answers it). The file must be committed as it is: the
run's record (`runs/RUN/spec.txt`, a copy of it) names it at that commit, and the record is
committed and pushed once the run is launched (`--no-commit`: not). Why: on Nov 18 an A/B arm went
out with a unit-sizing line cut short at a prompt, so its arms differed in tracing as well as in
`cut.zone` (`docs/review_nov18_runs.md`, items 2 and 5).

A spec is a shell file of `KEY=value` lines (sourced, as `recipes/*.sh`); an unknown key is an error.
A key it leaves out takes `start.sh`'s default, as Enter would.

| key | what | default |
|---|---|---|
| `PROBLEM` | the QAPLIB name (required) | |
| `RUN` | the run's name; with `ARMS`, each arm's is `RUN-ARM` | `PROBLEM-YYMMDD` |
| `PARAMS` | the params file, relative to the repository | `recipes/defaults.txt`'s |
| `ARMS` | an A/B: `"NAME=PARAMS NAME=PARAMS ..."`, one run per arm, identical but for the params file (instead of `PARAMS`) | |
| `INCUMBENT` | a number, or `none` | the best known + the grid's step |
| `DATA`, `FLAGS` | the data file; the solver flags (`none`: none) | the grid copy and its symmetry |
| `UNITS` | the unit sizing (`qapctl init`'s options) | 20-minute units, `--trace` |
| `VISIBILITY` | `public` or `private` | `public` |
| `ESTIMATE` | `SOLVE_HOURS:DIVE_SECONDS[:B[:SAMPLE[:unif\|qpb]]]`, or `none` for a solve. B: `aBETA` survivor dives weighted exp(BETA s), s a survivor's DNN shortfall (0.03 on the grid instances); `kQ` Knuth's dives, g^Q of the QPB gap; a number b, survivor dives weighted exp(b s / the depth's median) | `none` |
| `ESTIMATE_ENV` | more estimator settings for every dives unit, `QAP_EST_X=V` separated by spaces: `QAP_EST_MIN_DIVES=5` (dives every branched open node gets whatever the budget), `QAP_EST_SAMPLE_DEPTHS=3:1,4:0.2,5:0.03` (the sampling rate by depth), `QAP_EST_DNN_TRACE=1` (the worker keeps the DNN trace of every node the estimator bounds; `collect.sh` puts it in `runs/RUN/dives/dnn.txt.gz`). Each must be a setting the solver registers (`latest/settings.C`; `start.sh` checks): the coordinating instance exports them and its gates run the solver with them | none |
| `FROM` | The source of a `DIVES` or `SAMPLE` run. Normally paused with its units back in the queue. The level, row and tail surveys below can also use a timed-out fleet's saved inputs. The source remains unchanged. | none |
| `DIVES` | with `FROM`: this run is a dives run of FROM's paused frontier, `DIVE_SECONDS[:B[:SAMPLE[:unif\|qpb]]]` as in `ESTIMATE` (no solve phase: a second estimate of the same open nodes, e.g. with the estimator fixed; FROM's params and incumbent, so no `PARAMS`, `ARMS` or `INCUMBENT`; `ESTIMATE_ENV` for the estimator's settings). Its readout is its own | none |
| `SAMPLE` | with `FROM`: this run starts from a sample of FROM's open nodes, `DEPTH:COUNT,...`, drawn in proportion to the square root of their subtrees' estimates in a dives run of FROM, and solves them to the end under `PARAMS` or each arm of `ARMS` (`coord/sample.py`: every arm the same nodes; `experiments/estimates_nov19/paired.py` compares them). The data file, flags and incumbent must be FROM's | none |
| `SAMPLE=rows:I:JS:RS:K` | Compare overlapping partitions under fixes I→j for columns JS. RS can be comma-separated rival rows including the recorded row, or a dotted list of lines per parent, recorded row first, as in `rows:6:20,36:r75.r11.c49,r9.r75.c7:2`. A shared assignment and its draws run once. All original children must still be pending. Bound every depth-two assignment and sample up to K children of each survivor at depth three. Use a private traced run with the unchanged source recipe and no extra flags, guide, ARMS or SAMPLE_BY. | none |
| `SAMPLE=level:D:K` | At depth D draw up to K remaining children uniformly per parent with `SAMPLE_SEED`. Bound each sampled node once and record its immediate branching outcome. Use `VISIBILITY=private`, traced units and the source recipe. Omit `ARMS` and `SAMPLE_BY`. | none |
| `SAMPLE=tail:PRIOR:K:R:D[:...]` | Follow a finished depth-two survey PRIOR of FROM. At depth three draw up to K remaining children per known parent and R per replayed branching draw. The remaining counts apply to both groups from depth four on, repeating the last count until closure. Each count must be at least two. Use the same private traced recipe without a guide, arms, estimate or SAMPLE_BY. | none |
| `SAMPLE_BY`, `SAMPLE_SEED` | The dives run for the size-weighted sample and the draw's seed for any sample. | FROM's own dives run, seed 1 |
| `ARMS_ENV` | with `ARMS`: an arm's own solver environment, `NAME:K=V` items separated by spaces (an experiment setting no params file holds, e.g. `cross5:DNN_ADMM_WARM_BETA=0.1:30:0.36:1`) | none |
| `ESTIMATE_DECIDE` | the estimate's decision point (`coord/README.md`): when its pilot says the dives would cost over this share of the rest of the tree, they stop and the solve goes on to the end; `off`: the dives always run to the end | `0.15` |
| `WORKERS` | the worker group's size | 1 |
| `WORKER_TYPE`, `WORKER_TYPES` | the worker type; the group's types | `c7a.16xlarge`; it and `m7a`, `r7a` |
| `MARKET` | the workers: `spot` or `on-demand` | `spot` |
| `WORKER_SLOTS`, `COORD_TYPE`, `COORD_SLOTS` | slots per worker; the coordinator (on demand) and its slots | the cores (by memory); `c7a.2xlarge`, 7 |
| `HOURS`, `DISK` | the time limit; GB per instance | 240; 100 |

Before a spec launches anything: `start.sh --spec F --dry-run --yes` prints every AWS call it would
make. `collect.sh RUN` (or `RUN-ARM`) then shows the run, and its readout once it is done.

For a level, row or tail survey, wait until the source coordinator and all workers have shut down
and the worker group wants zero instances. The ledger can still say `running` with outstanding
leases. Leave the source idle while the sample is initialized. No manual pause, requeue or
dives run is needed. A single-level sample stops at the chosen depth. Row comparisons stop after one additional sampled level.

| spec | what |
|---|---|
| [tai60b-hyper.spec](tai60b-hyper.spec) | Count rows on a whole tree: `tai60b_probe2m.par` against the same recipe with `cut.hyper = 10000:6:1000`, both arms at one commit, as `tai60b-geo` was run. The baseline on record is 740 nodes and 58.1 CPU h; the on arm's root, run on one core, is 606,816,823 with 45 children against 605,515,697 with 52. |
| [tai80b-rows.spec](tai80b-rows.spec) | [Compare rows 11 and 75](../../../experiments/triangle_slack/tai80b/choices/rows.md) under 6:20 and 6:36. One private run with 194 slots and a fourteen-hour limit. |
| [tai80b-hyper-frontier.spec](tai80b-hyper-frontier.spec) | `tai80b-frontier` again with count rows from the root (`tai80b_hyper.par`: the frontier's recipe plus `cut.hyper = 10000:6:1000`), the same machines and hours. On record without them: 70 of 80 root children branch into 5,457. |
| [tai80b-hyper-depth2.spec](tai80b-hyper-depth2.spec) | `tai80b-depth2` again from `tai80b-hyper-frontier`, the same seed. Report it with `experiments/triangle_slack/tai80b/depth2.py --run tai80b-hyper-depth2`. On record without count rows: 2,034 of 5,457 depth-two nodes branch, 6,277 CPU h. |
| [tai80b-hyper-tail.spec](tai80b-hyper-tail.spec) | Sample descendants of the 147 branching parents in `tai80b-hyper-frontier` and replay the 47 branching draws from `tai80b-hyper-depth2`. The private survey has 242 solver slots and an 18-hour limit. Neither source changes. |
| [tai80b-depth2.spec](tai80b-depth2.spec) | Up to four remaining grandchildren per branching root child from `tai80b-frontier`, 146 slots, ten hours at most. |
| `nug30-smoke.spec` | the first run on worker groups: nug30 (about 1,300 CPU s) on one worker; checks the group's start, the worker joining, the group's 0 at the end |
| `nug30.spec` | nug30 from 6,126 (the best known + 2) under today's `nug30.par` on one worker, traced and public: the solver paper's Table tab:nug30 (Dec 5) |
| `tai50b-est.spec` | an estimate of tai50b under its current recipe (rule 9 at the bottom), whose tree is known: tai50b-r9's 6,629 nodes and 117 core-hours |
| `sko42-zone.spec` | the `cut.zone` A/B on sko42, 0.010 against 0.025, from scratch (the Nov 18 arms differed in tracing and were both reclaimed) |
| `sko42.spec` | sko42 to the end under `sko42.par` of Nov 19: `cut.zone 0.025` and the bound lab's sko49 policy block (also in `sko49.par`); a guide to sko49, and the block's whole-tree effect against `sko42-zone-261119-z25` (`experiments/estimates/sko42/zone_nov19/`) |
| `sko42-est.spec` | the dives estimator against a known tree: sko42 as sko42-261120b solved it (539 CPU h), estimated as tho40 was (k1.5, 900 s, 5 dives at least, sampling by depth) from a 0.3 h solve, the decision point off, four workers |
| `sko42-est2.spec` | sko42-est-261121b's paused frontier dived again with the estimator's DNN trace (`QAP_EST_DNN_TRACE=1`), its settings otherwise: the iterations of the nodes it bounds against the same nodes in sko42-261120b, and a second draw of the estimate |
| `tho40-est.spec` | a second estimate of tho40 under tho40c with the first's diagnosis applied: 5 dives at least per branched open node, sampling by depth |
| `tho40-est3.spec` | tho40-est2-261119's paused frontier dived again with the estimator fixed (strata states spilled, not dropped; Nov 19): est2's settings otherwise, so the difference is the fix (est2: 239 c7a CPU-days read, 196 corrected) |
| `tho40-tune.spec` | tho40's first tuning round: four arms (tho40c; `branch.xbar_lines 4`; `dnn.cross_first 5` with a warm penalty schedule; `cut.zone 0.03`) on the same sample of tho40-est2's open nodes, 50 at depth 3 and 100 at depth 4, side by side; about 150 CPU h an arm |
| `tho40.spec` | tho40 to the end under tho40c_sb (tho40c with DNN strong branching at the root and depth 1), public and traced, four workers: about 6,700-7,300 CPU h under tho40c by est3 and the tuning arms' solved sample, about 28 h, after about 4 core-hours for the root and up to 2.6 for each of the 12 depth-1 nodes |
| `wil50-est.spec` | a first estimate of wil50 under the best guess at its settings, `recipes/wil50_d2r10_g150xl2.par` (`wil50_d2r10.par` with the screening's two candidates, Nov 24), as tho40 and sko42 were estimated, from a 1.5 h solve on four workers (the depth-3 frontier and part of depth 4), the decision point off, 10 h at most; by the two checks (sko42 0.60 of the solved tree, tho40 0.99) the tree is 1.0 to 1.7 times its reading |
| `wil50-tune.spec` | wil50's tuning round: the 2 x 2 of the estimate's two candidates (`cut.cp_wc_gap` with `cut.cp_extrap`; `branch.xbar_lines = 2`) on the same sample of `wil50-est-261124`'s open nodes, 150 at depth 4, side by side; about 175 CPU h an arm, and a check of the dives at depth 4 |
| `sko42-ab.spec` | rule 12 against rule 9 from depth 3 down on sko42 from scratch, side by side (`sko42_d2r10_sb_early_r12.par`, `sko42_d2r10_sb_early.par`, the default): a record attempt in CPU time against sko42-261124's 327 CPU h, and rule 12 where its gate is open at every node; one worker an arm, 24 h at most |
| `tai50b-ab.spec` | rule 12 against rule 9 on tai50b from scratch, side by side (`tai50b_r12.par`, `tai50b_r9.par`): rule 12's first run and a record attempt in CPU time, against tai50b-r9's 116.5 CPU h; one worker an arm, 24 h at most |
| `sko49-est-rc.spec` | [Fresh sko49 estimate](../../../experiments/estimates/sko49/refresh.md) with two-sided RC screening, 12 hours of solve work before survivor dives, 25% sampling at depth 4, six workers, 60-hour limit and automatic continuation off |
| `sko49-est.spec` | an estimate of sko49 under `recipes/sko49_d2r10_sb.par` with survivor dives weighted exp(0.03 s) (`a0.03`: the DNN bound's law, `experiments/estimator_replay` round 5), from a 10 h solve that gets past the root's and the ten depth-1 strong-branching firings; open nodes sampled 0.15 at depth 3, 0.1 at 4, 0.03 deeper, two dives at least each; the decision point off; six workers (the 300-vCPU Spot quota), 36 h at most. Its gate, the replay of wil50-261126's tree, passed on Dec 3 (round 6) |
| `sko49-tune.spec` | sko49's tuning round, from `sko49-est-261204`'s pause: four arms each adding one change (`base`, the estimate's recipe; `xl2`, `branch.xbar_lines = 2`; `r12`, rule 12 from depth 3 down; `r12g`, wil50's cut-phase pair) on the same sample of its open nodes, 150 at depth 4, side by side, one worker an arm; the sample's cost first, by `sample_design.py` on the collected estimate |
| `tai60b.spec` | tai60b to the end a second time under `recipes/tai60b.par` (rule 9 in the last row, where the run of record tai60b-261117 had rule 2; nothing else changed), traced and public, four m7a workers: for the solver paper, so that every first-time solve is under one family of settings |
