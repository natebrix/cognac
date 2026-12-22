/*
 dnncut.h: Boolean triangle cuts on top of the certified DNN bound
 (experiments/dnn_cuts, experiments/wil50_feasibility/stronger_bounds and
 roadmap/admm/cpadmm). A library for the search (bnb.C) and the estimator.

 For a set S of original indices on one side (the locations, side 0, or the
 facilities, side 1) and three free elements i, j, k of the other side, the
 membership variables z_i = sum_{a in S} x_ai are 0/1, their first and second
 moments p_i = sum_{a in S} Y_(ai),(ai) and W_ij = sum_{a,b in S} Y_(ai),(bj)
 are entries of the DNN matrix, and the four Boolean triangle inequalities
 hold for (p, W):
   W_ij + W_ik - W_jk - p_i <= 0  (and the apexes j, k),
   p_i + p_j + p_k - W_ij - W_ik - W_jk <= 1.
 They are not implied by the DNN relaxation (an exact witness is in the
 memo). The regions are the row and column prefixes of a rows x cols grid
 (wil50: 5:10 on the locations, the first matrix; nug30: 5:6 on the second),
 which decompose a Manhattan distance exactly, mapped to the node's free
 elements; or arbitrary sets (cut.regions); or the prefixes of the free
 elements.

 The cut phase (dnn_cut_cp) is one CP-ADMM solve: the cuts are projected
 inside the ADMM's Y-step by Dykstra sweeps, their multipliers mu >= 0 are the
 sweeps' corrections, and every certified value of the modified problem
 (shift lowered by sum mu_t h_t) is a valid bound. New cuts are separated on
 the solve's own iterates. The earlier form, rounds of solves with a Polyak
 step on the multipliers, with the 5-point, local-7, box and atomic families
 it could separate, was removed on Dec 3, 2026 (docs/review_dec3.md, B2): every
 recipe ran the CP form.
*/
#ifndef DNNCUT_H
#define DNNCUT_H

#include "dnn.h"
#include <vector>
#include <string>

// A node's cut pool in original indices, handed to its children (pool
// inheritance, bnb.C QAP_DNN_POOL; experiments/pool_inheritance): the cuts with
// a positive multiplier in the solve whose state the children start from, with
// those multipliers. regions: sorted original indices of the region side;
// mem: original indices of the other side, a < b < c for a triangle of type
// 0-3. A triangle is valid for any region, so a child keeps it on its own free
// part of the region unless one of its members was fixed (then dropped). b is
// 0: it was a box cut's count (type 8, cut rounds only, removed Dec 3, 2026),
// kept so that the state files' pools keep their format; a child drops a box.
// Type DNN_POOL_ROW (cut.hyper): the row (b.z - k)(b.z - k - 1) >= 0 on three
// or more members, z their memberships in the region, b = +-1: b holds k, and
// mem the members in ascending order, x for b_x = +1 and -x - 1 for b_x = -1.
// The four triangles are its three-member cases and keep types 0-3, so a pool
// without larger rows is written as before, and the solver before cut.hyper
// drops a row it does not know. A child that fixed a member x keeps the row
// without it, with k - b_x if x went inside the region (DNNCutParams::other_at).
// P1 also carries fixed-size five-member rows (10..25) and mixed triangles
// (30..33) or five-member rows (40..55). For a mixed row, region is the first
// cluster and mem interleaves each subsequent cluster before its member.
enum { DNN_POOL_ROW = 4 };
struct DNNPoolCut { int type, region, b; double mu; std::vector<int> mem; };
struct DNNPool {
  int side;
  std::vector<std::vector<int>> regions;
  std::vector<DNNPoolCut> cuts;
  DNNPool() : side(0) {}
};
// one whitespace-free token for state files ("-" for an empty pool)
std::string dnn_pool_encode(const DNNPool &p);
bool dnn_pool_decode(const std::string &s, DNNPool &p);

