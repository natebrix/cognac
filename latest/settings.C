// The settings registry: see settings.h.
#include "settings.h"
#include "rcbound.h"

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <cerrno>
#include <climits>
#include <fstream>
#include <iostream>
#include <sstream>
#include <vector>

extern char **environ;

static const double INF = 1e300;

// The table. Defaults are the solver's behaviour with nothing set (the nug30
// record recipe of Nov 8 2026 for the DNN bound). A policy entry has a key
// and the environment name it had before Phase 2 (an error naming the key
// now); experiment, run and diagnostic entries have an environment name.
#define POLICY(key, old, type, def, lo, hi, desc) {key, NULL, old, type, def, lo, hi, SET_POLICY, desc}
#define ENVVAR(env, type, def, lo, hi, cls, desc) {NULL, env, NULL, type, def, lo, hi, cls, desc}
static Setting TABLE[] = {
  // ---- the DNN bound (bnb.C, dnn.C)
  POLICY("dnn.maxgap", NULL, 'd', "1", 0, INF, "the DNN bound only at nodes whose own relative gap (inc - QPB)/(inc - root QPB) is at most this"),
  POLICY("dnn.giveup", NULL, 'i', "0", 0, 100000000, "give up on a hopeless node after this many iterations (0: never)"),
  POLICY("dnn.warm", NULL, 'i', "0", 0, 1, "1: a child's ADMM starts from its parent's final state"),
  POLICY("dnn.packet_geo", NULL, 'i', "0", 0, 1, "1 enables warm complement proofs after RC for a dominant cell or location component. Requires dnn.warm = 1 and pool.on = 1."),
  POLICY("dnn.giveup_warm", "QAP_DNN_GIVEUP_WARM", 'i', "0", 0, 100000000, "a warm-started node gives up after this many iterations instead of dnn.giveup (0: the same floor; the cut phase is unaffected)"),
  POLICY("dnn.ext", "QAP_DNN_EXT", 'i', "20", 0, 1000, "below the deepest depth at which a block lists the DNN bound, a child of a DNN miss keeps it for this many levels, with [settings]' DNN values"),
  POLICY("dnn.gamma1", "QAP_DNN_GAMMA1", 'd', "1.0", 0, 2, "Peaceman-Rachford first dual step (0: none)"),
  POLICY("dnn.gamma", "QAP_DNN_GAMMA", 'd', "1.0", 0, 2, "ADMM dual step length"),
  POLICY("dnn.cheb", "QAP_DNN_CHEB", 'i', "3", 1, 12, "Chebyshev filter degree of the subspace eigensolver"),
  POLICY("dnn.cheb_adapt", NULL, 'i', "0", 0, 2, "adaptive Chebyshev filter degree: 0 fixed dnn.cheb, 1 drop to 2 after 10 steps, 2 drop to 1 after 10 steps (keeps dnn.cheb after refresh/grow)"),
  POLICY("dnn.tight_lam", "QAP_DNN_TIGHT_LAM", 'i', "2", 0, 10, "the filter's upper end lam_hi from this many Lanczos steps (0: off)"),
  POLICY("dnn.gap_ratio", "QAP_DNN_GAP_RATIO", 'd', "0", 0, INF, "gap-ratio give-up rule in place of the extrapolation (0: off)"),
  POLICY("dnn.gu_zone", "QAP_DNN_GU_ZONE", 'd', "0.003", 0, 1,
         "a give-up within this fraction of the cutoff is confirmed 100 iterations later (0: off)"),
  POLICY("dnn.beta", "QAP_DNN_BETA", 'd', "0.21", 1e-6, 100, "ADMM penalty, as a multiple of dnn.py's m/3"),
  POLICY("dnn.refresh", "QAP_DNN_REFRESH", 'i', "120", 1, 1000000, "full eigendecomposition every this many iterations"),
  POLICY("dnn.warm_y", "QAP_DNN_WARM_Y", 'i', "2", 0, 2,
         "a child starts from its parent's Y too: 0 Z only, 1 restricted, 2 conditioned on its assignment"),
  POLICY("dnn.beta_sched", "DNN_BETA_SCHED", 's', "w=0.36", 0, 0,
         "ADMM penalty schedule: two,f=F,t=T (F x base until iteration T), w=FW (warm calls), wc=FC (a cut phase's solve); e.g. two,f=1.6667,t=60,w=0.25,wc=0.7 (\"\": off)"),
  POLICY("dnn.cross", "DNN_ADMM_CROSS", 'i', "2", 0, 100, "extra certificates at the predicted cutoff crossing (0: off)"),
  POLICY("dnn.cross_first", "DNN_ADMM_CROSS_FIRST", 'i', "0", 0, 1000, "with dnn.cross: one more extra certificate at this iteration of a warm call (0: off)"),
  POLICY("dnn.lazycert", "DNN_CORE_LAZYCERT", 'i', "1", 0, 1, "1: Rump's test only at checks that can decide something"),
  POLICY("dnn.amx", "DNN_AMX", 'i', "0", 0, 2, "AMX bf16 kernels: 1 W*Y, 2 also CholQR and Rayleigh-Ritz (no effect without AMX)"),
  POLICY("ship.bits", "QAP_DNN_SHIP", 'i', "32", 0, 64, "the parent's DNN state in state files: 0 none, 16 bf16, 32 fp32, 64 fp64"),
  // ---- the cut phase and the pool (bnb.C, dnncut.C)
  POLICY("cut.zone", "QAP_DNN_CUT_ZONE", 'd', "0", 0, 1,
         "run the cut phase when the uncut bound ends within this fraction of |incumbent| of the cutoff (0: off)"),
  POLICY("cut.side", "QAP_DNN_CUT_SIDE", 'i', "0", 0, 1, "regions over the first (0) or the second (1) matrix"),
  POLICY("cut.grid", "QAP_DNN_CUT_GRID", 's', "", 0, 0, "R:C grid whose prefixes are the regions (unset: prefixes of the free elements)"),
  POLICY("cut.regions", "QAP_DNN_CUT_REGIONS", 's', "", 0, 0, "file of regions, one per line: original indices of cut.side (any sets; with cut.grid, added to its prefixes)"),
  POLICY("cut.regions.hash", NULL, 's', "", 0, 0, "FNV-1a of the cut.regions file's bytes (set by bnbdrv; a resume with another file fails the -r check)"),
  POLICY("cut.clusters", NULL, 's', "", 0, 0, "disjoint cluster partition for cross-cluster cuts: file path (one cluster per line, original indices of cut.side) or auto:K (UPGMA clustering into K clusters)"),
  POLICY("cut.clusters.hash", NULL, 's', "", 0, 0, "FNV-1a of the cut.clusters file's bytes (set by bnbdrv; a resume with another file fails the -r check)"),
  POLICY("cut.cc", NULL, 's', "", 0, 0, "K_TRI:K_PENT: separate up to K_TRI mixed cross-cluster triangles and K_PENT cross-cluster 5-point hypermetrics per round on cut.clusters (unset: off)"),
  POLICY("cut.pent", NULL, 'i', "0", 0, 1000000, "up to this many single-region 5-point pentagonal/K5 hypermetrics separated per round on cut.regions (0: off)"),
  POLICY("cut.warm_basis", NULL, 'i', "0", 0, 1, "1: carry the first DNN solve's subspace basis Xs into the cut phase (skips the cold refresh at CP iter 1)"),
  POLICY("cut.rounds", "QAP_DNN_CUT_ROUNDS", 'i', "12", 1, 1000, "R: with cut.iters I and cut.freeze F, the phase's iteration limit R x I + F when cut.cp_iters is 0"),
  POLICY("cut.iters", "QAP_DNN_CUT_ITERS", 'i', "300", 1, 1000000, "I: see cut.rounds and cut.stall"),
  POLICY("cut.k", "QAP_DNN_CUT_K", 'i', "1000", 0, 1000000, "triangle cuts separated on the first solve's Y before the phase starts"),
  POLICY("cut.stall", "QAP_DNN_CUT_STALL", 'i', "3", 0, 1000,
         "S: after W = S x cut.iters iterations, the phase stops when its gap exceeds 3x the gain of the last W (0: off)"),
  POLICY("cut.freeze", "QAP_DNN_CUT_FREEZE", 'i', "600", 0, 1000000, "F: see cut.rounds"),
  POLICY("cut.warmy", "QAP_DNN_CUT_WARMY", 'i', "0", 0, 1, "1: the phase starts from the first solve's Y as well as its Z"),
  POLICY("cut.cp", "QAP_DNN_CUT_CP", 's', "100:1000", 0, 0, "k:K: the phase, one CP-ADMM solve, separates K triangles every k iterations"),
  POLICY("cut.hyper", NULL, 's', "", 0, 0, "K:S[:T]: at each separation the phase also adds up to K rows (b.z - k)(b.z - k - 1) >= 0 on 4 to S members of a region, b = +-1 (the triangles are the 3-member rows), found by T searches a region (40 when not given); pool.on hands them to the children, which keep a row whose member they fix (unset: off)"),
  POLICY("cut.swap", NULL, 'i', "0", 0, 100000, "K: interchange rows (optimality cuts: no exchange with one of the node's assignments improves a global optimum), the K most violated added at each separation of the phase; they travel in the pool (0: none)"),
  POLICY("cut.swap_eff", NULL, 'd', "0.01", 0, 1, "cut.swap adds only the rows violated by more than this times the norm of the row's matrix"),
  POLICY("cut.giveup", "QAP_DNN_CUT_GIVEUP", 's', "", 0, 0, "T:G,...: from iteration T the phase stops when its gap to the cutoff is still above G (unset: the stall rule only)"),
  POLICY("cut.cp_iters", "QAP_DNN_CUT_CP_ITERS", 'i', "0", 0, 100000000, "CP-ADMM iteration limit (0: rounds x iters + freeze)"),
  POLICY("cut.handover", "QAP_DNN_CUT_HANDOVER", 's', "", 0, 0, "N0:A:B[:PHI[:W[:P[:KAPPA]]]]: the phase stops when PHI x gap / rate, the iterations it still needs at the rate of its last W, exceeds C = m x (N0 + A g + B g^P), its children's cost at gap g in 0.1% of the cutoff, and (KAPPA > 0) rate x dC/dgap < KAPPA (unset: the stall rule)"),
  POLICY("cut.cp_sweeps", "QAP_DNN_CUT_CP_SWEEPS", 's', "1:1", 0, 0, "S[:P]: Dykstra sweeps and passes per CP-ADMM iteration"),
  POLICY("cut.cp_extrap", NULL, 's', "", 0, 0, "E:GAMMA[:GUARD[:MODE]]: every E iterations the phase extrapolates its state by GAMMA times its change over the last E/2, guarded (unset: off)"),
  POLICY("cut.cp_wc_gap", NULL, 'd', "0", 0, INF, "a phase that starts within this of the cutoff keeps dnn.beta_sched's w instead of wc (0: off)"),
  POLICY("cut.cp_wc_deficit", NULL, 'd', "0", 0, 1, "a phase takes wc only when the first solve's primal objective is at least this fraction of |cutoff| below its bound (0: off)"),
  POLICY("cut.cp_lazycert", "DNN_CP_LAZYCERT", 'i', "0", 0, 1, "1: the lazy certificate in the cut phase's solve too"),
  POLICY("cut.rc_max_free", NULL, 'i', "60", 0, RCBound::max_free, "maximum free assignments for any two-level reduced-cost search (0 disables all). Visit budgets still apply"),
  POLICY("cut.rc_compact", NULL, 'i', "0", 0, 1, "1: stream RC residuals into the reduction and store reduced pairs in 32 bits when exact, otherwise 64 bits"),
  POLICY("cut.rc_auto_scale", NULL, 'i', "0", 0, 1, "1: choose the largest safe binary scale for each reduced-cost certificate (0: fixed 256). Applies to all RC searches"),
  POLICY("cut.rc_nodes", NULL, 'i', "0", 0, 100000000, "maximum search visits across all stages of the two-level reduced-cost bound after CP-ADMM (0 disables the node bound)"),
  POLICY("cut.rc_split", NULL, 'i', "0", 0, 1, "1: spend up to a fifth of cut.rc_nodes on ordinary stages, then use remaining visits on the final target with joint QAP pruning"),
  POLICY("cut.rc_frozen_nodes", NULL, 'i', "0", 0, 100000000, "maximum visits for one reduced-cost proof at frozen exit, before retries or CP (0 disables). Requires a warm Y/Z start, retained cuts, an integral objective and no DNN time limit"),
  POLICY("cut.rc_probe_nodes", NULL, 'i', "0", 0, 100000000, "maximum visits per reduced-cost proof at regular CP checks (default steps 10 and 50), before the iteration cap (0 disables). Requires inherited cuts, cut.warmy, an integral objective and no DNN time limit. Independent of exit RC"),
  POLICY("cut.rc_probe_late", NULL, 'i', "0", 0, 1, "1: use cut.rc_probe_nodes at CP steps 100, 250, 500, 750 and 1000 instead of 10 and 50, accepting verified exact solutions as well as cutoff proofs"),
  POLICY("cut.rc_probe_cp_gap", NULL, 'd', "0", 0, 1, "maximum relative shortfall of the running CP best to start a late RC check (0 disables this test)"),
  POLICY("cut.rc_probe_gl_gap", NULL, 'd', "0", 0, 1, "maximum relative shortfall of the fresh GL bound to search at a late RC check (0 disables this test)"),
  POLICY("cut.rc_probe_record", NULL, 'i', "0", 0, 1, "1: search only on a strict new high among fresh GL values observed at this node's late RC checks"),
  POLICY("cut.rc_probe_max", NULL, 'i', "30", 0, RCBound::max_free, "additional limit on free assignments for cut.rc_probe_nodes"),
  POLICY("cut.rc_child_nodes", NULL, 'i', "0", 0, 100000000, "maximum reduced-cost search visits per child on the chosen branching line after CP-ADMM (0 disables child screening)"),
  POLICY("cut.rc_child_two_sided", NULL, 'i', "0", 0, 1, "1: keep forced LAP dual prices and branch on rows and columns in the first child screen, using cut.rc_child_nodes visits"),
  POLICY("cut.rc_child_retry", NULL, 'i', "0", 0, 100000000, "additional visits per limited child, subject to cut.rc_child_retry_pct and cut.rc_child_retry_cap (0 disables retries)"),
  POLICY("cut.rc_child_retry_pct", NULL, 'i', "25", 0, 100, "skip all retries when the number of first-pass visit limits exceeds this percent of the full line (0 disables retries, 100 removes the percentage limit)"),
  POLICY("cut.rc_child_retry_cap", NULL, 'i', "10", 0, 80, "skip all retries when more than this many children hit the first visit limit (0 keeps only the percentage limit)"),
  POLICY("cut.rc_child_witness", NULL, 'i', "0", 0, 1, "1: use verified exact minima from completed child screens to update the incumbent and omit solved children (requires cut.rc_child_nodes)"),
  POLICY("cut.xbar", "QAP_DNN_CUT_XBAR", 'i', "0", 0, 1, "1: rules 8/9 take their marginals from the cut phase's final iterate when a phase ran (0: the first solve's)"),
  POLICY("pool.on", "QAP_DNN_POOL", 'i', "0", 0, 1, "1: a node hands its cut pool to its children"),
  POLICY("dnn.retry", "QAP_DNN_RETRY", 'i', "0", 0, 1, "1: a warm-started first solve that ends unfathomed more than 1% of the incumbent below the bound the node inherited is solved again, without its inherited pool and then cold (bound_lab/tai_solves; in the DNN trace as retry S rlb X)"),
  // ---- branching (branch.C), Frank-Wolfe (fw.C), the estimator (estimate.C)
  POLICY("branch.weighted", NULL, 'i', "1", 0, 1, "rules 1, 3 and 4: weight the U sums by the row's gap fraction"),
  POLICY("branch.weight", NULL, 'd', "0.5", 0, 1, "the weight of that fraction"),
  POLICY("branch.xbar_lines", NULL, 'i', "1", 1, 64, "rules 9, 11 and 12: candidate rows and columns per side from the DNN shortlist"),
  POLICY("branch.la_exp", NULL, 'd', "0", 0, 500, "rules 10 and 11: L, a line's score is the sum, over the children QPB does not drop, of exp(L x the child's QPB shortfall / the node's QPB gap); they need it set (32 in the runs measured); 0: unset. Rule 12 sets its own exponent at each node, ln(m) / the median QPB increase, whatever this is"),
  POLICY("sb.k", NULL, 'i', "4", 1, 1000, "sb: the candidate rows, and the candidate columns where no symmetry is left, by sb.shortlist"),
  POLICY("sb.shortlist", NULL, 's', "xbar", 0, 0, "sb: how candidate lines are shortlisted: xbar (marginal sum x_ij^2), udb (parent U_dB), ycov (full-Y covariance), or hybrid (interleaved ycov and udb, falling back to ycov when QPB gap exceeds 28%)"),
  POLICY("sb.all", NULL, 'i', "0", 0, 1, "sb: 1: every free line is a candidate (0: sb.k rows and columns)"),
  POLICY("sb.iters", NULL, 'i', "150", 1, 1000000, "sb: warm ADMM iterations per child"),
  POLICY("sb.screen", NULL, 's', "", 0, 0, "sb: I:K: two-stage strong branching; stage 1 screens candidate lines at I (< sb.iters) warm ADMM iterations and keeps the best K, stage 2 runs sb.iters on those K (reusing children already fathomed in stage 1). Unset: single stage"),
  POLICY("sb.power", NULL, 'd', "1", 0.01, 1000, "sb: P: a line's score is the sum over its children of shortfall^P (1: the sum of shortfalls)"),
  POLICY("sb.exp", NULL, 's', "", 0, 0, "sb: V: a line's score is the sum of exp(L x shortfall / the node's gap) - 1 (V = L > 0), or the Bellman characteristic root L solving exp(-L) + sum exp(-L x (1 - shortfall / gap + eps)) = 1 (V = auto or auto:eps, default eps = 0.10), or the power (V = 0). Unset: the power"),
  POLICY("sb.early", NULL, 'i', "0", 0, 2, "sb: 1 or 2: a candidate line is left as soon as its partial score passes the best complete line's, and its other children are not solved; the line chosen is the same. A line's children by decreasing marginal x_ij (1) or by increasing QPB bound (2). 0: every child of every candidate is solved"),
  POLICY("sb.reuse", NULL, 'i', "0", 0, 1, "sb: 1: a child of the chosen line that strong branching fathomed is not created, and the others start from the bound they reached there"),
  POLICY("sb.gap", NULL, 'd', "0", 0, INF, "sb: only at nodes whose relative gap (inc - the node's DNN bound)/(inc - root QPB) is at least this (0: every node)"),
  POLICY("est.xbar", "QAP_EST_XBAR", 'd', "0", 0, INF, "estimator: child weights x_ij^a from the DNN marginals (0: QPB scores)"),
  POLICY("est.xbar_mix", "QAP_EST_XBAR_MIX", 'd', "0.1", 0, 1, "estimator: uniform share mixed into the x_ij^a weights"),
  POLICY("par.hash", NULL, 's', "", 0, 0, "FNV-1a of the params file's bytes"),
  // ---- experiments in flight (environment)
  // (none at present: the last ones were removed on Dec 3, 2026)
  // ---- this run (environment, -p)
  ENVVAR("QAP_EST_SEED", 's', "", 0, 0, SET_RUN, "estimator: seed for rand() (unset: the fixed sequence)"),
  ENVVAR("QAP_EST_SURV", 's', "", 0, 0, SET_RUN, "estimator: b, survivor dives with weights exp(b x); aBETA, survivor dives with weights exp(beta s), s the absolute shortfall; kQ, Knuth's dives inside each start node, g^Q of the child's QPB bound (estimate.C; unset: Knuth's dives from the root)"),
  ENVVAR("QAP_EST_SAMPLE", 'd', "1", 0, 1, SET_RUN, "estimator, QAP_EST_SURV: the share of the start nodes sampled as strata (weighted 1/pi)"),
  ENVVAR("QAP_EST_ALLOC", 's', "auto", 0, 0, SET_RUN, "estimator, QAP_EST_SURV: neyman (dives where the variance per CPU s is; reads low with Knuth's heavy tails), equal (round the strata in turn), auto (equal for kQ, neyman for survivor dives)"),
  ENVVAR("QAP_EST_SAMPLE_W", 's', "unif", 0, 0, SET_RUN, "estimator, QAP_EST_SAMPLE: unif, or qpb (each start node weighted g^2 of its own QPB bound)"),
  ENVVAR("QAP_EST_BUDGET", 'd', "0", 0, INF, SET_RUN, "estimator, survivor dives: stop starting dives after this many wall seconds, counted from the end of the strata's setup (0: estimate.par's trials)"),
  ENVVAR("QAP_EST_MIN_DIVES", 'i', "1", 1, 1000000, SET_RUN, "estimator, survivor dives: every stratum with children that branch gets this many dives whatever the budget (then QAP_EST_BUDGET)"),
  ENVVAR("QAP_EST_SAMPLE_DEPTHS", 's', "", 0, 0, SET_RUN, "estimator, survivor dives: D:F,D:F,... a start node at depth D is a stratum with probability F, whatever QAP_EST_SAMPLE (unset: QAP_EST_SAMPLE for every depth)"),
  ENVVAR("QAP_EST_WARM_KEEP", 'i', "8", 0, 1000000, SET_RUN, "estimator: the strata whose children keep their parent's DNN state in memory (the rest spill it to a file, QAP_EST_SPILL_MB)"),
  ENVVAR("QAP_EST_SPILL_MB", 'd', "1000", 0, 1e9, SET_RUN, "estimator: MB of spilled strata states a process may write beside QAP_EST_DIVES (past it a stratum's children start cold, without the parent's pool)"),
  ENVVAR("QAP_EST_DIVES", 's', "", 0, 0, SET_RUN, "estimator, survivor dives: append a JSON line per stratum and per dive to this file"),
  ENVVAR("QAP_EST_DNN_TRACE", 'i', "0", 0, 1, SET_RUN, "dives runs: 1, the coordinator's worker keeps the DNN trace of every node a dives unit bounds (coord/worker.py sets QAP_DNN_TRACE for the unit and drops this one); the solver ignores it. Registered so that a coordinating instance whose environment has it (a spec's ESTIMATE_ENV) can still run the solver: sko42-est2-261121's gates failed on it, Nov 21"),
  ENVVAR("QAP_SB_PROGRESS", 's', "", 0, 0, SET_RUN, "DNN strong branching: append every child solve to this file and reuse the ones already in it (a node whose process stopped mid-way repeats only what is missing)"),
  ENVVAR("QAP_DNN_WARM_DIR", 's', "", 0, 0, SET_RUN, "parent-state store: write each parent's DNN state to this directory and reference it from state files (unset: inline)"),
  ENVVAR("QAP_GUIDE_FILE", 's', "", 0, 0, SET_RUN, "guided search order: file holding a target objective and 0-based permutation images; while the incumbent is above the target, a child compatible with an image is pushed last (popped next), and a unit with -o returns once it reaches the target"),
  ENVVAR("QAP_BLAS_THREADS", 'i', "1", 1, 64, SET_RUN, "BLAS threads per solver process (default 1; >1 only for uncontended critical-path solves)"),
  ENVVAR("QAP_ALLOW_UNKNOWN", 'i', "0", 0, 1, SET_RUN, "1: warn about unknown or retired solver environment variables and continue"),
  {"par.file", NULL, NULL, 's', "", 0, 0, SET_RUN, "-p: the params file"},
  // ---- diagnostics (environment)
  ENVVAR("QAP_DNN_TRACE", 's', "", 0, 0, SET_DIAGNOSTIC, "append a line per DNN node to this file"),
  ENVVAR("QAP_DNN_TRACE_HIST", 'i', "0", 0, 1, SET_DIAGNOSTIC, "1: the trace line carries the CP cut phase's running best at each check (| hist it:best ...)"),
  ENVVAR("QAP_DNN_TRACE_FIRST", 'i', "0", 0, 1, SET_DIAGNOSTIC, "1: the trace line carries the first solve's value at each check (| fhist it:value ...; under dnn.lazycert a skipped check's estimate)"),
  ENVVAR("QAP_NODE_TRACE", 's', "", 0, 0, SET_DIAGNOSTIC, "append a line per node taken off the stack (fixes, bounds, how it ended, the branching line; bnb.C) to this file"),
  ENVVAR("QAP_RC_TRACE", 's', "", 0, 0, SET_DIAGNOSTIC, "append one line of reduced-cost bound and child screening results per attempted node to this file"),
  ENVVAR("QAP_SB_TRACE", 's', "", 0, 0, SET_DIAGNOSTIC, "append a line per strong-branching node (the line chosen, every candidate's score, solves, iterations, CPU; bnb.C) to this file"),
  ENVVAR("QAP_DNN_POOL_CHECK", 'i', "0", 0, 1000000, SET_DIAGNOSTIC, "check each assembled pool term on this many random permutations"),
  ENVVAR("QAP_EST_HIST", 's', "dive_history_nug25_2.txt", 0, 0, SET_DIAGNOSTIC, "estimator: the per-dive history file"),
  ENVVAR("QAP_EST_CHILD_QPB", 'i', "0", 0, 1, SET_DIAGNOSTIC, "estimator: 1 weights each child a dive may take (and the first draw) by its own QPB bound, not the parent's prediction"),
  ENVVAR("QAP_XBAR_DEBUG", 'i', "0", 0, 2, SET_DIAGNOSTIC, "1: print the rule 8/9 line choice per node to stderr; 2: also every free line ranked by its marginal score"),
};
#undef POLICY
#undef ENVVAR
static const int NTABLE = (int)(sizeof TABLE / sizeof TABLE[0]);