// cut.swap (interchange rows; experiments/tai80b_ideas/swapcuts): what a node's rows are built
// from: the whole problem, f(p) = shift + sum_i C[i][p_i] + sum_ij A[i][j] B[p_i][p_j], and the
// node's assignment (p[i]: the B index that A index i holds, -1 when free). The matrices are read
// during the call only.
//
// For an assignment r:a of the node and a free cell (s, b), d(p) = f(p with the B indices at r and
// s exchanged) - f(p) is linear in x given x_sb = 1, so x_sb d(p) is a linear function of lifted
// row (s, b) of Y. At a GLOBAL optimum p* inside the node no exchange improves, so x_sb d >= 0
// there. This is an optimality cut, not a valid inequality: other permutations may violate it. A
// certified bound of the priced objective g = f - sum mu_t x_sb d_t over any subset of the node is
// therefore a lower bound on f(p*) for every global optimum p* in that subset (g(p*) <= f(p*)), and
// on nothing else: not on the subset's own minimum, not on any other permutation's cost. Fathoming
// against the cutoff stays valid (if a permutation beats the cutoff a global optimum does, and its
// leaf cannot be fathomed); a bound reported as the node's minimum does not. Two assignments r:a,
// s:b of the node give the same cut with x_sb = 1: d(p) >= 0, linear in x (first row of Y).
struct DNNSwapData { const MAT *A, *B, *C; std::vector<int> p; };
// the pool's interchange rows: DNNPoolCut::type, mem = {r, a, s, b} in original indices (region 0)
enum { DNN_POOL_SWAP = 9 };

struct DNNCutParams {
  int warm_primal;    // 1: the phase starts from the first solve's Y as well as its Z (cut.warmy; 0)
  int rounds;         // cut.rounds (12) and
  int iters;          // cut.iters (300): with freeze_iters, the phase's iteration limit when
                      // cp_iters is 0 (rounds * iters + freeze_iters), and the stall rule's window
                      // (stall_rounds * iters); names from the rounds form
  int kcuts;          // cuts separated on the first solve's Y before the phase starts (1000)
  int grid_rows, grid_cols;  // regions: the prefixes of this grid over the
                      // original indices of `side`; 0: none
  int side;           // 0: regions over the first index (A), 1: the second (B)
  bool prefix;        // regions: prefixes of the free elements; what bnb.C uses
                      // when no grid or region file is given
  std::vector<std::vector<int>> regions;  // arbitrary regions (any subset of `side` is
                      // valid): original indices of `side`, mapped to the node's free
                      // elements as the grid's are; used when non-empty, after the
                      // grid's prefixes if a grid is given too (cut.regions)
  int freeze_iters;   // cut.freeze: see rounds (0)
  int stall_rounds;   // > 0: the stall rule, checked at every certificate: after W =
                      // stall_rounds * iters iterations, stop when cutoff - best >
                      // stall_factor * (best(t) - best(t - W)), best including first_lb.
                      // 0 = off
  double stall_factor;  // (3.0)
  bool trace_hist = false;  // record CP checks even if there is no stopping rule
  int verbose;        // >= 1: a line at the phase's start and end
  // pool inheritance (DNNPool above). pool_in: a parent's pool, remapped to
  // this node; the caller's first solve (first_lb, first_primal, *warm) was made
  // with it at its multipliers (dnn_pool_bound). The phase starts from those
  // multipliers. pool_out: out, the pool for the children, at the multipliers
  // of the state left in *warm; empty when a phase that did not inherit never
  // beat the uncut bound (first_lb).
  const DNNPool *pool_in;
  int rc_frozen_nodes = 0; // only for the node's first pooled solve
  DNNPool *pool_out;
  const std::vector<int> *other_orig;  // with a pool: the original indices of the other
                      // side's free elements, in local order
  const std::vector<int> *other_at;    // with a pool: for each original index of the other
                      // side, the original index of the region side it is fixed at, -1 when
                      // free. Optional: without it a row with a fixed member is dropped (as
                      // every triangle with one is anyway)
  int pool_check;     // > 0: evaluate the pool's term on this many random permutations of
                      // the node and abort if it is positive (a guard on the assembly)
  // cut.hyper = K:S[:T]: at each separation also up to K rows (b.z - k)(b.z - k - 1) >= 0 on 4 to
  // S members of a region, searched from T starts a region (dnncut.C, separate_hyper).
  // hyp_k = 0: off, the default; hyp_starts = 40 when T is not given
  int hyp_k, hyp_max, hyp_starts;
  // cut.cp = k:K: separate K new triangles every k iterations (100:1000). cp_iters:
  // at most this many iterations (0: rounds * iters + freeze_iters); cp_sweeps
  // Dykstra sweeps of cp_passes passes per iteration (cut.cp_sweeps = S:P; 1, 1)
  int cp_every, cp_k, cp_iters, cp_sweeps, cp_passes;
  // cut.cp_extrap = E:GAMMA[:GUARD[:MODE]] (DNNParams::cp_extrap): every E iterations the
  // phase's state is extrapolated along its own trajectory, with a guard. 0: off (default)
  int cp_extrap, cp_extrap_guard, cp_extrap_mode;
  double cp_extrap_gamma;
  double cp_wc_gap;   // cut.cp_wc_gap: > 0: a phase whose first solve ended within this of the
                      // cutoff runs at dnn.beta_sched's w, not wc (0: every phase at wc; default)
  double cp_wc_deficit;   // cut.cp_wc_deficit: > 0: wc only when the first solve's primal objective
                      // is at least this fraction of |cutoff| below its bound; else w (0: off; default)
  // cut.giveup: (T, G) pairs; from iteration T the phase stops when its gap to the
  // cutoff is still above G (review_nov10/phase_stop: no fathoming phase of the
  // node-10 subtree was above 24.5 at 200, 18.1 at 300, 13.9 at 400, 8.9 at 600).
  // Empty: off.
  std::vector<std::pair<int, double>> giveup;
  // cut.handover = N0:A:B[:PHI[:W[:P[:KAPPA]]]] (experiments/bound_lab/tho40_search/stop): the
  // phase stops, and hands its pool to the children, when finishing would cost more than they
  // would: PHI x gap / rate > m x (N0 + A g + B g^2), rate the gain of the running best over the
  // last W iterations per iteration, g the gap in 0.1% of |cutoff|, m the node's free facilities
  // (its children). It replaces the stall rule. ho_w = 0: off.
  // cut.swap = K: the K most violated interchange rows (DNNSwapData above) not yet in the pool are
  // added, with a zero multiplier, wherever triangles are separated (before the phase and every
  // cut.cp's k iterations). They are projected and certified with the triangles and travel in the
  // pool. swap = NULL or swap_k = 0: none are separated; swap = NULL: a pool's rows are dropped.
  // swap_eff (cut.swap_eff): only rows violated by more than this times ||G|| are added. The rows
  // that pay are few and strongly violated (0.2 to 0.35 on tai35b's depth-one nodes); many weak
  // ones slow the phase (tai30b; experiments/tai80b_ideas/swapcuts/README.md)
  int swap_k = 0;
  double swap_eff = 0.01;
  const DNNSwapData *swap = nullptr;
  double ho_n0, ho_a, ho_b, ho_phi, ho_p, ho_kappa;   // children's cost m x (N0 + A g + B g^P); KAPPA > 0: and only once
  int ho_w;                                            // one more iteration saves fewer than KAPPA child iterations
  // Extended cuts (experiments/tai80b_transform/cross_cuts): disjoint cluster partition
  // (clusters in original indices on `side`, or auto_clusters >= 2 via UPGMA on the side
  // matrix), mixed cross-cluster triangles (cc_tri), cross-cluster 5-point hypermetrics
  // (cc_pent), and single-region 5-point hypermetrics on `regions` (reg_pent). All 0: off.
  std::vector<std::vector<int>> clusters;
  int auto_clusters;
  int cc_tri, cc_pent, reg_pent;
  // 1: carry the first DNN solve's subspace basis Xs/vtop into the CP solve (cut.warm_basis)
  int warm_basis;
  DNNCutParams();
};