static const char *PREFIXES[] = {"QAP_DNN_", "QAP_EST_", "QAP_XBAR_", "QAP_NODE_", "QAP_RC_", "QAP_SB_", "QAP_GUIDE_", "QAP_BLAS_", "DNN_", NULL};
static const char *CLASS_NAMES[] = {"policy", "experiment", "run", "diagnostic"};
static const char *SOURCE_NAMES[] = {"default", "env", "flag", "par"};

// Names that used to be settings and were retired outright (Nov 9 2026,
// docs/settings_plan.md step 1: the winning value is the only behaviour, or
// the experiment was removed). Errors like any unknown name, with a message.
// A hashed name removed this way changes the settings hash, so state files
// written before resume only with --allow-settings-change: a hashed entry is
// removed only at a pause, with no run to resume (settings.h).
// Dec 3, 2026: fw.patience, the cut phase's rounds form, pool.cp and the ADMM
// experiments (docs/review_dec3.md, B3), at a pause with no run to resume.
struct Retired { const char *name; const char *what; };
static const Retired RETIRED[] = {
  {"DNN_CHOLQR_PASSES", "one CholQR pass is the only behaviour"},
  {"DNN_R32_NONCERT", "R's rank term in fp32 off certificate iterations is the only behaviour"},
  {"DNN_CORE_NOSYMV", "no symmetrisation pass is the only behaviour"},
  {"DNN_NOSYMW", "no symmetrisation of W is the only behaviour"},
  {"DNN_CORE_REFRESH_PARTIAL", "the partial refresh is the only behaviour"},
  {"DNN_GUARD_DIV", "the subspace guard is K/20"},
  {"DNN_CERTX", "the certificate experiment was removed (its report: experiments/wil50_feasibility/roadmap/certificate)"},
#define ROUNDS_FORM "a setting of the cut phase's rounds form (Polyak rounds), removed on Dec 3, 2026: the phase is the CP-ADMM solve of cut.cp, which every recipe ran"
#define POOL_CP "a pooled child's first solve in CP form (dnn_cp_bound) was removed on Dec 3, 2026, set by nothing"
#define ADMM_EXP(what) "an ADMM experiment (" what ") removed on Dec 3, 2026: set by no recipe"
  {"fw.patience", "Frank-Wolfe patience (-w) was removed on Dec 3, 2026: neutral on the large suite (bench/LOG.csv, Oct 26), and set by nothing"},
  {"cut.k5", ROUNDS_FORM}, {"QAP_DNN_CUT_K5", ROUNDS_FORM},
  {"cut.k7", ROUNDS_FORM}, {"QAP_DNN_CUT_K7", ROUNDS_FORM},
  {"cut.sub7", ROUNDS_FORM}, {"QAP_DNN_CUT_SUB7", ROUNDS_FORM},
  {"cut.kbox", ROUNDS_FORM}, {"QAP_DNN_CUT_KBOX", ROUNDS_FORM},
  {"cut.delta", ROUNDS_FORM}, {"QAP_DNN_CUT_DELTA", ROUNDS_FORM},
  {"cut.pgate", ROUNDS_FORM}, {"QAP_DNN_CUT_PGATE", ROUNDS_FORM},
  {"cut.nocap", ROUNDS_FORM}, {"QAP_DNN_CUT_NOCAP", ROUNDS_FORM},
  {"cut.damp1", ROUNDS_FORM}, {"QAP_DNN_CUT_DAMP1", ROUNDS_FORM},
  {"cut.equip", ROUNDS_FORM}, {"QAP_DNN_CUT_EQUIP", ROUNDS_FORM},
  {"pool.cp", POOL_CP}, {"QAP_DNN_POOL_CP", POOL_CP},
  {"dnn.momentum", ADMM_EXP("fast ADMM momentum")}, {"QAP_DNN_MOMENTUM", ADMM_EXP("fast ADMM momentum")},
  {"dnn.dscale", ADMM_EXP("diagonal congruence scaling")}, {"DNN_DSCALE", ADMM_EXP("diagonal congruence scaling")},
  {"dnn.dscale0", ADMM_EXP("diagonal congruence scaling")}, {"DNN_DSCALE0", ADMM_EXP("diagonal congruence scaling")},
  {"dnn.dscale_until", ADMM_EXP("diagonal congruence scaling")}, {"DNN_DSCALE_UNTIL", ADMM_EXP("diagonal congruence scaling")},
  {"DNN_R32", ADMM_EXP("R's rank term in fp32 on certificate iterations")},
  {"DNN_FUSE", ADMM_EXP("the Y/Z step fused with the next forward's row phase")},
  {"DNN_ADMM_WARM_BETA", ADMM_EXP("a warm call's own penalty schedule")},
  {"DNN_ADMM_WARM_DAMP", ADMM_EXP("damped dual steps on warm calls")},
  {"QAP_EST_CHILD_DNN", "the estimator's children weighted by short DNN solves (experiments/estimates_nov19, a negative "
                        "result) were removed on Dec 3, 2026: Knuth's dives weight children by QPB"},
#define AMX_KNOB "the AMX kernel's blocking and load knobs were fixed at the values every run used on Dec 3, 2026 (amx_gemm.c)"
  {"DNN_CORE_AMX_IB", AMX_KNOB}, {"DNN_CORE_AMX_KB", AMX_KNOB}, {"DNN_CORE_AMX_NT", AMX_KNOB}, {"DNN_CORE_AMX_ORDER", AMX_KNOB},
#undef AMX_KNOB
#define PARAMS_V1 "a version-1 key, replaced on Dec 6, 2026 by params version 2's blocks (docs/params_v2_design.md; tools/params_v1_to_v2.py translates a file): "
  {"dnn.depths", PARAMS_V1 "the blocks whose bounds list a DNN have the DNN bound"},
  {"sb.depths", PARAMS_V1 "the blocks with strong = an [sb] section branch by DNN strong branching"},
  {"cut.maxdepth", PARAMS_V1 "a [dnn] section with cut.zone = 0 has no cut phase"},
  {"cut.giveup_depth", PARAMS_V1 "a [dnn] section without cut.giveup stops its phases by the stall rule only"},
  {"QAP_DNN_CUT_MAXDEPTH", PARAMS_V1 "a [dnn] section with cut.zone = 0 has no cut phase"},
  {"QAP_DNN_CUT_GIVEUP_DEPTH", PARAMS_V1 "a [dnn] section without cut.giveup stops its phases by the stall rule only"},
#undef PARAMS_V1
};
#undef ROUNDS_FORM
#undef POOL_CP
#undef ADMM_EXP