struct DNNCutResult {
  RCProbes probes;    // optional RC attempts during CP, included in cpu
  double first_lb;    // the uncut certified bound
  double best_lb;     // best certified bound of the phase: valid
  int status;         // DNN_FATHOMED when best_lb > cutoff, else the solve's status (-1: no
                      // cut to start from, no solve; DNN_ERROR: no first solve's state)
  int rounds;         // separations made (the one before the solve included)
  int iterations;     // ADMM iterations of the phase
  double cpu;         // CPU seconds of the phase
  int active;         // cuts with a positive multiplier at the end
  int swaps = 0, swap_active = 0;   // cut.swap: of them, the interchange rows in the pool; with a multiplier
  int nregions;
  int hyp_rows, hyp_active;  // cut.hyper: rows of four or more members in the phase's pool at its end
                      // (inherited and separated), and those with a positive multiplier; -1: off
  int stalled;        // 1 when the stall rule, cut.giveup or cut.handover stopped the phase
  int gaveup;         // 1 when cut.giveup stopped it
  std::vector<std::pair<int, double>> hist;   // the running best at each check (iteration, best)
};

// The cut phase (QAP_DNN_CUT_CP, bnb.C; roadmap/admm/cpadmm): one CP-ADMM solve
// (dnn_bound with DNNParams::ycuts) from *warm, the node's first solve: its Z,
// and its Y when cp.warm_primal. A, B, C, shift: the node's reduced QAP
// (reduceQAP). free_orig: for each local index t of `side`, its original index
// (reduceQAP keeps the original order); n_orig: the instance size. first_lb,
// first_primal: the first solve's certified bound and primal value. The start
// pool is the inherited one (nu from its multipliers) plus cp.kcuts triangles
// separated on warm->Y; the solve separates cp.cp_k more every cp.cp_every
// iterations on its projected Y. Stops at the cutoff, at its iteration limit
// (DNNCutParams::cp_iters), or by cut.giveup, cut.handover or the stall rule.
// Every value is certified. pool_out = the cuts with nu > 0 at the final mu_D;
// A completed phase moves its final state into output (default: replace *warm).
// Passing separate storage keeps the first state without copying either matrix.
DNNCutResult dnn_cut_cp(MAT *A, MAT *B, MAT *C, double shift, double cutoff,
                        const DNNParams &base, const std::vector<int> &free_orig,
                        int n_orig, const DNNCutParams &cp, DNNWarm *warm,
                        double first_lb = -HUGE_VAL, double first_primal = HUGE_VAL, DNNWarm *output = nullptr);

// The node's bound with cp.pool_in remapped to it at the inherited multipliers
// (frozen): one dnn_bound(par, start, save) on the modified problem; every
// value is certified. cp.side and cp.other_orig describe the node; cp.pool_out
// (optional) gets the remapped pool. kept, dropped: the cuts kept and dropped;
// kept_rows: those kept that have four or more members (cut.hyper); kept_swaps: the
// interchange rows kept (cut.swap), with which the bound is not the node's minimum
// (DNNSwapData).
DNNResult dnn_pool_bound(MAT *A, MAT *B, MAT *C, double shift, double cutoff,
                         const DNNParams &par, const std::vector<int> &free_orig, int n_orig,
                         const DNNCutParams &cp, const DNNWarm *start, DNNWarm *save,
                         int *kept = NULL, int *dropped = NULL, int *kept_rows = NULL,
                         int *kept_swaps = NULL);

#endif