static Setting *find(const char *name)
{
  for (int k = 0; k < NTABLE; k++)
    if ((TABLE[k].key && strcmp(TABLE[k].key, name) == 0) || (TABLE[k].env && strcmp(TABLE[k].env, name) == 0))
      return &TABLE[k];
  return NULL;
}

static Setting *find_old(const std::string &name)
{
  for (int k = 0; k < NTABLE; k++)
    if (TABLE[k].old_env && name == TABLE[k].old_env) return &TABLE[k];
  return NULL;
}

static const char *retired_note(const std::string &name)
{
  for (size_t k = 0; k < sizeof RETIRED / sizeof RETIRED[0]; k++)
    if (name == RETIRED[k].name || (std::string(RETIRED[k].name) == "DNN_CERTX" && name.compare(0, 9, "DNN_CERTX") == 0))
      return RETIRED[k].what;
  return NULL;
}

static void die(const std::string &msg)
{
  std::cerr << "settings: " << msg << std::endl;
  exit(2);
}

static void internal(const char *name)
{
  std::cerr << "settings: internal error: no entry named " << name << std::endl;
  abort();
}

// Parse `value` into `s`: "" when it does, else why not (and `s` unchanged).
static std::string assign_why(Setting &s, const std::string &value, SettingSource src)
{
  if (s.type == 'i') {
    errno = 0;
    char *end = NULL;
    const long v = strtol(value.c_str(), &end, 10);
    if (value.empty() || *end || errno) return std::string(s.name()) + "=" + value + " is not an integer";
    if (v < s.lo || v > s.hi) {
      std::ostringstream o;
      o << s.name() << "=" << value << " is outside " << (long)s.lo << ".." << (long)s.hi;
      return o.str();
    }
    s.i = v; s.d = (double)v;
  } else if (s.type == 'd') {
    errno = 0;
    char *end = NULL;
    const double v = strtod(value.c_str(), &end);
    if (value.empty() || *end || errno || !std::isfinite(v)) return std::string(s.name()) + "=" + value + " is not a number";
    if (v < s.lo || v > s.hi) {
      std::ostringstream o;
      o << s.name() << "=" << value << " is outside " << s.lo << ".." << s.hi;
      return o.str();
    }
    s.d = v; s.i = (long)v;
  } else {
    if (value.find_first_of(" \t\n\r") != std::string::npos)
      return std::string(s.name()) + " must not contain whitespace";
    s.i = 0; s.d = 0;
  }
  s.text = value;
  s.src = src;
  return "";
}

// Parse `value` into `s` or exit 2.
static void assign(Setting &s, const std::string &value, SettingSource src)
{
  const std::string why = assign_why(s, value, src);
  if (!why.empty()) die(why);
}

static bool loaded = false;

void settings_load()
{
  if (loaded) return;
  loaded = true;
  for (int k = 0; k < NTABLE; k++) assign(TABLE[k], TABLE[k].def, SRC_DEFAULT);
  const char *allow = getenv("QAP_ALLOW_UNKNOWN");
  const bool lenient = allow && atoi(allow) > 0;
  std::vector<std::string> unknown;
  for (char **e = environ; e && *e; e++) {
    const char *eq = strchr(*e, '=');
    if (!eq) continue;
    const std::string name(*e, eq - *e);
    bool ours = false;
    for (const char **p = PREFIXES; *p; p++)
      if (name.compare(0, strlen(*p), *p) == 0) ours = true;
    if (!ours && name != "QAP_ALLOW_UNKNOWN") continue;
    Setting *s = find(name.c_str());
    if (s && s->env) { assign(*s, eq + 1, SRC_ENV); continue; }
    if (Setting *o = find_old(name)) {
      unknown.push_back(name + " (now the params-file key " + o->key + ": write `" + o->key + " = " + (eq + 1) +
                        "` in a [settings] section; bench/envpar.py converts a recipe)");
      continue;
    }
    const char *r = retired_note(name);
    unknown.push_back(r ? name + " (retired: " + r + "; unset it)" : name);
  }
  if (!unknown.empty()) {
    std::string list;
    for (size_t k = 0; k < unknown.size(); k++) list += (k ? "; " : "") + unknown[k];
    if (lenient)
      std::cerr << "settings: warning: variable(s) ignored (QAP_ALLOW_UNKNOWN=1): " << list << std::endl;
    else
      die("variable(s) not accepted: " + list + " (bnbdrv --print-settings lists the settings;"
          " QAP_ALLOW_UNKNOWN=1 to run anyway)");
  }
}

static std::string trim(const std::string &s)
{
  const size_t a = s.find_first_not_of(" \t\r\n");
  if (a == std::string::npos) return "";
  const size_t b = s.find_last_not_of(" \t\r\n");
  return s.substr(a, b - a + 1);
}

void settings_read_par(const char *path)
{
  settings_load();
  std::ifstream f(path);
  if (!f) die(std::string("cannot read ") + path);
  std::string line;
  bool in = false;
  int lineno = 0;
  std::vector<std::string> bad;
  while (std::getline(f, line)) {
    lineno++;
    const std::string t = trim(line);
    if (!t.empty() && t[0] == '[') { in = t == "[settings]";  continue; }   // a version-2 file's other sections
    if (!in) continue;
    if (t.empty() || t[0] == '#') continue;
    const size_t eq = t.find('=');
    if (eq == std::string::npos) die(std::string(path) + ":" + std::to_string(lineno) + ": expected `key = value`, got `" + t + "`");
    std::string key = trim(t.substr(0, eq)), value = trim(t.substr(eq + 1));
    const size_t hash = value.find(" #");   // a trailing comment
    if (hash != std::string::npos) value = trim(value.substr(0, hash));
    Setting *s = find(key.c_str());
    if (!s || !s->key) {
      const char *r = retired_note(key);
      bad.push_back(r ? key + " (retired: " + r + ")" : key);
      continue;
    }
    if (s->src == SRC_FLAG) continue;   // the flag wins
    assign(*s, value, SRC_PAR);
  }
  if (!bad.empty()) {
    std::string list;
    for (size_t k = 0; k < bad.size(); k++) list += (k ? ", " : "") + bad[k];
    die(std::string(path) + ": unknown [settings] key(s) " + list + " (bnbdrv --print-settings lists the keys)");
  }
}

const Setting &setting(const char *name)
{
  settings_load();
  Setting *s = find(name);
  if (!s) internal(name);
  return *s;
}

long setting_i(const char *name) { return setting(name).i; }
double setting_d(const char *name) { return setting(name).d; }
const char *setting_s(const char *name) { return setting(name).text.c_str(); }
bool setting_given(const char *name) { return setting(name).src != SRC_DEFAULT; }

void settings_set(const char *name, const std::string &value, SettingSource src)
{
  settings_load();
  Setting *s = find(name);
  if (!s) internal(name);
  if (src == SRC_PAR && s->src == SRC_FLAG) return;
  assign(*s, value, src);
}

void settings_override_default(const char *name, const std::string &value)
{
  settings_load();
  Setting *s = find(name);
  if (!s) internal(name);
  if (s->src != SRC_DEFAULT) die(std::string(name) + ": cannot change the default of a setting that is set");
  assign(*s, value, SRC_DEFAULT);
}

// ---- params version 2 (params.C): scopes, a section's values, the [settings] section

// The run-wide keys: a node's value would reach another node's computation beyond the bound it hands
// down (state formats, the pool's structure, the cut geometry, the warm chain), or the estimator's
// (docs/params_v2_design.md, "Run-wide and per-node keys"). tools/params_v1_to_v2.py has the same list.
static const char *RUN_WIDE[] = {"ship.bits", "dnn.warm", "dnn.ext", "pool.on", "dnn.amx", "cut.grid", "cut.side",
                                 "cut.regions", "cut.regions.hash", "cut.clusters", "cut.clusters.hash",
                                 "dnn.warm_y", "est.xbar", "est.xbar_mix", "par.hash",
                                 "par.file", NULL};

SettingScope settings_scope(const Setting &s)
{
  if (!s.key) return SCOPE_RUN;
  for (const char **p = RUN_WIDE; *p; p++)
    if (strcmp(s.key, *p) == 0) return SCOPE_RUN;
  if (strncmp(s.key, "branch.", 7) == 0) return SCOPE_BRANCH;
  if (strncmp(s.key, "sb.", 3) == 0) return SCOPE_SB;
  if (strncmp(s.key, "dnn.", 4) == 0 || strncmp(s.key, "cut.", 4) == 0) return SCOPE_DNN;
  return SCOPE_RUN;
}

const char *settings_scope_name(SettingScope sc)
{
  static const char *NAMES[] = {"settings", "dnn", "branch", "sb"};
  return NAMES[sc];
}

const Setting &SettingValues::get(const char *name) const
{
  for (const Setting &s : v)
    if ((s.key && strcmp(s.key, name) == 0) || (s.env && strcmp(s.env, name) == 0)) return s;
  internal(name);
  abort();
}

SettingValues settings_values()
{
  settings_load();
  SettingValues out;
  out.v.assign(TABLE, TABLE + NTABLE);
  return out;
}

// why `key` cannot be set in a params file: "" when it is a par key
static std::string par_key_why(const std::string &key, Setting *&s)
{
  s = find(key.c_str());
  if (s && s->key && strcmp(s->key, "par.file") != 0 && strcmp(s->key, "par.hash") != 0 &&
      strcmp(s->key, "cut.regions.hash") != 0 && strcmp(s->key, "cut.clusters.hash") != 0)
    return "";
  if (const char *r = retired_note(key)) return "the key " + key + " was retired: " + r;
  return "unknown key " + key + " (bnbdrv --print-settings lists the keys)";
}

std::string settings_values_set(SettingValues &vals, const std::string &key, const std::string &value, SettingScope scope)
{
  Setting *s;
  std::string why = par_key_why(key, s);
  if (!why.empty()) return why;
  const SettingScope sc = settings_scope(*s);
  if (sc != scope)
    return key + " is " + (sc == SCOPE_RUN ? std::string("a run-wide key: it belongs in [settings]")
                                           : std::string("a [") + settings_scope_name(sc) + "] key: it belongs in [" +
                                             settings_scope_name(sc) + "] or [settings]");
  for (Setting &t : vals.v)
    if (t.key && key == t.key) return assign_why(t, value, SRC_PAR);
  internal(key.c_str());
  return "";
}

std::string settings_par_set(const std::string &key, const std::string &value)
{
  settings_load();
  Setting *s;
  const std::string why = par_key_why(key, s);
  if (!why.empty()) return why;
  if (s->src == SRC_FLAG) return "";   // the flag wins
  return assign_why(*s, value, SRC_PAR);
}

static std::string blocks_text;   // params.C's canonical form of the resolved blocks
void settings_set_blocks(const std::string &canonical) { blocks_text = canonical; }

static unsigned long long fnv1a(const std::string &bytes, unsigned long long h = 1469598103934665603ULL)
{
  for (size_t k = 0; k < bytes.size(); k++) {
    h ^= (unsigned char)bytes[k];
    h *= 1099511628211ULL;
  }
  return h;
}

static std::string hex64(unsigned long long h)
{
  char b[20];
  snprintf(b, sizeof b, "%016llx", h);
  return b;
}

static bool recorded(const Setting &s) { return s.cls == SET_POLICY || s.cls == SET_EXPERIMENT; }

// The hash covers every recorded run-wide entry, defaults included, so a changed default changes
// it, and the resolved blocks (params.C), which carry the per-node keys' values where they act: a
// file and its faithful translation hash alike, and comments are free. par.hash, the file's bytes,
// is in the dump and the record but not the hash (params version 2, Dec 6, 2026).
// (Until Dec 3, 2026 the sb.* keys were hashed only with sb.depths set, some of them and
// branch.la_exp only when set, so that older state files kept resuming as they were added.)
static std::string hash_text()
{
  settings_load();
  unsigned long long h = 1469598103934665603ULL;
  for (int k = 0; k < NTABLE; k++) {
    const Setting &s = TABLE[k];
    if (!recorded(s) || settings_scope(s) != SCOPE_RUN || !strcmp(s.name(), "par.hash")) continue;
    // Hash the cluster geometry and its file digest only when provided.
    if (s.text.empty() && (!strcmp(s.name(), "cut.clusters") || !strcmp(s.name(), "cut.clusters.hash"))) continue;
    h = fnv1a(std::string(s.name()) + "=" + s.text + "\n", h);
  }
  h = fnv1a(blocks_text, h);
  return hex64(h);
}

void settings_dump(std::ostream &os)
{
  settings_load();
  os << "settings " << NTABLE << " hash " << hash_text() << '\n';
  for (int k = 0; k < NTABLE; k++) {
    const Setting &s = TABLE[k];
    os << "setting " << s.name() << ' ' << (s.text.empty() ? "\"\"" : s.text) << ' '
       << SOURCE_NAMES[s.src] << ' ' << CLASS_NAMES[s.cls] << '\n';
  }
  os.flush();
}

// The two listings read the table only (not the environment), so they work
// under any environment, an old recipe's included (bench/envpar.py runs them).
void settings_table(std::ostream &os)
{
  os << "| setting | where | type | default | range | class | what |\n|---|---|---|---|---|---|---|\n";
  for (int k = 0; k < NTABLE; k++) {
    const Setting &s = TABLE[k];
    static const char *WHERE[] = {"`[settings]`", "`[settings]` or `[dnn]`", "`[settings]` or `[branch]`", "`[settings]` or `[sb]`"};
    const std::string where = !s.key ? "environment" : strcmp(s.key, "par.file") == 0 ? "`-p`"
                            : strcmp(s.key, "par.hash") == 0 ? "the `-p` file" : WHERE[settings_scope(s)];
    std::string range;
    if (s.type == 'i') { std::ostringstream o; o << (long)s.lo << ".." << (s.hi >= 1e9 ? std::string("inf") : std::to_string((long)s.hi)); range = o.str(); }
    else if (s.type == 'd') { std::ostringstream o; o << s.lo << ".."; if (s.hi >= 1e299) o << "inf"; else o << s.hi; range = o.str(); }
    else range = "text";
    os << "| `" << s.name() << "` | " << where << " | " << (s.type == 'i' ? "integer" : s.type == 'd' ? "number" : "text")
       << " | " << (s.def[0] ? std::string("`") + s.def + "`" : "unset") << " | " << range << " | " << CLASS_NAMES[s.cls]
       << " | " << s.desc << " |\n";
  }
  os.flush();
}

void settings_env_map(std::ostream &os)
{
  for (int k = 0; k < NTABLE; k++)
    if (TABLE[k].old_env) os << TABLE[k].old_env << ' ' << TABLE[k].key << '\n';
  os.flush();
}

std::string settings_record()
{
  settings_load();
  std::string r = hash_text();
  for (int k = 0; k < NTABLE; k++)
    if (recorded(TABLE[k]) && TABLE[k].src != SRC_DEFAULT)
      r += std::string(" ") + TABLE[k].name() + "=" + TABLE[k].text;
  return r;
}

bool settings_check_record(const std::string &record, std::string &why)
{
  const std::string mine = settings_record();
  const std::string h_file = record.substr(0, record.find(' '));
  const std::string h_mine = mine.substr(0, mine.find(' '));
  if (h_file == h_mine) return true;
  why = "the state file was written with settings [" + record + "], this run has [" + mine +
        "] (the hash covers every policy and experiment setting; the list shows those set away from"
        " their defaults, so a changed default shows as a hash change alone)";
  return false;
}

std::string settings_hash_file(const char *path)
{
  FILE *f = fopen(path, "rb");
  if (!f) return "";
  std::string bytes;
  char buf[65536];
  size_t n;
  while ((n = fread(buf, 1, sizeof buf, f)) > 0) bytes.append(buf, n);
  fclose(f);
  return hex64(fnv1a(bytes));
}
