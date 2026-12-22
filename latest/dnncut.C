// dnncut.C: the cut phase on top of the DNN bound (see dnncut.h): regional
// rows (the Boolean triangles and, with cut.hyper, their relatives on more
// members) projected inside the ADMM's Y-step (CP-ADMM), and a parent's pool
// of them handed to its children.
#include "dnncut.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <array>
#include <string>
#include <map>
#include <set>
#include <algorithm>
#include <cfloat>
#include <ctime>
#include <random>

DNNCutParams::DNNCutParams()
{
  warm_primal = 0;
  rounds = 12; iters = 300; kcuts = 1000;
  grid_rows = grid_cols = 0; side = 0; prefix = false; verbose = 0;
  stall_rounds = 0; stall_factor = 3.0;
  freeze_iters = 0;
  pool_in = NULL; pool_out = NULL; other_orig = NULL; pool_check = 0;
  cp_every = 100; cp_k = 1000; cp_iters = 0; cp_sweeps = 1; cp_passes = 1;
  cp_extrap = 0; cp_extrap_gamma = 1.0; cp_extrap_guard = 30; cp_extrap_mode = 2;
  cp_wc_gap = 0; cp_wc_deficit = 0;
  ho_n0 = ho_a = ho_b = 0; ho_phi = 1.5; ho_w = 0; ho_p = 2; ho_kappa = 0;
  auto_clusters = 0;
  cc_tri = 0; cc_pent = 0; reg_pent = 0;
  warm_basis = 0;
  hyp_k = 0; hyp_max = 6; hyp_starts = 40; other_at = NULL;
}

namespace {

// A regional row: for the 0/1 memberships z of the other side's free elements in
// region s, a signed set b (sgn = +-1 on mem, local indices, ascending) and an
// integer k,
//   (b.z - k)(b.z - k - 1) >= 0,
// b.z being an integer (a hypermetric inequality of the membership vector).
// Halved, in the moments p_i = E z_i and W_ij = E z_i z_j:
//   sum_i c_i p_i - sum_{i<j} b_i b_j W_ij <= k (k + 1) / 2,   c_i = k (b_i = +1), -(k + 1) (b_i = -1).
// b and -b with -k - 1 give the same row: sgn[0] = +1 (canonical). With P the
// positive and N the negative members, Y >= 0 implies the row (a nonnegative
// combination of 1, z_i or 1 - z_i, and their pair products) unless
// -|N| < k < |P| - 1 (nontrivial); three members then leave exactly the four
// Boolean triangles (tri_cut), fewer none. A pool's Cut is canonical and nontrivial.
// Mixed rows use the very same inequality, with a region per member.
// tag retains the P1 encoding of the fixed-size separators (10..25, 30..33,
// 40..55). A general count row uses type 4, ordinary triangles use 0..3.
struct Cut {
  int s, k;
  std::vector<int> mem;
  std::vector<signed char> sgn;
  double mu;
  std::vector<int> cls;
  int tag = -1;

  int region(int x) const { return cls.empty() ? s : cls[x]; }
};

// the Boolean triangle on a < b < c: type 0/1/2 = apex a/b/c (W_xy + W_xz - W_yz <= p_x),
// 3 = the sum inequality (p_a + p_b + p_c - W_ab - W_ac - W_bc <= 1)
Cut tri_cut(int type, int a, int b, int c, int s, double mu)
{
  static const signed char sg[4][3] = {{1, -1, -1}, {1, -1, 1}, {1, 1, -1}, {1, 1, 1}};
  static const int kk[4] = {-1, 0, 0, 1};
  return {s, kk[type], {a, b, c}, {sg[type][0], sg[type][1], sg[type][2]}, mu};
}

static int encode_hyper5_smask(std::array<int, 5> sg)
{
  if (sg[0] < 0) for (int &x : sg) x = -x;
  int mask = 0;
  for (int p = 1; p < 5; p++) if (sg[p] > 0) mask |= (1 << (p - 1));
  return mask;
}

// (sum b_i (2 z_i - 1))^2 >= 1 is the count row at k = (sum b_i - 1)/2.
Cut pent_cut(int mask, const std::array<int, 5> &f, int s, double mu = 0)
{
  Cut t = {s, 0, {f.begin(), f.end()}, {1}, mu};
  int sum = 0;
  for (int i = 0; i < 4; i++) {
    signed char sign = (mask & (1 << i)) ? 1 : -1;
    t.sgn.push_back(sign);
    sum += sign;
  }
  t.k = sum / 2;
  t.tag = 10 + mask;
  return t;
}

// the triangle type of a row of three members, else -1
int tri_type(const Cut &t)
{
  if (t.mem.size() != 3) return -1;
  for (int type = 0; type < 4; type++) {
    const Cut u = tri_cut(type, 0, 1, 2, 0, 0);
    if (u.k == t.k && u.sgn == t.sgn) return type;
  }
  return -1;
}

// sgn[0] = +1; false for a row that says nothing (fewer than three members, or k outside
// -|N| < k < |P| - 1)
bool canonical(Cut &t)
{
  if (t.mem.size() < 3 || t.sgn.size() != t.mem.size()) return false;
  if (t.sgn[0] < 0) { for (signed char &v : t.sgn) v = (signed char)-v; t.k = -t.k - 1; }
  int np = 0;
  for (signed char v : t.sgn) np += v > 0;
  const int nn = (int)t.sgn.size() - np;
  return -nn < t.k && t.k < np - 1;
}

// what a row costs a permutation's objective at most, per unit of mu: the entries of its
// term that a permutation reads (one diagonal a member, two halves a pair) and its constant
double cut_weight(const Cut &t)
{
  const double n = (double)t.mem.size();
  double w = 0.5 * fabs((double)t.k * (t.k + 1)) + 0.5 * n * (n - 1);
  for (signed char v : t.sgn) w += v > 0 ? fabs((double)t.k) : fabs((double)(t.k + 1));
  return w;
}

struct Region { std::string name; std::vector<int> loc; };   // local indices on `side`

// lifted index of the variable with local index s on the region side and t on
// the other side
struct Lift {
  int m, side;
  size_t operator()(int s, int t) const { return side == 0 ? 1 + (size_t)s * m + t : 1 + (size_t)t * m + s; }
};

// the moments of every region in one sweep over Y (review E9, Nov 9),
// p_i = sum_{a in S} Y_(ai),(ai) and W_ij = sum_{a,b in S} Y_(ai),(bj): for each
// pair (a, b) of region-side elements the regions holding both, so Y's block
// (a, b) is read once and added to each of them. Per region the sums run over
// a, then b, in ascending order.
void aggregate_all(const std::vector<Region> &regions, const std::vector<double> &Y, const Lift &lift,
                   int n1, std::vector<std::vector<double>> &P, std::vector<std::vector<double>> &WW)
{
  const int m = lift.m, R = (int)regions.size();
  P.assign(R, {}); WW.assign(R, {});
  for (int s = 0; s < R; s++) { P[s].assign(m, 0.0); WW[s].assign((size_t)m * m, 0.0); }
  std::vector<std::vector<char>> in(R, std::vector<char>(m, 0));
  for (int s = 0; s < R; s++) for (int a : regions[s].loc) in[s][a] = 1;
  std::vector<std::vector<int>> both((size_t)m * m);   // regions holding both a and b
  for (int a = 0; a < m; a++)
    for (int b = 0; b < m; b++)
      for (int s = 0; s < R; s++) if (in[s][a] && in[s][b]) both[(size_t)a * m + b].push_back(s);
  for (int a = 0; a < m; a++)
    for (int i = 0; i < m; i++) {
      const size_t r = lift(a, i);
      const double *yr = &Y[r * n1];
      for (int s : both[(size_t)a * m + a]) P[s][i] += yr[r];
      for (int b = 0; b < m; b++) {
        const std::vector<int> &regs = both[(size_t)a * m + b];
        if (regs.empty()) continue;
        for (int j = 0; j < m; j++) {
          const double v = yr[lift(b, j)];
          for (int s : regs) WW[s][(size_t)i * m + j] += v;
        }
      }
    }
}

// the constant of a cut lin(Y) <= rhs, moved into the shift as mu * rhs
double cut_rhs(const Cut &t)
{
  return (double)(t.k * (t.k + 1) / 2);
}

// a triangle as the separation enumerates it (tri_cut gives its row)
struct Tri { int type, a, b, c, s; };

double rviolation(const Tri &t, const std::vector<double> &p, const std::vector<double> &W, int m)
{
  auto w = [&](int i, int j) { return W[(size_t)i * m + j]; };
  const int i = t.a, j = t.b, k = t.c;
  switch (t.type) {
    case 0: return w(i, j) + w(i, k) - w(j, k) - p[i];
    case 1: return w(i, j) + w(j, k) - w(i, k) - p[j];
    case 2: return w(i, k) + w(j, k) - w(i, j) - p[k];
    default: return p[i] + p[j] + p[k] - w(i, j) - w(i, k) - w(j, k) - 1;
  }
}

double add_rcut(const Cut &t, const std::vector<Region> &regions, std::vector<double> &L, const Lift &lift, int n1,
                double mu)
{
  double abs_ = 0;
  auto pair = [&](int x, int y, double v) {
    const int i = t.mem[x], j = t.mem[y];
    for (int a : regions[t.region(x)].loc)
      for (int b : regions[t.region(y)].loc) {
        if (a == b) continue;   // gangster zero
        const size_t r = lift(a, i), c = lift(b, j);
        L[r * n1 + c] += v / 2; L[c * n1 + r] += v / 2; abs_ += fabs(v);
      }
  };
  auto lin = [&](int x, double v) {
    const int i = t.mem[x];
    for (int a : regions[t.region(x)].loc) {
      const size_t r = lift(a, i);
      L[r * n1 + r] += v; abs_ += fabs(v);
    }
  };
  // every entry of L receives one addition per row, so the order of the terms is free
  const int n = (int)t.mem.size();
  for (int x = 0; x < n; x++) {
    const double c = t.sgn[x] > 0 ? (double)t.k : -(double)(t.k + 1);
    if (c != 0) lin(x, mu * c);
    for (int y = x + 1; y < n; y++) pair(x, y, t.sgn[x] * t.sgn[y] > 0 ? -mu : mu);
  }
  return abs_;
}

// the regions of a rows x cols grid in original indices, mapped to the free
// elements (local indices), without empty, full, duplicate or complementary sets
std::vector<Region> grid_regions(int rows, int cols, const std::vector<int> &free_orig, int n)
{
  std::vector<int> local(n, -1);
  for (size_t t = 0; t < free_orig.size(); t++) local[free_orig[t]] = (int)t;
  std::vector<std::pair<std::string, std::vector<char>>> cand;
  for (int t = 1; t < rows; t++) {
    std::vector<char> in(n, 0);
    for (int a = 0; a < n; a++) in[a] = a / cols < t;
    cand.push_back({"row<" + std::to_string(t), in});
  }
  for (int t = 1; t < cols; t++) {
    std::vector<char> in(n, 0);
    for (int a = 0; a < n; a++) in[a] = a % cols < t;
    cand.push_back({"col<" + std::to_string(t), in});
  }
  std::vector<Region> out;
  std::set<std::vector<int>> seen;
  for (auto &c : cand) {
    std::vector<int> loc, comp;
    for (int a = 0; a < n; a++)
      if (local[a] >= 0) (c.second[a] ? loc : comp).push_back(local[a]);
    if (loc.empty() || comp.empty() || seen.count(loc) || seen.count(comp)) continue;
    seen.insert(loc);
    out.push_back({c.first, loc});
  }
  return out;
}

// the objective term of the cuts with mu > 0 added into L, its sum of |entries|
// into abs_add, the constant sum mu h into hsum; returns the number of active cuts
int assemble(const std::vector<Cut> &cuts, const std::vector<Region> &regions, const Lift &lift, int n1,
             std::vector<double> &L, double &abs_add, double &hsum)
{
  int active = 0;
  for (const Cut &t : cuts)
    if (t.mu > 0) {
      abs_add += add_rcut(t, regions, L, lift, n1, t.mu);
      hsum += t.mu * cut_rhs(t);
      active++;
    }
  return active;
}

// a parent's pool remapped to this node (dnncut.h, DNNPool): regions to the
// node's free region-side elements, matched to `regions` or appended (empty or
// full ones dropped with their cuts). A row's member that the node has fixed
// leaves the row: with cp.other_at, k <- k - b_i when it was fixed inside the
// parent's region (z_i = 1) and unchanged when outside (z_i = 0); without
// other_at the row is dropped. A row left with fewer than three members or a
// trivial k is dropped (a triangle with a fixed member always is), as is a cut
// of an unknown type (the box cuts, type 8, of the cut rounds removed on Dec 3,
// 2026). Rows that become equal (two regions with the same free part, or a row
// reduced to another) stay separate rows, as equal triangles always have.
// Appends to cuts and returns the number kept.
int remap_pool(const DNNPool &in, const std::vector<int> &free_orig, int n_orig, const DNNCutParams &cp,
               std::vector<Region> &regions, std::vector<Cut> &cuts, int &dropped)
{
  const int m = (int)free_orig.size();
  std::vector<int> local(n_orig, -1), olocal(n_orig, -1);
  for (int t = 0; t < m; t++) local[free_orig[t]] = t;
  for (size_t t = 0; t < cp.other_orig->size(); t++) olocal[(*cp.other_orig)[t]] = (int)t;
  std::vector<int> rmap(in.regions.size(), -1);
  for (size_t s = 0; s < in.regions.size(); s++) {
    std::vector<int> loc;
    for (int x : in.regions[s])
      if (x >= 0 && x < n_orig && local[x] >= 0) loc.push_back(local[x]);
    std::sort(loc.begin(), loc.end());
    if (loc.empty() || (int)loc.size() == m ||
        std::adjacent_find(loc.begin(), loc.end()) != loc.end()) continue;
    size_t k = 0;
    while (k < regions.size() && regions[k].loc != loc) k++;
    if (k == regions.size()) regions.push_back({"pool" + std::to_string(s), loc});
    rmap[s] = (int)k;
  }
  int kept = 0;
  dropped = 0;
  for (const DNNPoolCut &c : in.cuts) {
    if (c.type == DNN_POOL_SWAP) continue;   // the interchange rows: remap_swaps
    if (c.region < 0 || c.region >= (int)rmap.size() || rmap[c.region] < 0 || !(c.mu > 0)) { dropped++; continue; }
    // Extended P1 rows store a first region, then alternating members and
    // regions for mixed rows. A changed support no longer has that wire type.
    const bool pent = c.type >= 10 && c.type <= 25;
    const bool cc3 = c.type >= 30 && c.type <= 33;
    const bool cc5 = c.type >= 40 && c.type <= 55;
    if (pent || cc3 || cc5) {
      const int count = cc3 ? 3 : 5;
      bool ok = c.mem.size() == (size_t)(pent ? count : 2 * count - 1);
      std::array<int, 5> fac{};
      std::vector<int> cls;
      for (int i = 0; ok && i < count; i++) {
        const int a = c.mem[pent ? i : 2*i];
        const int r = pent || i == 0 ? c.region : c.mem[2*i-1];
        if (a < 0 || a >= n_orig || olocal[a] < 0 || (i && fac[i-1] >= olocal[a]) ||
            r < 0 || r >= (int)rmap.size() || rmap[r] < 0) { ok = false; break; }
        fac[i] = olocal[a];
        if (!pent) cls.push_back(rmap[r]);
      }
      if (!ok) { dropped++; continue; }
      const int s = rmap[c.region];
      Cut row = cc3 ? tri_cut(c.type - 30, fac[0], fac[1], fac[2], s, c.mu)
                    : pent_cut(c.type - (pent ? 10 : 40), fac, s, c.mu);
      row.tag = c.type;
      row.cls = std::move(cls);
      cuts.push_back(std::move(row));
      kept++;
      continue;
    }
    // the row in original indices
    Cut row;
    if (c.type >= 0 && c.type <= 3 && c.mem.size() == 3) row = tri_cut(c.type, c.mem[0], c.mem[1], c.mem[2], 0, c.mu);
    else if (c.type == DNN_POOL_ROW && c.mem.size() >= 3) {
      if (c.b < -n_orig || c.b > n_orig ||
          std::any_of(c.mem.begin(), c.mem.end(), [&](int x) { return x < -n_orig || x >= n_orig; })) {
        dropped++; continue;
      }
      row.k = c.b; row.mu = c.mu;
      for (int x : c.mem) { row.mem.push_back(x < 0 ? -x - 1 : x); row.sgn.push_back(x < 0 ? -1 : 1); }
    } else { dropped++; continue; }
    bool ok = true;
    for (int x : row.mem) ok = ok && x >= 0 && x < n_orig;
    Cut out;
    out.s = rmap[c.region]; out.k = row.k; out.mu = c.mu;
    for (size_t x = 0; ok && x < row.mem.size(); x++) {
      const int l = olocal[row.mem[x]];
      if (l >= 0) { out.mem.push_back(l); out.sgn.push_back(row.sgn[x]); continue; }
      // fixed since the pool was written: inside the parent's region or outside it
      const int at = cp.other_at && row.mem[x] < (int)cp.other_at->size() ? (*cp.other_at)[row.mem[x]] : -1;
      if (at < 0) { ok = false; break; }
      const std::vector<int> &S = in.regions[c.region];
      if (std::find(S.begin(), S.end(), at) != S.end()) out.k -= row.sgn[x];
    }
    for (size_t x = 1; ok && x < out.mem.size(); x++) ok = out.mem[x - 1] < out.mem[x];
    if (!ok || !canonical(out)) { dropped++; continue; }
    kept++;
    cuts.push_back(out);
  }
  return kept;
}

// the pool of these cuts at their multipliers, in original indices; only those with mu > 0
void export_pool(const std::vector<Cut> &cuts, const std::vector<Region> &regions, const std::vector<int> &free_orig,
                 const std::vector<int> &other_orig, int side, DNNPool &out)
{
  out = DNNPool();
  out.side = side;
  std::vector<int> rid(regions.size(), -1);
  auto region_id = [&](int s) {
    if (rid[s] < 0) {
      rid[s] = (int)out.regions.size();
      std::vector<int> r;
      for (int a : regions[s].loc) r.push_back(free_orig[a]);
      std::sort(r.begin(), r.end());
      out.regions.push_back(r);
    }
    return rid[s];
  };
  for (const Cut &c : cuts) {
    if (!(c.mu > 0)) continue;
    DNNPoolCut pc;
    pc.region = region_id(c.s); pc.mu = c.mu;
    pc.type = c.tag >= 0 ? c.tag : tri_type(c);
    if (pc.type >= 0) {
      pc.b = 0;
      for (size_t i = 0; i < c.mem.size(); i++) {
        if (!c.cls.empty() && i) pc.mem.push_back(region_id(c.cls[i]));
        pc.mem.push_back(other_orig[c.mem[i]]);
      }
    } else {
      pc.type = DNN_POOL_ROW; pc.b = c.k;
      for (size_t x = 0; x < c.mem.size(); x++) pc.mem.push_back(c.sgn[x] > 0 ? other_orig[c.mem[x]] : -other_orig[c.mem[x]] - 1);
    }
    out.cuts.push_back(pc);
  }
}

// the largest <L, v v'> - hsum over K random permutations of the node
// (v = (1, x), lifted index 1 + (first index) m + (second index)): every cut is
// valid, so a positive value means the term was assembled wrong
double check_term(const std::vector<double> &L, double hsum, int m, int K, unsigned seed)
{
  const int n1 = m * m + 1;
  std::mt19937 rng(seed);
  std::vector<int> pi(m), idx(m + 1);
  for (int i = 0; i < m; i++) pi[i] = i;
  double worst = -HUGE_VAL;
  for (int k = 0; k < K; k++) {
    std::shuffle(pi.begin(), pi.end(), rng);
    idx[0] = 0;
    for (int a = 0; a < m; a++) idx[a + 1] = 1 + a * m + pi[a];
    double v = 0;
    for (int r : idx) for (int c : idx) v += L[(size_t)r * n1 + c];
    worst = std::max(worst, v - hsum);
  }
  return worst;
}

std::vector<Region> prefix_regions(int m)
{
  std::vector<Region> out;
  for (int t = 1; t < m; t++) {
    Region r; r.name = "free<" + std::to_string(t);
    for (int a = 0; a < t; a++) r.loc.push_back(a);
    out.push_back(r);
  }
  return out;
}

// the regions of a cut phase: the grid's prefixes when a grid is given, else the
// prefixes of the free elements (bnb.C sets cp.prefix when it gives no grid)
static std::vector<Region> cut_regions(const DNNCutParams &cp, const std::vector<int> &free_orig, int n_orig, int m)
{
  if (!cp.regions.empty()) {
    // arbitrary regions in original indices (cp.regions), mapped to the free elements;
    // as grid_regions: no empty, full, duplicate or complementary sets
    std::vector<Region> out;
    if (cp.grid_rows > 0) out = grid_regions(cp.grid_rows, cp.grid_cols, free_orig, n_orig);
    std::vector<int> local(n_orig, -1);
    for (size_t t = 0; t < free_orig.size(); t++) local[free_orig[t]] = (int)t;
    std::set<std::vector<int>> seen;
    for (auto &r : out) {
      seen.insert(r.loc);
      std::vector<char> in(m, 0); for (int a : r.loc) in[a] = 1;
      std::vector<int> comp; for (int a = 0; a < m; a++) if (!in[a]) comp.push_back(a);
      seen.insert(comp);
    }
    for (size_t s = 0; s < cp.regions.size(); s++) {
      std::vector<char> in(m, 0);
      for (int x : cp.regions[s]) if (x >= 0 && x < n_orig && local[x] >= 0) in[local[x]] = 1;
      std::vector<int> loc, comp;
      for (int a = 0; a < m; a++) (in[a] ? loc : comp).push_back(a);
      if (loc.empty() || comp.empty() || seen.count(loc) || seen.count(comp)) continue;
      seen.insert(loc);
      out.push_back({"set" + std::to_string(s), loc});
    }
    return out;
  }
  if (cp.grid_rows > 0) return grid_regions(cp.grid_rows, cp.grid_cols, free_orig, n_orig);
  if (cp.prefix) return prefix_regions(m);
  return std::vector<Region>();
}

// ---- CP-ADMM (DNNYCuts in dnn.h; experiments/wil50_feasibility/roadmap/admm/cpadmm)
//
// A regional cut is lin(Y) <= h with lin(Y) = sum_i cp_i p_i + sum_{i<j} cw_ij W_ij
// in the moments of its region S (aggregate_all(); W symmetrised): lin(Y) = <G, Y>
// for the matrix G that add_rcut writes at mu = 1, ||G||^2 = |S| sum cp^2 +
// |S|(|S|-1)/2 sum cw^2. The Y-step projects X onto P ∩ {G_t Y <= h_t} by
// Dykstra's algorithm with the sets P (the box and fixed entries, as dnn.C's
// Y-step) and the half-spaces, in cyclic order. A half-space's correction is
// nu_t G_t with nu_t >= 0, and P comes first in a sweep, so with
// y + p_P + sum_t nu_t G_t = X the P-step is y = P(X - G'nu) whatever p_P was:
// the warm start is nu alone. The half-space steps (Hildreth's
// nu_t <- max(0, nu_t + (<G_t, y> - h_t) / ||G_t||^2), y -= d G_t) run on the
// regions' moments, kept exact under y -= d G_t: region S' gains -d cp_i k on
// p_i and -d cw_ij k(k-1)/2 on W_ij, k = |S ∩ S'|. The dense passes group the
// (a, b) blocks of Y by the set of regions holding both a and b (sigma), so
// each costs one pass over Y. Either side: on side 0 the region side is the
// first index (row 1 + a m + i, the (a, b) block contiguous), on side 1 the
// second (row 1 + i m + a, the (a, b) block the stride-m columns 1 + j m + b);
// only the two dense passes (pstep, dense_term) depend on it. Side 1 visits the
// same (a, b, i, j) in the same order of a and b, so the projector of side 1 on
// a transposed X is side 0's to the bit.
// With interchange rows (cut.swap) a pass is no longer exact Hildreth: a regional step moves the
// moments and a swap step the tracked rows of Y, and neither sees the other's steps until the
// next P-step. That costs convergence only: any nu >= 0 is certified.
struct CPTerm { int i, j; double c; int group; };          // j < 0: c p_i; else i < j: c W_ij
struct CPCut { int s, t0, t1, src; double h, g2, absrow; };   // terms [t0, t1); src: index in the pool

// the terms and right-hand side of a regional row (the sign convention of
// add_rcut and cut_rhs), ordered by (i, j) with a member's p term first
template<class Group>
void cp_cut_terms(const Cut &t, std::vector<CPTerm> &out, double &h, Group group)
{
  out.clear();
  const int n = (int)t.mem.size();
  for (int x = 0; x < n; x++) {
    const double c = t.sgn[x] > 0 ? (double)t.k : -(double)(t.k + 1);
    if (c != 0) out.push_back({t.mem[x], -1, c, group(x, x)});
    for (int y = x + 1; y < n; y++) out.push_back({t.mem[x], t.mem[y], t.sgn[x] * t.sgn[y] > 0 ? -1.0 : 1.0, group(x, y)});
  }
  h = cut_rhs(t);
}

// ---- interchange rows (cut.swap; dnncut.h, DNNSwapData) ----
// A row's identity in original indices: A index r holds B index a at this node. Either s and b
// are free, and the row is x_sb d >= 0 on lifted row (s, b); or s holds b, and it is d >= 0 on the
// first row (the exchange of two assignments of the node; r < s names it once).
struct SwapId { int r, a, s, b; };
struct SwapPrice { SwapId id; double mu; };

// a node as the rows see it: the free A and B indices in reduceQAP's order (ascending), which is
// the local order of the lifted index 1 + (local A index) m + (local B index)
struct SwapNode {
  const DNNSwapData *sd = nullptr;
  int n = 0, m = 0, n1 = 0;
  std::vector<int> rows, cols;     // original index of each local A / B index
  std::vector<int> lrow, lcol;     // and back, -1 when assigned
  std::vector<int> fixed;          // the assigned A indices

  bool init(const DNNSwapData *d, int m_)
  {
    *this = SwapNode();
    if (!d || !d->A || !d->B) return false;
    n = (int)d->p.size(); m = m_; n1 = m * m + 1;
    if (n != (int)d->A->m || n != (int)d->B->m) return false;
    lrow.assign(n, -1); lcol.assign(n, -1);
    std::vector<char> used(n, 0);
    for (int i = 0; i < n; i++) {
      if (d->p[i] < 0) { lrow[i] = (int)rows.size(); rows.push_back(i); continue; }
      if (d->p[i] >= n || used[d->p[i]]) return false;
      fixed.push_back(i); used[d->p[i]] = 1;
    }
    for (int a = 0; a < n; a++) if (!used[a]) { lcol[a] = (int)cols.size(); cols.push_back(a); }
    if ((int)rows.size() != m) return false;
    sd = d;
    return true;
  }

  // 0: a row on lifted row (s, b); 1: both assignments are the node's; -1: void here (r does not
  // hold a, or the node has s or b elsewhere, so x_sb = 0)
  int kind(const SwapId &k) const
  {
    if (!sd || k.r < 0 || k.r >= n || k.s < 0 || k.s >= n || k.a < 0 || k.a >= n || k.b < 0 || k.b >= n ||
        k.r == k.s || k.a == k.b || sd->p[k.r] != k.a) return -1;
    if (sd->p[k.s] == k.b) return 1;
    return sd->p[k.s] < 0 && lcol[k.b] >= 0 ? 0 : -1;
  }

  static SwapId canonical(const SwapId &k, int kd) { return kd == 1 && k.s < k.r ? SwapId{k.s, k.b, k.r, k.a} : k; }

  // The row as a cut <G, Y> <= h: g, n1 coefficients on lifted row q, G = (e_q g' + g e_q') / 2
  // off the diagonal and G_qq = g_q. With p the node's assignment plus s:b,
  //   d = c + sum_{j free, j != s} w(j, p_j),
  //   w(j, l) = (A_rj - A_sj)(B_bl - B_al) + (A_jr - A_js)(B_lb - B_la),
  //   c = (A_rr - A_ss)(B_bb - B_aa) + (A_rs - A_sr)(B_ba - B_ab) + C_rb + C_sa - C_ra - C_sb
  //       + sum_{j assigned, j != r, s} w(j, p_j)
  // for any A, B (asymmetric, with diagonals). Kind 0: q = (s, b), g_(jl) = -w(j, l), g_q = -c
  // (x_sb x_sb = x_sb carries the constant), h = 0. Kind 1: q = 0, g_(jl) = -w(j, l), h = c.
  bool fill(const SwapId &k, std::vector<double> &g, int &q, double &h) const
  {
    const int kd = kind(k);
    if (kd < 0) return false;
    const int r = k.r, a = k.a, s = k.s, b = k.b;
    double **A = sd->A->me, **B = sd->B->me;
    auto w = [&](int j, int l) {
      return (A[r][j] - A[s][j]) * (B[b][l] - B[a][l]) + (A[j][r] - A[j][s]) * (B[l][b] - B[l][a]); };
    double c = (A[r][r] - A[s][s]) * (B[b][b] - B[a][a]) + (A[r][s] - A[s][r]) * (B[b][a] - B[a][b]);
    if (sd->C) { double **C = sd->C->me; c += C[r][b] + C[s][a] - C[r][a] - C[s][b]; }
    for (int j : fixed) if (j != r && j != s) c += w(j, sd->p[j]);
    g.assign(n1, 0.0);
    for (int lj = 0; lj < m; lj++) {
      const int j = rows[lj];
      if (j == s) continue;
      double *gj = &g[1 + (size_t)lj * m];
      for (int ll = 0; ll < m; ll++) if (cols[ll] != b) gj[ll] = -w(j, cols[ll]);
    }
    if (kd == 0) { q = 1 + lrow[s] * m + lcol[b]; g[q] = -c; h = 0; }
    else { q = 0; h = c; }
    return true;
  }
};

// ||G||^2 and the sum of |entries| of a row's matrix
static void swap_norms(const std::vector<double> &g, int q, double &g2, double &absrow)
{
  g2 = 0; absrow = 0;
  for (double v : g) { g2 += v * v; absrow += fabs(v); }
  g2 = 0.5 * (g2 + g[q] * g[q]);
}

// a pool's interchange rows at this node (node = NULL: none are kept): a row whose cell the node
// has assigned becomes the exchange of two assignments, at its multiplier (x_sb = 1); one whose s
// or b the node has elsewhere is dropped (x_sb = 0); rows that coincide here add their multipliers
static int remap_swaps(const DNNPool &in, const SwapNode *node, std::vector<SwapPrice> &out, int &dropped)
{
  int kept = 0;
  for (const DNNPoolCut &c : in.cuts) {
    if (c.type != DNN_POOL_SWAP) continue;
    SwapId id = {0, 0, 0, 0};
    int kd = -1;
    if (node && c.mem.size() == 4 && c.mu > 0) { id = {c.mem[0], c.mem[1], c.mem[2], c.mem[3]}; kd = node->kind(id); }
    if (kd < 0) { dropped++; continue; }
    id = SwapNode::canonical(id, kd);
    size_t k = 0;
    while (k < out.size() && !(out[k].id.r == id.r && out[k].id.a == id.a && out[k].id.s == id.s && out[k].id.b == id.b)) k++;
    if (k < out.size()) out[k].mu += c.mu;
    else out.push_back({id, c.mu});
    kept++;
  }
  return kept;
}

static void export_swaps(const std::vector<SwapPrice> &rows, DNNPool &out)
{
  for (const SwapPrice &x : rows) {
    if (!(x.mu > 0)) continue;
    DNNPoolCut pc;
    pc.type = DNN_POOL_SWAP; pc.region = 0; pc.b = 0; pc.mu = x.mu;
    pc.mem = {x.id.r, x.id.a, x.id.s, x.id.b};
    out.cuts.push_back(pc);
  }
}

// the rows' term sum mu G into L, its sum of |entries| into abs_add, sum mu h (rounded up) into hsum;
// returns sum mu sum |g|, which bounds the sum of the |terms| a permutation picks
static double assemble_swaps(const std::vector<SwapPrice> &rows, const SwapNode &node, std::vector<double> &L,
                             double &abs_add, double &hsum)
{
  const int n1 = node.n1;
  std::vector<double> g;
  long double hs = 0, hab = 0, total = 0;
  for (const SwapPrice &x : rows) {
    int q; double h, g2, ab;
    if (!(x.mu > 0) || !node.fill(x.id, g, q, h)) continue;
    swap_norms(g, q, g2, ab);
    for (int c = 0; c < n1; c++) {
      if (g[c] == 0) continue;
      if (c == q) { L[(size_t)q * n1 + q] += x.mu * g[q]; continue; }
      const double v = 0.5 * x.mu * g[c];
      L[(size_t)q * n1 + c] += v; L[(size_t)c * n1 + q] += v;
    }
    abs_add += x.mu * ab * (1 + 1e-12);
    total += (long double)x.mu * ab;
    hs += (long double)x.mu * h; hab += fabsl((long double)x.mu * h);
  }
  if (hab > 0) hsum = nextafter(hsum + (double)hs + 4.0 * (DBL_EPSILON / 2) * ((double)hab + fabs(hsum)) + DBL_TRUE_MIN, HUGE_VAL);
  return (double)total * (1 + 1e-12);
}

// the largest |<G, Y(p)> - h - (the exchange's cost difference, by two evaluations of f)| relative
// to the row's scale, over K random completions p of the node: a guard on a row's coefficients
// (QAP_DNN_POOL_CHECK). x_sb = 0: the row must vanish.
static double check_swap_row(const SwapNode &node, const SwapId &id, int K, unsigned seed)
{
  std::vector<double> g;
  int q; double h, g2, ab;
  if (!node.fill(id, g, q, h)) return 0;
  swap_norms(g, q, g2, ab);
  const DNNSwapData &d = *node.sd;
  const int n = node.n, m = node.m;
  auto f = [&](const std::vector<int> &p) {
    long double v = 0;
    for (int i = 0; i < n; i++) {
      if (d.C) v += d.C->me[i][p[i]];
      for (int j = 0; j < n; j++) v += (long double)d.A->me[i][j] * d.B->me[p[i]][p[j]];
    }
    return v; };
  std::mt19937 rng(seed);
  std::vector<int> pi(m), p(n);
  for (int i = 0; i < m; i++) pi[i] = i;
  double worst = 0;
  for (int k = 0; k < K; k++) {
    std::shuffle(pi.begin(), pi.end(), rng);
    if (q > 0 && k % 2 == 0) {   // every other one through the row's cell
      const int ls = node.lrow[id.s], lb = node.lcol[id.b];
      for (int i = 0; i < m; i++) if (pi[i] == lb) { std::swap(pi[i], pi[ls]); break; }
    }
    p = d.p;
    for (int i = 0; i < m; i++) p[node.rows[i]] = node.cols[pi[i]];
    double val = -h;   // <G, Y(p)>: y_c = 1 on the completion's cells, times y_q
    const bool on = q == 0 || pi[(q - 1) / m] == (q - 1) % m;
    if (on) for (int i = 0; i < m; i++) val += g[1 + (size_t)i * m + pi[i]];
    double want = 0;   // cut form: -(x_sb d)
    if (on) { std::vector<int> p2 = p; std::swap(p2[id.r], p2[id.s]); want = (double)(f(p) - f(p2)); }
    worst = std::max(worst, fabs(val - want) / std::max(1.0, ab));
  }
  return worst;
}

static std::vector<std::vector<int>> auto_clusters_upgma(const MAT *M, int K)
{
  const int m = M->m;
  if (K < 2 || m < 2) return {};
  K = std::min(K, m);
  std::vector<std::vector<int>> cls(m);
  for (int i = 0; i < m; i++) cls[i] = {i};
  while ((int)cls.size() > K) {
    int bi = 0, bj = 1;
    double bd = HUGE_VAL;
    for (int i = 0; i < (int)cls.size(); i++)
      for (int j = i + 1; j < (int)cls.size(); j++) {
        double sum = 0;
        for (int a : cls[i]) for (int b : cls[j]) sum += 0.5 * (M->me[a][b] + M->me[b][a]);
        const double d = sum / (double)(cls[i].size() * cls[j].size());
        if (d < bd) { bd = d; bi = i; bj = j; }
      }
    cls[bi].insert(cls[bi].end(), cls[bj].begin(), cls[bj].end());
    std::sort(cls[bi].begin(), cls[bi].end());
    cls.erase(cls.begin() + bj);
  }
  std::sort(cls.begin(), cls.end(), [](const std::vector<int> &a, const std::vector<int> &b) {
    return a.front() < b.front();
  });
  return cls;
}

static std::vector<std::vector<int>> resolve_clusters(const DNNCutParams &cp, const MAT *A, const MAT *B,
                                                      const std::vector<int> &free_orig, int n_orig)
{
  const int m = (int)free_orig.size();
  if (!cp.clusters.empty()) {
    std::vector<int> local(n_orig, -1);
    for (int t = 0; t < m; t++) local[free_orig[t]] = t;
    std::vector<char> used(m, 0);
    std::vector<std::vector<int>> out;
    for (const auto &cl : cp.clusters) {
      std::vector<int> loc;
      for (int x : cl)
        if (x >= 0 && x < n_orig && local[x] >= 0 && !used[local[x]]) {
          used[local[x]] = 1;
          loc.push_back(local[x]);
        }
      std::sort(loc.begin(), loc.end());
      if (!loc.empty() && (int)loc.size() < m) out.push_back(loc);
    }
    return out.size() >= 2 ? out : std::vector<std::vector<int>>();
  }
  if (cp.auto_clusters >= 2)
    return auto_clusters_upgma(cp.side == 0 ? A : B, cp.auto_clusters);
  return {};
}

// A group is either a region squared, or a Cartesian product of two
// clusters. P counts the diagonal, W counts ordered off-diagonal pairs.
// The reverse signature supplies the transpose half for a mixed product.
struct Overlap { int group; double diag, pair; };

class CutProjector : public DNNYCuts {
public:
  int m = 0, n1 = 0, R = 0;
  int side = 0;                    // the region side: 0 the first lifted index, 1 the second (Lift)
  int sweeps = 1, passes = 1;      // Dykstra sweeps per Y-step, half-space passes per sweep
  std::vector<double> init_mu;     // optional start multipliers (unscaled), applied at the first Y-step
  double init_scale = 0;           // as nu = mu / (scale beta)
  // separation inside the solve (DNNCutParams::cp_every, cp_k): every sep_every Y-steps,
  // up to sep_k new violated regional triangles on the Y-step's output, ranked by
  // violation, appended with nu = 0
  int sep_every = 0, sep_k = 0;
  std::vector<Cut> pool;           // the cuts (CPCut::src indexes it)
  std::set<std::vector<int>> keys; // the pool's rows
  int n_sep = 0, last_found = 0, last_added = 0, n_added = 0;
  double last_maxv = 0, t_sep = 0;
  // the stall rule per check (dnn_cut_cp): after stall_window iterations, stop when
  // cutoff - best > stall_factor * (best(t) - best(t - stall_window)), best >= first_lb
  int stall_window = 0;
  bool trace_hist = false;
  double stall_factor = 3.0, stall_cutoff = HUGE_VAL, stall_first = -HUGE_VAL;
  bool stalled = false;
  std::vector<std::pair<int, double>> giveup;   // cut.giveup: (T, G) pairs, see DNNCutParams
  bool gaveup = false;
  // cut.handover (DNNCutParams): ho_w > 0 replaces the stall rule; ho_kids = m, ho_unit = 0.1% of |cutoff|
  int ho_w = 0, ho_kids = 0, ho_t0 = -1;
  double ho_n0 = 0, ho_a = 0, ho_b = 0, ho_phi = 1.5, ho_unit = 1, ho_p = 2, ho_kappa = 0;
  std::vector<std::pair<int, double>> best_hist;
  std::vector<std::vector<int>> rloc;
  std::vector<CPCut> cuts;
  std::vector<CPTerm> terms;
  std::vector<double> nu;          // Dykstra corrections: nu_t G_t, nu_t >= 0
  std::vector<int> sig2;           // m x m: the sigma of (a, b), -1 when no region holds both
  std::vector<std::vector<int>> sig_reg;     // regions of each sigma
  int K = 0, groups = 0;
  int sep_pent = 0, sep_cc3 = 0, sep_cc5 = 0;
  std::vector<int> cluster_region, cluster_index, reverse_sig;
  std::vector<std::vector<Overlap>> ovl;
  std::vector<Overlap> self;
  std::vector<unsigned char> active_group;
  int product(int r, int s) const { return R + r * K + s; }
  std::vector<double> Pag, Wag;    // moments of the current y, per region (W: i < j used)
  std::vector<double> CPs, CWs;    // sum_t nu_t c_t per region (the P-step's G'nu)
  std::vector<double> Csig, Dsig, Gsig, Gdsig;   // per sigma: 1/2 sum CW, sum CP; block sums of y
  // scratch of dense_term and cert_term_at (review E10, Nov 9: no allocation per check)
  mutable std::vector<long double> dt_cp, dt_cw, dt_cs, dt_ds;
  mutable std::vector<std::vector<double>> dt_C, dt_D;
  mutable std::vector<double> ct_nu;
  double beta_last = 0;
  bool diagnostics = false;       // verbose dnn_bound reads trace()
  // diagnostics of the last Y-step (trace)
  double last_viol = 0, last_dstep = 0, last_rnorm = 0;
  int last_nviol = 0, last_nact = 0;
  // CPU seconds: P-steps, half-space passes (inside the hook's total)
  double t_p = 0, t_h = 0;
  int n_p = 0, n_h = 0;
  static double tcpu() { timespec ts; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &ts); return ts.tv_sec + 1e-9 * ts.tv_nsec; }

  static std::vector<int> cut_key(const Cut &c)
  {
    std::vector<int> v = {c.s, c.k};
    v.insert(v.end(), c.mem.begin(), c.mem.end());
    v.insert(v.end(), c.sgn.begin(), c.sgn.end());
    if (!c.cls.empty()) {
      v[0] = -1;   // different key space from the single-region rows
      v.insert(v.end(), c.cls.begin(), c.cls.end());
    }
    return v;
  }

  // Interchange rows (cut.swap; SwapNode above): the second row kind, a CPCut with s = -1 and src
  // its index in swaps, its multiplier in nu like a triangle's. A row's matrix lives on one lifted
  // row q (and its mirror column); per lifted row that holds a row ("tracked"), tS is sum nu g, the
  // P-step's correction, and tY the current y on that row, which the half-space steps read and
  // move as hpass does the regions' moments. With no such row every path below is the triangles'.
  struct SwapCut { SwapId id; int q; double mu; std::vector<double> g; };
  SwapNode snode;
  int swap_k = 0;                  // rows added per separation,
  double swap_eff = 0.01;          // of those violated by more than this times ||G||
  std::vector<SwapCut> swaps;
  std::set<std::vector<int>> swap_keys;
  std::vector<int> trow, tq;       // lifted row -> its tracked slot (-1), and back
  std::vector<std::vector<double>> tS, tY;
  std::vector<int> lu, lv;         // lifted index -> local A index, local B index
  int n_swap_added = 0, last_swap_found = 0, last_swap_added = 0;
  double last_swap_eff = 0;
  mutable std::vector<std::vector<long double>> dt_S;   // dense_term: sum mu g per tracked row
  mutable std::vector<char> dt_on;

  void swap_setup(const SwapNode &node, int k, double eff)
  {
    snode = node; swap_k = k; swap_eff = eff;
    trow.assign(n1, -1);
    lu.assign(n1, -1); lv.assign(n1, -1);
    for (int c = 1; c < n1; c++) { lu[c] = (c - 1) / m; lv[c] = (c - 1) % m; }
  }

  // the row into the projector with a zero multiplier (mu0: its inherited one, for init_mu);
  // returns its index in cuts, the existing one's when the row is there, -1 when it is void
  int add_swap(SwapId id, double mu0 = 0)
  {
    const int kd = snode.kind(id);
    if (kd < 0) return -1;
    id = SwapNode::canonical(id, kd);
    const std::vector<int> key = {id.r, id.a, id.s, id.b};
    if (swap_keys.count(key)) {
      for (size_t t = 0; t < cuts.size(); t++)
        if (cuts[t].s < 0 && swaps[cuts[t].src].id.r == id.r && swaps[cuts[t].src].id.s == id.s &&
            swaps[cuts[t].src].id.a == id.a && swaps[cuts[t].src].id.b == id.b) { swaps[cuts[t].src].mu += mu0; return (int)t; }
      return -1;
    }
    SwapCut sc;
    sc.id = id; sc.mu = mu0;
    CPCut k;
    k.s = -1; k.t0 = k.t1 = 0; k.src = (int)swaps.size();
    if (!snode.fill(id, sc.g, sc.q, k.h)) return -1;
    swap_norms(sc.g, sc.q, k.g2, k.absrow);
    if (!(k.g2 > 0) || !std::isfinite(k.g2)) return -1;
    if (trow[sc.q] < 0) {
      trow[sc.q] = (int)tq.size(); tq.push_back(sc.q);
      tS.emplace_back(n1, 0.0); tY.emplace_back(n1, 0.0);
    }
    swaps.push_back(std::move(sc));
    swap_keys.insert(key);
    cuts.push_back(k);
    nu.push_back(0.0);
    return (int)cuts.size() - 1;
  }

  // a cut's inherited multiplier (dnn_cut_cp's init_mu)
  double mu0(size_t t) const { return cuts[t].s < 0 ? swaps[cuts[t].src].mu : pool[cuts[t].src].mu; }

  // whether Y's entry (r, c) is zero whatever X: the gangster pattern and the eliminated assignments
  bool forced_zero(int r, int c, const unsigned char *elim) const
  {
    if (r == 0) return c > 0 && elim && elim[c - 1];
    if (c == 0) return elim && elim[r - 1];
    if (elim && (elim[r - 1] || elim[c - 1])) return true;
    return (lu[r] == lu[c]) != (lv[r] == lv[c]);
  }

  // the triangles' correction of entry (r, c) (not forced to zero) and the block sum it is counted
  // in (NULL: in no region's moments), as pstep has them
  double *group_sum(int r, int c, double &corr)
  {
    corr = 0;
    if (r == 0 || c == 0) return nullptr;
    const int a = side ? lv[r] : lu[r], i = side ? lu[r] : lv[r], b = side ? lv[c] : lu[c], j = side ? lu[c] : lv[c];
    const int g = sig2[(size_t)a * m + b];
    if (g < 0) return nullptr;
    const size_t at = a == b ? (size_t)g * m + i : (size_t)g * m * m + (size_t)i * m + j;
    corr = a == b ? Dsig[at] : Csig[at];
    return a == b ? &Gdsig[at] : &Gsig[at];
  }

  // The interchange rows' part of the P-step, after the triangles' (which left Y = P(X - the
  // triangles' term) where `wrote`, and the block sums of that Y where `moments`): the entries of
  // the tracked rows and their mirror columns again with the rows' correction, Y and the block
  // sums moved by the difference, and the tracked rows' y kept for the half-space steps.
  // Only the final projection overwrites X. Retain the entries that the
  // swap pass needs to reproject, including their mirror columns.
  std::vector<double> swap_x;
  void save_swap_input(const double *X)
  {
    swap_x.resize(2 * tq.size() * n1);
    for (size_t k = 0; k < tq.size(); k++) {
      double *v = swap_x.data() + 2 * k * n1;
      const double *row = X + (size_t)tq[k] * n1;
      std::copy(row, row + n1, v);
      for (int i = 0; i < n1; i++) v[n1 + i] = X[(size_t)i * n1 + tq[k]];
    }
  }

  void swap_pstep(const double *X, double *Y, const unsigned char *elim, bool wrote, bool moments)
  {
    auto clip = [](double v) { return std::min(1.0, std::max(0.0, v)); };
    auto entry = [&](int r, int c, double sub) {
      if (forced_zero(r, c, elim)) return 0.0;
      double tri;
      double *gs = group_sum(r, c, tri);
      const double x = !wrote || X != Y ? X[(size_t)r * n1 + c]
                       : trow[r] >= 0 ? swap_x[2 * (size_t)trow[r] * n1 + c]
                                      : swap_x[(2 * (size_t)trow[c] + 1) * n1 + r];
      const double y = clip(x - tri - sub);
      if (sub != 0) {
        const double old = clip(x - tri);
        if (y != old) {
          if (wrote) Y[(size_t)r * n1 + c] = y;
          if (moments && gs) *gs += y - old;
        }
      }
      return y;
    };
    for (size_t k = 0; k < tq.size(); k++) {
      const int q = tq[k];
      const double *S = tS[k].data();
      double *y = tY[k].data();
      for (int c = 0; c < n1; c++) {
        if (c == q) { y[q] = q == 0 ? 1.0 : entry(q, q, S[q]); continue; }
        const int k2 = trow[c];
        y[c] = entry(q, c, 0.5 * (S[c] + (k2 >= 0 ? tS[k2][q] : 0.0)));
        if (k2 < 0 && S[c] != 0) entry(c, q, 0.5 * S[c]);   // a tracked c has it as its own entry
      }
    }
  }

  // a row's value <G, y> - h on its tracked row
  double swap_value(const CPCut &c) const
  {
    const SwapCut &w = swaps[c.src];
    const double *y = tY[trow[w.q]].data(), *g = w.g.data();
    double v = -c.h;
    for (int x = 0; x < n1; x++) v += g[x] * y[x];
    return v;
  }

  // the half-space step of a row whose multiplier moved by d: y -= d G on the tracked rows, tS += d g
  void swap_step(const CPCut &c, double d)
  {
    const SwapCut &w = swaps[c.src];
    const int q = w.q, k = trow[q];
    const double *g = w.g.data();
    double *y = tY[k].data(), *S = tS[k].data();
    for (int x = 0; x < n1; x++) { S[x] += d * g[x]; y[x] -= 0.5 * d * g[x]; }
    y[q] -= 0.5 * d * g[q];   // the diagonal entry is whole
    for (size_t k2 = 0; k2 < tq.size(); k2++) if ((int)k2 != k) tY[k2][q] -= 0.5 * d * g[tq[k2]];
  }

  // Separation of the rows on a Y-step's output: every row of every assignment of the node (and
  // every pair of assignments), O(m^4) per assignment; the swap_k of the largest violation /
  // ||G|| above swap_eff that are not in the pool are added with nu = 0
  void separate_swaps(const double *Y)
  {
    if (swap_k <= 0 || !snode.sd) return;
    const double t0 = tcpu();
    std::vector<std::pair<double, SwapId>> found;
    std::vector<double> g;
    double emax = 0;
    auto consider = [&](const SwapId &id) {
      int q; double h;
      if (swap_keys.count({id.r, id.a, id.s, id.b}) || !snode.fill(id, g, q, h)) return;
      const double *y = Y + (size_t)q * n1;
      double v = -h, g2 = 0;
      for (int c = 0; c < n1; c++) { v += g[c] * y[c]; g2 += g[c] * g[c]; }
      g2 = 0.5 * (g2 + g[q] * g[q]);
      if (!(g2 > 0)) return;
      const double e = v / sqrt(g2);
      emax = std::max(emax, e);
      if (e > swap_eff) found.push_back({e, id});
    };
    for (size_t x = 0; x < snode.fixed.size(); x++) {
      const int r = snode.fixed[x], a = snode.sd->p[r];
      for (int s : snode.rows) for (int b : snode.cols) consider({r, a, s, b});
      for (size_t z = x + 1; z < snode.fixed.size(); z++) consider({r, a, snode.fixed[z], snode.sd->p[snode.fixed[z]]});
    }
    const size_t want = std::min(found.size(), (size_t)swap_k);
    std::partial_sort(found.begin(), found.begin() + want, found.end(),
                      [](const std::pair<double, SwapId> &u, const std::pair<double, SwapId> &w) { return u.first > w.first; });
    int added = 0;
    for (size_t k = 0; k < want; k++) added += add_swap(found[k].second) >= 0;
    n_swap_added += added; last_swap_added = added; last_swap_found = (int)found.size(); last_swap_eff = emax;
    t_sep += tcpu() - t0;
  }

  // the rows with a multiplier, at mu = f nu, for the children's pool
  void swap_prices(long double f, std::vector<SwapPrice> &out) const
  {
    for (size_t t = 0; t < cuts.size(); t++)
      if (cuts[t].s < 0 && nu[t] > 0) out.push_back({swaps[cuts[t].src].id, (double)(f * (long double)nu[t])});
  }

  // dense_term's part for the rows: (e_q S_q' + S_q e_q') / 2 off the diagonal and S_q[q] on it, from
  // the long double sums dt_S, one rounding and one addition per entry
  void swap_term(double *L) const
  {
    for (size_t k = 0; k < tq.size(); k++) {
      if (!dt_on[k]) continue;
      const int q = tq[k];
      const std::vector<long double> &S = dt_S[k];
      for (int c = 0; c < n1; c++) {
        if (c == q) { L[(size_t)q * n1 + q] += (double)S[q]; continue; }
        const int k2 = trow[c];
        if (k2 >= 0 && dt_on[k2]) { L[(size_t)q * n1 + c] += (double)(0.5L * (S[c] + dt_S[k2][q])); continue; }   // (c, q): row c's
        const double v = (double)(0.5L * S[c]);
        if (v == 0) continue;
        L[(size_t)q * n1 + c] += v; L[(size_t)c * n1 + q] += v;
      }
    }
  }

  // the cut pool[ci] into the projector (terms, ||G||^2, magnitudes); false when it
  // has no terms
  bool add_cut(int ci)
  {
    const Cut &c = pool[ci];
    if (c.cls.empty()) {
      if (c.s < 0 || c.s >= R) return false;
    } else {
      // An inherited mixed row may no longer map to the new partition.
      for (int r : c.cls)
        if (r < 0 || r >= (int)cluster_index.size() || cluster_index[r] < 0) return false;
    }
    std::vector<CPTerm> tt;
    double h;
    cp_cut_terms(c, tt, h, [&](int x, int y) {
      return c.cls.empty() ? c.s : product(cluster_index[c.cls[x]], cluster_index[c.cls[y]]);
    });
    if (tt.empty()) return false;
    CPCut k;
    k.s = c.s; k.h = h; k.t0 = (int)terms.size(); k.src = ci;
    double g2 = 0, ab = 0;
    for (auto &x : tt) {
      terms.push_back(x);
      const Overlap &w = self[x.group];
      const double norm = x.j < 0 ? w.diag : w.pair;
      g2 += norm * x.c * x.c;
      ab += fabs(x.c) * (x.j < 0 ? norm : 2 * norm);
    }
    k.t1 = (int)terms.size(); k.g2 = g2; k.absrow = ab;
    if (!(g2 > 0)) { terms.resize(k.t0); return false; }
    cuts.push_back(k);
    nu.push_back(0.0);
    keys.insert(cut_key(c));
    return true;
  }

  CutProjector(int m_, const std::vector<Region> &regions, int regional,
               const std::vector<int> &clusters, const std::vector<Cut> &src_pool, int side_)
  {
    m = m_; n1 = m * m + 1; R = regional; side = side_;
    cluster_region = clusters;
    K = (int)clusters.size();
    groups = R + K * K;
    std::vector<int> cluster(m, -1);
    cluster_index.assign(regions.size(), -1);
    for (int r = 0; r < K; r++) {
      cluster_index[clusters[r]] = r;
      for (int a : regions[clusters[r]].loc) cluster[a] = r;
    }
    std::vector<std::vector<char>> in(R, std::vector<char>(m, 0));
    for (int s = 0; s < R; s++) {
      rloc.push_back(regions[s].loc);
      for (int a : rloc.back()) in[s][a] = 1;
    }
    // Block signatures and overlap counts use the same membership test.
    std::map<std::vector<int>, int> sid;
    std::vector<int> diag, off;
    sig2.assign((size_t)m * m, -1);
    for (int a = 0; a < m; a++)
      for (int b = 0; b < m; b++) {
        std::vector<int> key;
        for (int s = 0; s < R; s++) if (in[s][a] && in[s][b]) key.push_back(s);
        if (cluster[a] >= 0 && cluster[b] >= 0) key.push_back(product(cluster[a], cluster[b]));
        if (key.empty()) continue;
        auto entry = sid.emplace(key, (int)sig_reg.size());
        if (entry.second) { sig_reg.push_back(key); diag.push_back(0); off.push_back(0); }
        const int g = entry.first->second;
        sig2[(size_t)a * m + b] = g;
        (a == b ? diag : off)[g]++;
      }
    const size_t mm = (size_t)m * m, ns = sig_reg.size();
    reverse_sig.resize(ns);
    for (int a = 0; a < m; a++) for (int b = 0; b < m; b++) {
      const int g = sig2[(size_t)a * m + b];
      if (g >= 0) reverse_sig[g] = sig2[(size_t)b * m + a];
    }
    // Each off-diagonal coefficient is split between two symmetric entries.
    ovl.resize(groups); self.resize(groups);
    std::vector<std::vector<int>> by_group(groups);
    for (size_t g = 0; g < ns; g++) for (int s : sig_reg[g]) by_group[s].push_back((int)g);
    for (int s = 0; s < groups; s++) {
      std::map<int, Overlap> weights;
      for (int g : by_group[s]) for (int u : sig_reg[g]) {
        Overlap &w = weights[u];
        w.group = u; w.diag += diag[g]; w.pair += 0.5 * off[g];
      }
      for (const auto &kv : weights) ovl[s].push_back(kv.second);
      self[s] = weights[s];
    }
    active_group.resize(groups);
    Pag.assign((size_t)groups * m, 0); Wag.assign(groups * mm, 0);
    CPs.assign((size_t)groups * m, 0); CWs.assign(groups * mm, 0);
    Csig.assign(ns * mm, 0); Dsig.assign(ns * m, 0); Gsig.assign(ns * mm, 0); Gdsig.assign(ns * m, 0);
    pool = src_pool;
    for (size_t ci = 0; ci < pool.size(); ci++) add_cut((int)ci);
  }

  size_t nsig() const { return sig_reg.size(); }

  // CPs, CWs from nu, exactly (the incremental sums drift by rounding)
  void rebuild_sums()
  {
    std::fill(active_group.begin(), active_group.end(), 0);
    std::fill(CPs.begin(), CPs.end(), 0.0); std::fill(CWs.begin(), CWs.end(), 0.0);
    const size_t mm = (size_t)m * m;
    for (size_t t = 0; t < cuts.size(); t++) {
      if (!(nu[t] > 0)) continue;
      const CPCut &c = cuts[t];
      for (int q = c.t0; q < c.t1; q++) {
        const CPTerm &x = terms[q];
        active_group[x.group] = 1;
        if (x.j < 0) CPs[(size_t)x.group * m + x.i] += nu[t] * x.c;
        else CWs[x.group * mm + (size_t)x.i * m + x.j] += nu[t] * x.c;
      }
    }
    if (swaps.empty()) return;
    for (auto &S : tS) std::fill(S.begin(), S.end(), 0.0);
    for (size_t t = 0; t < cuts.size(); t++) {
      if (cuts[t].s >= 0 || !(nu[t] > 0)) continue;
      const SwapCut &w = swaps[cuts[t].src];
      double *S = tS[trow[w.q]].data();
      for (int x = 0; x < n1; x++) S[x] += nu[t] * w.g[x];
    }
  }

  // Intermediate projections need only the moments used by the next H-pass.
  // No output Y here. The signatures omit no contributing block. Visit each
  // sigma's terms in the same (a,b) order as the ordinary side-specific paths.
  template<bool rows1>
  void pstep_groups(const double *X, const unsigned char *elim)
  {
    const size_t mm = (size_t)m * m, stride = rows1 ? (size_t)m : 1;
    const int per = (n1 + 8 * m - 1) / (8 * m);
    auto clip = [](double v) { return std::min(1.0, std::max(0.0, v)); };
    if (rows1) rowx.resize(n1);
    for (int u = 0; u < m; u++)
      for (int v = 0; v < m; v++) {
        const int a = rows1 ? v : u, i = rows1 ? u : v;
        const size_t r = 1 + (size_t)u * m + v;
        if (elim && elim[r - 1]) continue;
        const double *xr = X + r * n1;
        const double *xn = r + 1 < (size_t)n1 ? xr + n1 : xr;
        if (rows1) std::copy(xr, xr + n1, rowx.begin());
        const double *xx = (rows1 ? rowx.data() : xr) + 1;
        for (int b = 0; b < m; b++) {
          if (rows1) for (int k = 0; k < per; k++) {
            const size_t o = ((size_t)b * per + k) * 8;
            if (o < (size_t)n1) __builtin_prefetch(xn + o, 0, 3);
          }
          const int g = sig2[(size_t)a * m + b];
          if (g < 0) continue;
          const double *xb = xx + (rows1 ? (size_t)b : (size_t)b * m);
          if (b == a) {
            const size_t di = (size_t)g * m + i;
            Gdsig[di] += clip(xb[i * stride] - Dsig[di]);
          } else {
            const size_t gi = g * mm + (size_t)i * m;
            const double *cs = Csig.data() + gi;
            double *gs = Gsig.data() + gi;
            if (!elim) {
              for (int j = 0; j < m; j++) gs[j] += clip(xb[j * stride] - cs[j]);
              gs[i] = 0;   // gangster diagonal, zero for every such block
            } else {
              for (int j = 0; j < m; j++) {
                if (j == i) continue;
                const size_t col0 = rows1 ? (size_t)j * m + b : (size_t)b * m + j;
                if (!elim[col0]) gs[j] += clip(xb[j * stride] - cs[j]);
              }
            }
          }
        }
      }
  }

  // the P-step: Y = P(X - G'nu) (P as dnn.C's Y-step: clip to [0, 1], Y_00 = 1, the
  // gangster and eliminated zeros), and the regions' moments of Y
  void pstep(const double *X, double *Y, const unsigned char *elim, bool moments = true)
  {
    const size_t mm = (size_t)m * m, ns = nsig();
    std::fill(Csig.begin(), Csig.end(), 0.0); std::fill(Dsig.begin(), Dsig.end(), 0.0);
    for (size_t g = 0; g < ns; g++) {
      double *cs = &Csig[g * mm], *ds = &Dsig[g * m];
      for (int s : sig_reg[g]) {
        if (!active_group[s]) continue;
        const double *cw = &CWs[s * mm], *cpv = &CPs[(size_t)s * m];
        for (int i = 0; i < m; i++) {
          ds[i] += cpv[i];
          for (int j = i + 1; j < m; j++) cs[(size_t)i * m + j] += 0.5 * cw[(size_t)i * m + j];
        }
      }
      double *rev = &Csig[reverse_sig[g] * mm];
      for (int i = 0; i < m; i++) for (int j = i + 1; j < m; j++) rev[(size_t)j * m + i] = cs[(size_t)i * m + j];
    }
    if (moments) {
      std::fill(Gsig.begin(), Gsig.end(), 0.0);
      std::fill(Gdsig.begin(), Gdsig.end(), 0.0);
    }
    auto clip = [](double v) { return std::min(1.0, std::max(0.0, v)); };
    if (!write_y) {
      if (side == 1) pstep_groups<true>(X, elim);
      else pstep_groups<false>(X, elim);
      if (!swaps.empty()) swap_pstep(X, Y, elim, false, true);
      moments_from_groups();
      return;
    }
    if (!swaps.empty() && X == Y) save_swap_input(X);
    Y[0] = 1.0;
    for (int c = 1; c < n1; c++) Y[c] = clip(X[c]);
    if (elim) for (int c = 1; c < n1; c++) if (elim[c - 1]) Y[c] = 0;
    if (side == 1) {
      pstep_rows1(X, Y, elim, moments);
      if (!swaps.empty()) swap_pstep(X, Y, elim, write_y, moments);
      if (moments) moments_from_groups();
      return;
    }
    for (int a = 0; a < m; a++)
      for (int i = 0; i < m; i++) {
        const size_t r = 1 + (size_t)a * m + i;
        const double *xr = X + r * n1;
        double *yr = Y + r * n1;
        const bool erow = elim && elim[r - 1];
        for (int b = 0; b < m; b++) {
          const int g = sig2[(size_t)a * m + b];
          const double *xb = xr + 1 + (size_t)b * m;
          double *yb = yr + 1 + (size_t)b * m;
          if (b == a) {
            const double xi = xb[i];   // X and Y can alias
            for (int j = 0; j < m; j++) yb[j] = 0;
            yb[i] = clip(g >= 0 ? xi - Dsig[(size_t)g * m + i] : xi);
          } else {
            if (g >= 0) { const double *cs = &Csig[g * mm + (size_t)i * m]; for (int j = 0; j < m; j++) yb[j] = clip(xb[j] - cs[j]); }
            else for (int j = 0; j < m; j++) yb[j] = clip(xb[j]);
            yb[i] = 0;   // gangster: same second index
          }
        }
        yr[0] = clip(xr[0]);
        if (erow) for (int c = 0; c < n1; c++) yr[c] = 0;
        else if (elim) for (int c = 1; c < n1; c++) if (elim[c - 1]) yr[c] = 0;
        if (!moments) continue;
        for (int b = 0; b < m; b++) {
          const int g = sig2[(size_t)a * m + b];
          if (g < 0) continue;
          const double *yb = yr + 1 + (size_t)b * m;
          if (b == a) Gdsig[(size_t)g * m + i] += yb[i];
          else { double *gs = &Gsig[g * mm + (size_t)i * m]; for (int j = 0; j < m; j++) gs[j] += yb[j]; }
        }
      }
    if (!swaps.empty()) swap_pstep(X, Y, elim, true, moments);
    if (moments) moments_from_groups();
  }

  // the rows of the P-step on side 1: row r = 1 + i m + a (i the other side's element,
  // a the region side's), column 1 + j m + b; the side-0 block (a, b) is the columns of
  // second index b, at stride m. Gangster zeros: same first index (j = i, b != a) and
  // same second index (b = a, j != i). Csig, Dsig and the block sums Gsig, Gdsig are
  // side 0's, and each (i, j, sigma) receives its terms in the same order of (a, b).
  // Each row goes through two row buffers (rowx, rowy), so that memory is read and
  // written in sequence and the stride-m passes stay in L1, and the next row is
  // prefetched meanwhile: 10.3 ms per P-step against 16 ms in place and side 0's
  // 8.8 ms, m = 47, caches flushed (README.md, "Side 1")
  std::vector<double> rowx, rowy;
  // write_y = false (run(), every pstep but an iteration's last): the row is not stored in Y. Between two
  // psteps only Pag and Wag are read (hpass, value, residuals), and they come from the group sums below, which
  // are taken from rowy; Y is read after the last pstep only. With cut.cp_sweeps = 3:1 that is three of four
  // stores of the n1 x n1 matrix (36 MB at m = 47) not made, for the same iterates bit for bit. Side 0's pstep
  // reads its sums back from Y and always writes.
  bool write_y = true;
  void pstep_rows1(const double *X, double *Y, const unsigned char *elim, bool moments)
  {
    const size_t mm = (size_t)m * m, sm = (size_t)m;
    auto clip = [](double v) { return std::min(1.0, std::max(0.0, v)); };
    rowx.resize(n1); rowy.resize(n1);
    const int per = (n1 + 8 * m - 1) / (8 * m);   // cache lines of the next row to prefetch per b
    for (int i = 0; i < m; i++)
      for (int a = 0; a < m; a++) {
        const size_t r = 1 + (size_t)i * m + a;
        const double *xr = X + r * n1;
        double *yr = Y + r * n1;
        const double *xn = r + 1 < (size_t)n1 ? xr + n1 : xr;
        double *yn = r + 1 < (size_t)n1 ? yr + n1 : yr;
        const bool erow = elim && elim[r - 1];
        std::copy(xr, xr + n1, rowx.begin());
        const double *xx = rowx.data() + 1;
        double *yy = rowy.data() + 1;
        for (int b = 0; b < m; b++) {
          for (int k = 0; k < per; k++) {
            const size_t o = ((size_t)b * per + k) * 8;
            if (o < (size_t)n1) { __builtin_prefetch(xn + o, 0, 3); if (write_y) __builtin_prefetch(yn + o, 1, 3); }
          }
          const int g = sig2[(size_t)a * m + b];
          const double *xc = xx + b;   // column (j, b) at xc[j m]
          double *yc = yy + b;
          if (b == a) {
            for (int j = 0; j < m; j++) yc[j * sm] = 0;   // gangster: same second index
            yc[i * sm] = clip(g >= 0 ? xc[i * sm] - Dsig[(size_t)g * m + i] : xc[i * sm]);
          } else {
            if (g >= 0) { const double *cs = &Csig[g * mm + (size_t)i * m]; for (int j = 0; j < m; j++) yc[j * sm] = clip(xc[j * sm] - cs[j]); }
            else for (int j = 0; j < m; j++) yc[j * sm] = clip(xc[j * sm]);
            yc[i * sm] = 0;   // gangster: same first index
          }
        }
        rowy[0] = clip(rowx[0]);
        if (erow) std::fill(rowy.begin(), rowy.end(), 0.0);
        else if (elim) for (int c = 1; c < n1; c++) if (elim[c - 1]) rowy[c] = 0;
        if (moments) for (int b = 0; b < m; b++) {
          const int g = sig2[(size_t)a * m + b];
          if (g < 0) continue;
          const double *yc = yy + b;
          if (b == a) Gdsig[(size_t)g * m + i] += yc[i * sm];
          else { double *gs = &Gsig[g * mm + (size_t)i * m]; for (int j = 0; j < m; j++) gs[j] += yc[j * sm]; }
        }
        if (write_y) std::copy(rowy.begin(), rowy.end(), yr);
      }
  }

  void moments_from_groups()
  {
    const size_t mm = (size_t)m * m, ns = nsig();
    std::fill(Pag.begin(), Pag.end(), 0.0); std::fill(Wag.begin(), Wag.end(), 0.0);
    for (size_t g = 0; g < ns; g++) {
      const double *gs = &Gsig[g * mm], *gd = &Gdsig[g * m];
      const double *rev = &Gsig[reverse_sig[g] * mm];
      for (int s : sig_reg[g]) {
        double *p = &Pag[(size_t)s * m], *w = &Wag[s * mm];
        for (int i = 0; i < m; i++) {
          p[i] += gd[i];
          for (int j = i + 1; j < m; j++) w[(size_t)i * m + j] += 0.5 * (gs[(size_t)i * m + j] + rev[(size_t)j * m + i]);
        }
      }
    }
  }

  // the cut's value <G_t, y> - h_t on the current moments
  double value(const CPCut &c) const
  {
    if (c.s < 0) return swap_value(c);
    double v = -c.h;
    for (int q = c.t0; q < c.t1; q++) {
      const CPTerm &x = terms[q];
      v += x.c * (x.j < 0 ? Pag[(size_t)x.group * m + x.i]
                          : Wag[((size_t)x.group * m + x.i) * m + x.j]);
    }
    return v;
  }

  // one cyclic pass of half-space steps on the moments; returns max |d| ||G||
  double hpass()
  {
    const size_t mm = (size_t)m * m;
    double dmax = 0;
    for (size_t t = 0; t < cuts.size(); t++) {
      const CPCut &c = cuts[t];
      const double v = value(c);
      const double nn = std::max(0.0, nu[t] + v / c.g2), d = nn - nu[t];
      if (d == 0) continue;
      nu[t] = nn;
      if (diagnostics) dmax = std::max(dmax, fabs(d) * sqrt(c.g2));
      if (c.s < 0) { swap_step(c, d); continue; }
      for (int q = c.t0; q < c.t1; q++) {
        const CPTerm &x = terms[q];
        const double delta = d * x.c;
        active_group[x.group] = 1;
        if (x.j < 0) {
          CPs[(size_t)x.group * m + x.i] += delta;
          for (const auto &o : ovl[x.group]) Pag[(size_t)o.group * m + x.i] -= delta * o.diag;
        } else {
          const size_t ij = (size_t)x.i * m + x.j;
          CWs[x.group * mm + ij] += delta;
          for (const auto &o : ovl[x.group]) Wag[o.group * mm + ij] -= delta * o.pair;
        }
      }
    }
    return dmax;
  }

  // the output's cut residuals: max violation / ||G|| and the count above 1e-4
  void residuals()
  {
    last_viol = 0; last_nviol = 0; last_nact = 0; last_rnorm = 0;
    for (size_t t = 0; t < cuts.size(); t++) {
      const double v = value(cuts[t]);
      if (v > 1e-4) last_nviol++;
      if (v > 0) { last_viol = std::max(last_viol, v / sqrt(cuts[t].g2)); last_rnorm += v * v / cuts[t].g2; }
      if (nu[t] > 0) last_nact++;
    }
    last_rnorm = sqrt(last_rnorm);
  }

  void run(const double *X, double *Y, const unsigned char *elim, int nsweeps, bool final_moments = true)
  {
    double t0 = tcpu(), t1;
    rebuild_sums();
    write_y = nsweeps <= 0;   // only the iteration's last pstep stores Y (pstep_rows1)
    pstep(X, Y, elim, !write_y || final_moments);
    t1 = tcpu(); t_p += t1 - t0; t0 = t1; n_p++;
    for (int k = 0; k < nsweeps; k++) {
      double d = 0;
      for (int p = 0; p < passes; p++) d = hpass();
      t1 = tcpu(); t_h += t1 - t0; t0 = t1; n_h += passes;
      last_dstep = d;
      write_y = k == nsweeps - 1;
      pstep(X, Y, elim, !write_y || final_moments);
      t1 = tcpu(); t_p += t1 - t0; t0 = t1; n_p++;
    }
    write_y = true;
  }

  void project(const double *X, double *Y, double beta, const unsigned char *elim, int it) override
  {
    if (!init_mu.empty() && init_scale > 0) {
      for (size_t t = 0; t < nu.size() && t < init_mu.size(); t++) nu[t] = std::max(0.0, init_mu[t] / (init_scale * beta));
      init_mu.clear();
      beta_last = beta;
    }
    // the multipliers mu = scale beta nu stay put when beta changes
    if (beta_last > 0 && beta != beta_last) for (double &v : nu) v *= beta_last / beta;
    beta_last = beta;
    // Every intermediate P-step supplies moments for hpass. The last always
    // emits Y, but only separation and trace() consume its moments. Certificates
    // and the exported pool use nu, and the next projection rebuilds the sums.
    const bool separating = sep_every > 0 && it % sep_every == 0 &&
                            (sep_k || hyp_k || sep_pent || sep_cc3 || sep_cc5);
    run(X, Y, elim, sweeps, separating || diagnostics);
    if (diagnostics) residuals();
    if (separating) separate(Pag, Wag);
    if (swap_k > 0 && sep_every > 0 && it % sep_every == 0) separate_swaps(Y);
  }

  bool insert_cut(const Cut &t)
  {
    if (keys.count(cut_key(t))) return false;
    pool.push_back(t);
    if (add_cut((int)pool.size() - 1)) return true;
    pool.pop_back();
    return false;
  }

  // Scalable O(trials * m) coordinate-descent separator for single-region 5-point hypermetrics
  int separate_reg_pent(int kmax)
  {
    if (R == 0 || kmax <= 0 || m < 5) return 0;
    const size_t mm = (size_t)m * m;
    struct R5Cand { double v; int s, smask; std::array<int, 5> fac; };
    std::vector<R5Cand> found;
    std::vector<double> Cmat(mm);
    std::mt19937 rng(54321u + (unsigned)n_sep * 97u);
    const int trials_per_reg = std::max(40, std::min(200, 3000 / std::max(1, R)));
    for (int s = 0; s < R; s++) {
      const double *p = &Pag[(size_t)s * m], *W = &Wag[(size_t)s * mm];
      std::vector<int> act;
      for (int a = 0; a < m; a++) if (p[a] > 0.01 && p[a] < 0.99) act.push_back(a);
      if ((int)act.size() < 5) continue;
      for (int a = 0; a < m; a++) {
        Cmat[(size_t)a * m + a] = 0.0;
        for (int b = a + 1; b < m; b++) {
          double c = 4.0 * W[(size_t)a * m + b] - 2.0 * p[a] - 2.0 * p[b] + 1.0;
          Cmat[(size_t)a * m + b] = Cmat[(size_t)b * m + a] = c;
        }
      }
      std::set<std::vector<int>> seen_s;
      for (int tr = 0; tr < trials_per_reg; tr++) {
        std::array<int, 5> vs, sg;
        bool ok = true;
        for (int q = 0; q < 5; q++) {
          int tries = 0;
          while (tries++ < 25) {
            int u = act[rng() % act.size()];
            bool dup = false;
            for (int r = 0; r < q; r++) if (vs[r] == u) { dup = true; break; }
            if (!dup) { vs[q] = u; break; }
          }
          if (tries > 25) { ok = false; break; }
          sg[q] = (rng() & 1) ? 1 : -1;
        }
        if (!ok) continue;
        double cur = 0;
        for (int q = 0; q < 5; q++)
          for (int r = q + 1; r < 5; r++) cur += sg[q] * sg[r] * Cmat[(size_t)vs[q] * m + vs[r]];
        for (int pass = 0; pass < 4; pass++) {
          bool imp = false;
          for (int q = 0; q < 5; q++) {
            double contrib = 0;
            for (int r = 0; r < 5; r++) if (r != q) contrib += sg[q] * sg[r] * Cmat[(size_t)vs[q] * m + vs[r]];
            if (contrib > 1e-12) { sg[q] = -sg[q]; cur -= 2.0 * contrib; imp = true; }
          }
          for (int q = 0; q < 5; q++) {
            int bu = vs[q], bs = sg[q];
            double oldc = 0;
            for (int r = 0; r < 5; r++) if (r != q) oldc += sg[q] * sg[r] * Cmat[(size_t)vs[q] * m + vs[r]];
            double bestc = oldc;
            for (int u : act) {
              bool dup = false;
              for (int r = 0; r < 5; r++) if (r != q && vs[r] == u) { dup = true; break; }
              if (dup) continue;
              double d = 0;
              for (int r = 0; r < 5; r++) if (r != q) d += sg[r] * Cmat[(size_t)u * m + vs[r]];
              if (d < bestc - 1e-12) { bestc = d; bu = u; bs = 1; }
              if (-d < bestc - 1e-12) { bestc = -d; bu = u; bs = -1; }
            }
            if (bu != vs[q] || bs != sg[q]) { cur += bestc - oldc; vs[q] = bu; sg[q] = bs; imp = true; }
          }
          if (!imp) break;
        }
        const double viol = -0.5 - 0.25 * cur;
        if (viol > 1e-4) {
          std::array<std::pair<int, int>, 5> ord;
          for (int q = 0; q < 5; q++) ord[q] = {vs[q], sg[q]};
          std::sort(ord.begin(), ord.end());
          for (int q = 0; q < 5; q++) { vs[q] = ord[q].first; sg[q] = ord[q].second; }
          const int smask = encode_hyper5_smask(sg);
          if (seen_s.insert({smask, vs[0], vs[1], vs[2], vs[3], vs[4]}).second)
            found.push_back({viol, s, smask, vs});
        }
      }
    }
    if (found.empty()) return 0;
    const size_t want = std::min(found.size(), (size_t)kmax + cuts.size());
    std::partial_sort(found.begin(), found.begin() + want, found.end(),
                      [](const R5Cand &a, const R5Cand &b) { return a.v > b.v; });
    int added = 0;
    for (size_t q = 0; q < want && added < kmax; q++)
      if (insert_cut(pent_cut(found[q].smask, found[q].fac, found[q].s))) added++;
    return added;
  }

  // Mixed cross-cluster triangles (filtered by fractional cluster marginals so m=80 is <0.2s)
  int separate_cc_tri(int kmax)
  {
    if (K == 0 || kmax <= 0 || m < 3) return 0;
    const size_t mm = (size_t)m * m;
    // Active clusters per facility: skip nearly integral (p <= 0.002 or p >= 0.998) when m > 35
    std::vector<std::vector<int>> fcls(m);
    const double eps = (m > 35) ? 0.005 : 0.0;
    for (int a = 0; a < m; a++)
      for (int r = 0; r < K; r++) {
        const double p = Pag[(size_t)product(r, r) * m + a];
        if (eps == 0.0 || (p > eps && p < 1.0 - eps)) fcls[a].push_back(r);
      }
    struct C3 { double v; int t; std::array<int, 3> cl, f; };
    std::vector<C3> found;
    for (int a1 = 0; a1 < m; a1++) {
      if (fcls[a1].empty()) continue;
      for (int a2 = a1 + 1; a2 < m; a2++) {
        if (fcls[a2].empty()) continue;
        for (int a3 = a2 + 1; a3 < m; a3++) {
          if (fcls[a3].empty()) continue;
          for (int r1 : fcls[a1]) {
            const double p1 = Pag[(size_t)product(r1, r1) * m + a1];
            for (int r2 : fcls[a2]) {
              const double p2 = Pag[(size_t)product(r2, r2) * m + a2];
              const double m12 = Wag[product(r1, r2) * mm + (size_t)a1 * m + a2];
              for (int r3 : fcls[a3]) {
                if (r1 == r2 && r2 == r3) continue;   // mixed-only
                const double p3 = Pag[(size_t)product(r3, r3) * m + a3];
                const double m13 = Wag[product(r1, r3) * mm + (size_t)a1 * m + a3];
                const double m23 = Wag[product(r2, r3) * mm + (size_t)a2 * m + a3];
                const double v0 = m12 + m13 - m23 - p1;
                const double v1 = m12 + m23 - m13 - p2;
                const double v2 = m13 + m23 - m12 - p3;
                const double v3 = p1 + p2 + p3 - m12 - m13 - m23 - 1.0;
                if (v0 > 1e-4) found.push_back({v0, 0, {r1, r2, r3}, {a1, a2, a3}});
                if (v1 > 1e-4) found.push_back({v1, 1, {r1, r2, r3}, {a1, a2, a3}});
                if (v2 > 1e-4) found.push_back({v2, 2, {r1, r2, r3}, {a1, a2, a3}});
                if (v3 > 1e-4) found.push_back({v3, 3, {r1, r2, r3}, {a1, a2, a3}});
              }
            }
          }
        }
      }
    }
    if (found.empty()) return 0;
    const size_t want = std::min(found.size(), (size_t)kmax + cuts.size());
    std::partial_sort(found.begin(), found.begin() + want, found.end(),
                      [](const C3 &a, const C3 &b) { return a.v > b.v; });
    int added = 0;
    for (size_t q = 0; q < want && added < kmax; q++)
      {
        const auto &z = found[q];
        Cut t = tri_cut(z.t, z.f[0], z.f[1], z.f[2], cluster_region[z.cl[0]], 0);
        t.tag = 30 + z.t;
        for (int r : z.cl) t.cls.push_back(cluster_region[r]);
        if (insert_cut(t)) added++;
      }
    return added;
  }

  // Cross-cluster 5-point pentagonal/K5 hypermetrics via randomized coordinate descent on Km x Km C-matrix
  int separate_cc_pent(int kmax)
  {
    if (K == 0 || kmax <= 0 || m < 5) return 0;
    const int N = K * m;
    const size_t mm = (size_t)m * m;
    auto getM = [&](int r, int a, int s, int b) -> double {
      if (a < b) return Wag[product(r, s) * mm + (size_t)a * m + b];
      return Wag[product(s, r) * mm + (size_t)b * m + a];
    };
    std::vector<double> Cmat((size_t)N * N, 0.0);
    for (int u = 0; u < N; u++) {
      const int r = u / m, a = u % m;
      const double pr = Pag[(size_t)product(r, r) * m + a];
      for (int v = u + 1; v < N; v++) {
        const int s = v / m, b = v % m;
        if (a == b) continue;
        const double val = 4.0 * getM(r, a, s, b) - 2.0 * pr - 2.0 * Pag[(size_t)product(s, s) * m + b] + 1.0;
        Cmat[(size_t)u * N + v] = Cmat[(size_t)v * N + u] = val;
      }
    }
    std::vector<int> act;
    for (int r = 0; r < K; r++)
      for (int a = 0; a < m; a++) {
        const double p = Pag[(size_t)product(r, r) * m + a];
        if (p > 0.01 && p < 0.99) act.push_back(r * m + a);
      }
    if ((int)act.size() < 5) return 0;

    struct C5 { double v; int smask; std::array<int, 5> cl, f; };
    std::vector<C5> found;
    std::set<std::vector<int>> seen;
    std::mt19937 rng(98765u + (unsigned)n_sep * 131u);
    const int ntrials = 2500;
    for (int tr = 0; tr < ntrials; tr++) {
      std::array<int, 5> vs, sg;
      int ufac[5];
      bool ok = true;
      for (int p = 0; p < 5; p++) {
        int tries = 0;
        while (tries++ < 30) {
          int u = act[rng() % act.size()], f = u % m;
          bool dup = false;
          for (int q = 0; q < p; q++) if (ufac[q] == f) { dup = true; break; }
          if (!dup) { vs[p] = u; ufac[p] = f; break; }
        }
        if (tries > 30) { ok = false; break; }
        sg[p] = (rng() & 1) ? 1 : -1;
      }
      if (!ok) continue;
      double cur = 0;
      for (int p = 0; p < 5; p++)
        for (int q = p + 1; q < 5; q++) cur += sg[p] * sg[q] * Cmat[(size_t)vs[p] * N + vs[q]];
      for (int pass = 0; pass < 4; pass++) {
        bool imp = false;
        for (int p = 0; p < 5; p++) {
          double contrib = 0;
          for (int q = 0; q < 5; q++) if (q != p) contrib += sg[p] * sg[q] * Cmat[(size_t)vs[p] * N + vs[q]];
          if (contrib > 1e-12) { sg[p] = -sg[p]; cur -= 2.0 * contrib; imp = true; }
        }
        for (int p = 0; p < 5; p++) {
          int bu = vs[p], bs = sg[p];
          double oldc = 0;
          for (int q = 0; q < 5; q++) if (q != p) oldc += sg[p] * sg[q] * Cmat[(size_t)vs[p] * N + vs[q]];
          double bestc = oldc;
          for (int u : act) {
            int f = u % m;
            bool dup = false;
            for (int q = 0; q < 5; q++) if (q != p && (vs[q] % m) == f) { dup = true; break; }
            if (dup) continue;
            double d = 0;
            for (int q = 0; q < 5; q++) if (q != p) d += sg[q] * Cmat[(size_t)u * N + vs[q]];
            if (d < bestc - 1e-12) { bestc = d; bu = u; bs = 1; }
            if (-d < bestc - 1e-12) { bestc = -d; bu = u; bs = -1; }
          }
          if (bu != vs[p] || bs != sg[p]) { cur += bestc - oldc; vs[p] = bu; sg[p] = bs; imp = true; }
        }
        if (!imp) break;
      }
      const double viol = -0.5 - 0.25 * cur;
      if (viol > 1e-4) {
        std::array<std::pair<int, int>, 5> ord;
        for (int p = 0; p < 5; p++) ord[p] = {vs[p], sg[p]};
        std::sort(ord.begin(), ord.end(), [&](auto a, auto b) { return (a.first % m) < (b.first % m); });
        std::array<int, 5> cl, fac;
        for (int p = 0; p < 5; p++) {
          cl[p] = ord[p].first / m; fac[p] = ord[p].first % m; sg[p] = ord[p].second;
        }
        const int smask = encode_hyper5_smask(sg);
        std::vector<int> lk = {smask, cl[0], cl[1], cl[2], cl[3], cl[4], fac[0], fac[1], fac[2], fac[3], fac[4]};
        if (seen.insert(lk).second) found.push_back({viol, smask, cl, fac});
      }
    }
    if (found.empty()) return 0;
    std::sort(found.begin(), found.end(), [](const C5 &a, const C5 &b) { return a.v > b.v; });
    int added = 0;
    for (const auto &c : found) {
      if (added >= kmax) break;
      Cut t = pent_cut(c.smask, c.f, cluster_region[c.cl[0]]);
      t.tag = 40 + c.smask;
      for (int r : c.cl) t.cls.push_back(cluster_region[r]);
      if (insert_cut(t)) added++;
    }
    return added;
  }

  // The rows of four or more members (cut.hyper = K:S[:T]), on the same moments: per region, the
  // elements with 0.02 < p < 0.98 (the others change b.p by nearly an integer and the variance
  // by nearly nothing, and on an iterate, whose Cov is not exactly PSD, only collect noise),
  // Cov_ij = W_ij - p_i p_j, and E (b.z - k)(b.z - k - 1) = b'Cov b - f (1 - f) at k = floor(b.p),
  // f = b.p - k. hyp_starts (T) greedy descents per region from a random signed set of 3 to 6
  // members, by single changes of b_i among -1, 0, +1 within hyp_max members. Kept: 4 to
  // hyp_max members, nontrivial k, the halved row violated by more than 1e-4 (the triangles'
  // threshold); the hyp_k most violated ones not in the pool are appended with nu = 0.
  // Reproducible: one std::mt19937 per (separation, region), seeded with
  // 12345 + 7919 n_sep + s and read only through % (no distribution object, no global state),
  // and ties in the ranking broken by the row itself: the rows are a function of the moments.
  int hyp_k = 0, hyp_max = 6, hyp_starts = 40;
  int hyp_rows = 0, last_hyp_found = 0, last_hyp_added = 0;
  double last_hyp_maxv = 0;
  void separate_hyper(const std::vector<double> &Pm, const std::vector<double> &Wm)
  {
    const size_t mm = (size_t)m * m;
    std::vector<std::pair<double, std::vector<int>>> found;   // (E, the row's key)
    std::vector<int> amb, b;
    std::vector<double> C, Cb, pa;
    for (int s = 0; s < R; s++) {
      const double *p = &Pm[(size_t)s * m], *W = &Wm[s * mm];
      amb.clear();
      for (int i = 0; i < m; i++) if (p[i] > 0.02 && p[i] < 0.98) amb.push_back(i);
      const int na = (int)amb.size();
      if (na < 4) continue;
      C.assign((size_t)na * na, 0.0); pa.resize(na);
      for (int x = 0; x < na; x++) {
        const int i = amb[x];
        pa[x] = p[i];
        C[(size_t)x * na + x] = p[i] - p[i] * p[i];
        for (int y = x + 1; y < na; y++)
          C[(size_t)x * na + y] = C[(size_t)y * na + x] = W[(size_t)i * m + amb[y]] - p[i] * p[amb[y]];   // amb ascends: i < j
      }
      auto val = [](double bq, double sum) { const double f = sum - floor(sum); return bq - f * (1 - f); };
      std::mt19937 rng(12345u + 7919u * (unsigned)n_sep + (unsigned)s);
      b.resize(na); Cb.resize(na);
      for (int st = 0; st < hyp_starts; st++) {
        std::fill(b.begin(), b.end(), 0);
        const int sz = std::min(hyp_max, 3 + (int)(rng() % 4));
        for (int t = 0; t < sz; t++) {
          const int sign = (rng() & 1) ? 1 : -1;   // drawn before the member, in every compiler
          b[rng() % (unsigned)na] = sign;
        }
        double cur, sum;
        int nz;
        for (;;) {
          double bq = 0;
          sum = 0; nz = 0;
          for (int x = 0; x < na; x++) {
            double v = 0;
            for (int y = 0; y < na; y++) if (b[y]) v += C[(size_t)x * na + y] * b[y];
            Cb[x] = v; bq += b[x] * v; sum += b[x] * pa[x]; nz += b[x] != 0;
          }
          cur = val(bq, sum);
          double best = cur - 1e-12;
          int bi = -1, bd = 0;
          for (int x = 0; x < na; x++)
            for (int d = -1; d <= 1; d += 2) {
              if (abs(b[x] + d) > 1 || (!b[x] && nz >= hyp_max)) continue;
              const double q = val(bq + 2 * d * Cb[x] + C[(size_t)x * na + x], sum + d * pa[x]);
              if (q < best) { best = q; bi = x; bd = d; }
            }
          if (bi < 0) break;
          b[bi] += bd;
        }
        if (nz < 4 || nz > hyp_max || !(cur < -2e-4)) continue;
        Cut t;
        t.s = s; t.k = (int)floor(sum); t.mu = 0;
        for (int x = 0; x < na; x++) if (b[x]) { t.mem.push_back(amb[x]); t.sgn.push_back((signed char)b[x]); }
        if (!canonical(t)) continue;
        found.push_back({cur, cut_key(t)});
      }
    }
    std::sort(found.begin(), found.end());
    found.erase(std::unique(found.begin(), found.end()), found.end());
    int added = 0;
    for (const auto &f : found) {
      if (added >= hyp_k) break;
      if (keys.count(f.second)) continue;
      const size_t n = (f.second.size() - 2) / 2;
      Cut t;
      t.s = f.second[0]; t.k = f.second[1]; t.mu = 0;
      t.mem.assign(f.second.begin() + 2, f.second.begin() + 2 + n);
      for (size_t x = 0; x < n; x++) t.sgn.push_back((signed char)f.second[2 + n + x]);
      pool.push_back(t);
      if (add_cut((int)pool.size() - 1)) added++;
      else pool.pop_back();
    }
    hyp_rows += added; last_hyp_added = added; last_hyp_found = (int)found.size();
    last_hyp_maxv = found.empty() ? 0.0 : -0.5 * found[0].first;
  }

  // separation on the moments (Pm, Wm) of a Y-step's output: the regional triangles
  // (types 0-3 on i < j < k of every region, violation above 1e-4, ranked by violation),
  // the sep_k most violated ones not in the pool appended with nu = 0; then, with
  // cut.hyper, the rows of more members (separate_hyper)
  void separate(const std::vector<double> &Pm, const std::vector<double> &Wm)
  {
    const double t0 = tcpu();
    const size_t mm = (size_t)m * m;
    std::vector<std::pair<double, Tri>> found;
    std::vector<double> p(m), W(mm);
    double vmax = 0;
    for (int s = 0; s < R; s++) {
      std::copy(Pm.begin() + (size_t)s * m, Pm.begin() + (size_t)(s + 1) * m, p.begin());
      std::copy(Wm.begin() + s * mm, Wm.begin() + (s + 1) * mm, W.begin());
      for (int i = 0; i < m; i++)
        for (int j = i + 1; j < m; j++)
          for (int k = j + 1; k < m; k++)
            for (int type = 0; type < 4; type++) {
              const Tri t = {type, i, j, k, s};
              const double v = rviolation(t, p, W, m);
              vmax = std::max(vmax, v);
              if (v > 1e-4) found.push_back({v, t});
            }
    }
    // only the sep_k most violated candidates not already in the pool are
    // taken below, so the first sep_k + |pool| in violation order suffice: a
    // partial sort of up to ~1M candidates instead of a full one
    const size_t want = std::min(found.size(), std::max<size_t>(1, (size_t)sep_k + cuts.size()));
    std::partial_sort(found.begin(), found.begin() + want, found.end(),
                      [](const std::pair<double, Tri> &u, const std::pair<double, Tri> &w) { return u.first > w.first; });
    int added = 0;
    for (size_t q = 0; q < want; q++) {
      const Tri &f = found[q].second;
      if (added >= sep_k) break;
      const Cut t = tri_cut(f.type, f.a, f.b, f.c, f.s, 0.0);
      if (insert_cut(t)) added++;
    }
    added += separate_reg_pent(sep_pent);
    added += separate_cc_tri(sep_cc3);
    added += separate_cc_pent(sep_cc5);
    if (hyp_k > 0 && hyp_max >= 4) separate_hyper(Pm, Wm);
    n_sep++; n_added += added; last_added = added; last_found = (int)found.size(); last_maxv = vmax;
    t_sep += tcpu() - t0;
  }

  // the dense cut term at mu = f nu (long double sums, one rounding per entry)
  // into L (added), its magnitudes and h'mu rounded up
  bool dense_term(long double f, const std::vector<double> &nuv, double *L, double &abs_add, double &hsum) const
  {
    const size_t mm = (size_t)m * m;
    std::vector<long double> &cp = dt_cp, &cw = dt_cw;
    cp.assign((size_t)groups * m, 0.0L); cw.assign(groups * mm, 0.0L);
    long double hs = 0, hab = 0, ab = 0;
    bool any = false;
    if (!swaps.empty()) { dt_S.resize(tq.size()); dt_on.assign(tq.size(), 0); }
    for (size_t t = 0; t < cuts.size(); t++) {
      if (!(nuv[t] > 0)) continue;
      any = true;
      const CPCut &c = cuts[t];
      const long double mu = f * (long double)nuv[t];
      if (c.s < 0) {
        const SwapCut &w = swaps[c.src];
        const int k = trow[w.q];
        if (!dt_on[k]) { dt_S[k].assign(n1, 0.0L); dt_on[k] = 1; }
        for (int x = 0; x < n1; x++) dt_S[k][x] += mu * w.g[x];
      }
      for (int q = c.t0; q < c.t1; q++) {
        const CPTerm &x = terms[q];
        if (x.j < 0) cp[(size_t)x.group * m + x.i] += mu * x.c;
        else cw[x.group * mm + (size_t)x.i * m + x.j] += mu * x.c;
      }
      hs += mu * c.h; hab += fabsl(mu * c.h); ab += fabsl(mu) * c.absrow;
    }
    abs_add = (double)ab * (1 + 1e-12);
    hsum = (double)hs;
    hsum = nextafter(hsum + 4.0 * (DBL_EPSILON / 2) * (double)hab + DBL_TRUE_MIN, HUGE_VAL);
    if (!any) { hsum = 0; abs_add = 0; return false; }
    // per sigma: 1/2 sum of the regions' W coefficients (symmetric), sum of the p ones
    const size_t ns = nsig();
    std::vector<long double> &cs = dt_cs, &ds = dt_ds;
    cs.resize(mm); ds.resize(m);
    std::vector<std::vector<double>> &C = dt_C, &D = dt_D;
    C.resize(ns); D.resize(ns);
    for (auto &row : C) row.assign(mm, 0.0);
    for (size_t g = 0; g < ns; g++) {
      std::fill(cs.begin(), cs.end(), 0.0L); std::fill(ds.begin(), ds.end(), 0.0L);
      for (int s : sig_reg[g])
        for (int i = 0; i < m; i++) {
          ds[i] += cp[(size_t)s * m + i];
          for (int j = i + 1; j < m; j++) cs[(size_t)i * m + j] += 0.5L * cw[s * mm + (size_t)i * m + j];
        }
      D[g].assign(m, 0.0);
      for (int i = 0; i < m; i++) {
        D[g][i] = (double)ds[i];
        for (int j = i + 1; j < m; j++) C[g][(size_t)i * m + j] = C[reverse_sig[g]][(size_t)j * m + i] = (double)cs[(size_t)i * m + j];
      }
    }
    if (side == 1) {
      // row 1 + i m + a, column 1 + j m + b (pstep_rows1): the same entries, one addition each
      const size_t sm = (size_t)m;
      for (int i = 0; i < m; i++)
        for (int a = 0; a < m; a++) {
          double *lr = L + (1 + (size_t)i * m + a) * n1;
          for (int b = 0; b < m; b++) {
            const int g = sig2[(size_t)a * m + b];
            if (g < 0) continue;
            double *lc = lr + 1 + b;   // column (j, b) at lc[j m]
            if (b == a) lc[i * sm] += D[g][i];
            else { const double *cg = &C[g][(size_t)i * m]; for (int j = 0; j < m; j++) if (j != i) lc[j * sm] += cg[j]; }
          }
        }
      if (!swaps.empty()) swap_term(L);
      return true;
    }
    for (int a = 0; a < m; a++)
      for (int i = 0; i < m; i++) {
        double *lr = L + (1 + (size_t)a * m + i) * n1;
        for (int b = 0; b < m; b++) {
          const int g = sig2[(size_t)a * m + b];
          if (g < 0) continue;
          double *lb = lr + 1 + (size_t)b * m;
          if (b == a) lb[i] += D[g][i];
          else { const double *cg = &C[g][(size_t)i * m]; for (int j = 0; j < m; j++) if (j != i) lb[j] += cg[j]; }
        }
      }
    if (!swaps.empty()) swap_term(L);
    return true;
  }

  bool cert_term(double scale, double beta, double *Ladd, double &abs_add, double &hsum) override
  {
    return dense_term((long double)scale * (long double)beta, nu, Ladd, abs_add, hsum);
  }

  // DNN_CP_LAZYCERT: a check's multipliers, for its certificate at the exit (the cuts
  // separated since enter at zero)
  std::vector<double> snap_nu[2];
  long double snap_f[2] = {0, 0};
  bool snapped[2] = {false, false};
  void snapshot(int slot, double scale, double beta) override
  {
    if (slot < 0 || slot > 1) return;
    snap_nu[slot] = nu; snap_f[slot] = (long double)scale * (long double)beta; snapped[slot] = true;
  }
  int cert_term_at(int slot, double *Ladd, double &abs_add, double &hsum) override
  {
    if (slot < 0 || slot > 1 || !snapped[slot]) return -1;
    std::vector<double> &v = ct_nu;
    v = snap_nu[slot];
    v.resize(cuts.size(), 0.0);
    return dense_term(snap_f[slot], v, Ladd, abs_add, hsum) ? 1 : 0;
  }

  // DNNParams::cp_extrap: the checkpoint and the guard copy of nu (in units of mu / scale =
  // beta nu, so that a change of beta in between does not matter; cuts separated since count
  // from zero)
  std::vector<double> ex_ck, ex_sg;
  bool ex_ck_set = false, ex_sg_set = false;
  void extrap(int op, double gamma) override
  {
    const double b = beta_last > 0 ? beta_last : 1.0;
    if (op == 0) { ex_ck.resize(nu.size()); for (size_t t = 0; t < nu.size(); t++) ex_ck[t] = b * nu[t]; ex_ck_set = true; }
    else if (op == 1) {
      ex_sg.resize(nu.size()); for (size_t t = 0; t < nu.size(); t++) ex_sg[t] = b * nu[t];
      ex_sg_set = true;
      if (!ex_ck_set) return;
      for (size_t t = 0; t < nu.size(); t++) {
        const double c = t < ex_ck.size() ? ex_ck[t] : 0.0, v = b * nu[t];
        nu[t] = std::max(0.0, v + gamma * (v - c)) / b;
      }
      rebuild_sums();
    } else if (op == 2 && ex_sg_set) {
      for (size_t t = 0; t < nu.size(); t++) nu[t] = (t < ex_sg.size() ? ex_sg[t] : 0.0) / b;
      rebuild_sums();
    }
  }

  bool stop(int it, double best) override
  {
    const bool stopping = (stall_window > 0 || !giveup.empty() || ho_w > 0) && std::isfinite(stall_cutoff);
    if (!trace_hist && !stopping) return false;
    const double b = std::max(best, stall_first);
    best_hist.push_back({it, b});
    if (!stopping) return false;
    // cut.giveup: from iteration T a gap still above G will not close
    for (const auto &tg : giveup)
      if (it >= tg.first && stall_cutoff - b > tg.second) { gaveup = true; stalled = true; return true; }
    if (ho_w > 0) {
      // cut.handover: finishing the phase at its present rate against handing over to the children
      // not before 200, nor before the running best has been moving for W iterations: a phase at a
      // new penalty starts flat (30 to 200 iterations from an inherited pool); one that has not moved
      // by 400 is handed over
      if (ho_t0 < 0 && b > stall_first) ho_t0 = it;
      if (it < std::max(ho_w, 200)) return false;
      if (ho_t0 < 0) { if (it >= 400) { stalled = true; return true; } return false; }
      if (it < ho_t0 + ho_w) return false;
      double b0 = stall_first;
      for (const auto &h : best_hist) { if (h.first > it - ho_w) break; b0 = h.second; }
      const double gap = stall_cutoff - b, rate = std::max(0.0, b - b0) / ho_w, g = gap / ho_unit;
      // (i) finishing costs more than handing over, and (ii, KAPPA > 0) an iteration no longer saves
      // KAPPA iterations of the children: rate x dC/dgap < KAPPA
      const double C = ho_kids * (ho_n0 + ho_a * g + ho_b * pow(std::max(g, 0.0), ho_p));
      const double dC = ho_kids * (ho_a + ho_b * ho_p * pow(std::max(g, 0.0), ho_p - 1)) / ho_unit;
      if (ho_phi * gap > rate * C && (ho_kappa <= 0 || rate * dC < ho_kappa)) { stalled = true; return true; }
      return false;
    }
    if (stall_window <= 0 || it < stall_window) return false;
    double b0 = stall_first;   // the running best at it - W (first_lb before the first check)
    for (const auto &h : best_hist) { if (h.first > it - stall_window) break; b0 = h.second; }
    if (stall_cutoff - b > stall_factor * std::max(0.0, b - b0)) { stalled = true; return true; }
    return false;
  }

  std::string trace() const override
  {
    char buf[512];
    double sn = 0; for (double v : nu) sn += v;
    snprintf(buf, sizeof buf, "cuts %zu active %d sum_nu %.6g viol %d (max %.3e/||G||, rnorm %.3e) dstep %.3e",
             cuts.size(), last_nact, sn, last_nviol, last_viol, last_rnorm, last_dstep);
    std::string s = buf;
    snprintf(buf, sizeof buf, " | ms pstep %.2f (%d) hpass %.2f (%d)",
             n_p ? 1e3 * t_p / n_p : 0.0, n_p, n_h ? 1e3 * t_h / n_h : 0.0, n_h);
    s += buf;
    if (sep_every > 0) {
      snprintf(buf, sizeof buf, " | pool %zu sep %d (last: violated %d max %.4f added %d; total added %d) sep %.1f s",
               cuts.size(), n_sep, last_found, last_maxv, last_added, n_added, t_sep);
      s += buf;
      if (hyp_k > 0) {
        snprintf(buf, sizeof buf, " | hyper rows %d (last: found %d max %.4f added %d)", hyp_rows, last_hyp_found,
                 last_hyp_maxv, last_hyp_added);
        s += buf;
      }
    }
    if (!swaps.empty() || swap_k > 0) {
      int act = 0;
      for (size_t t = 0; t < cuts.size(); t++) act += cuts[t].s < 0 && nu[t] > 0;
      snprintf(buf, sizeof buf, " | swap rows %zu active %d on %zu lifted rows (last: violated %d max %.3e/||G|| added %d)",
               swaps.size(), act, tq.size(), last_swap_found, last_swap_eff, last_swap_added);
      s += buf;
    }
    return s;
  }
};

}  // namespace

std::string dnn_pool_encode(const DNNPool &p)
{
  if (p.cuts.empty()) return "-";
  std::string s = "P1/" + std::to_string(p.side) + "/" + std::to_string(p.regions.size()) + "/";
  char buf[64];
  for (const auto &r : p.regions) {
    for (size_t k = 0; k < r.size(); k++) { if (k) s += ','; s += std::to_string(r[k]); }
    s += ';';
  }
  s += "/" + std::to_string(p.cuts.size()) + "/";
  for (const DNNPoolCut &c : p.cuts) {
    snprintf(buf, sizeof buf, "%.17g", c.mu);
    s += std::to_string(c.type) + "," + std::to_string(c.region) + "," + std::to_string(c.b) + "," + buf;
    for (int x : c.mem) s += "," + std::to_string(x);
    s += ';';
  }
  return s;
}

bool dnn_pool_decode(const std::string &s, DNNPool &p)
{
  p = DNNPool();
  if (s.empty() || s == "-") return true;
  auto split = [](const std::string &t, char d) {
    std::vector<std::string> v; size_t a = 0;
    while (a <= t.size()) { size_t b = t.find(d, a); if (b == std::string::npos) b = t.size(); v.push_back(t.substr(a, b - a)); a = b + 1; }
    return v; };
  const std::vector<std::string> f = split(s, '/');
  // P1 / side / regions / r0;r1;... / cuts / c0;c1;...
  if (f.size() != 6 || f[0] != "P1") return false;
  char *e;
  p.side = (int)strtol(f[1].c_str(), &e, 10);
  const long nr = strtol(f[2].c_str(), &e, 10), nc = strtol(f[4].c_str(), &e, 10);
  if ((p.side != 0 && p.side != 1) || nr < 0 || nc < 0) return false;
  std::vector<std::string> rs = split(f[3], ';'), cs = split(f[5], ';');
  if ((long)rs.size() != nr + 1 || (long)cs.size() != nc + 1) return false;
  for (long k = 0; k < nr; k++) {
    std::vector<int> r;
    for (const std::string &x : split(rs[k], ',')) { if (x.empty()) return false; r.push_back(atoi(x.c_str())); }
    p.regions.push_back(r);
  }
  for (long k = 0; k < nc; k++) {
    std::vector<std::string> t = split(cs[k], ',');
    if (t.size() < 4) return false;
    DNNPoolCut c;
    c.type = atoi(t[0].c_str()); c.region = atoi(t[1].c_str()); c.b = atoi(t[2].c_str());
    c.mu = strtod(t[3].c_str(), &e);
    if (!std::isfinite(c.mu) || c.mu < 0) return false;
    if (c.type != DNN_POOL_SWAP && (c.region < 0 || c.region >= nr)) return false;   // an interchange row has no region
    for (size_t x = 4; x < t.size(); x++) c.mem.push_back(atoi(t[x].c_str()));
    p.cuts.push_back(c);
  }
  return true;
}

DNNResult dnn_pool_bound(MAT *A, MAT *B, MAT *C, double shift, double cutoff,
                         const DNNParams &par, const std::vector<int> &free_orig, int n_orig,
                         const DNNCutParams &cp, const DNNWarm *start, DNNWarm *save,
                         int *kept, int *dropped, int *kept_rows, int *kept_swaps)
{
  const int m = A->m, n1 = m * m + 1;
  const Lift lift = {m, cp.side};
  std::vector<Region> regions;
  std::vector<Cut> cuts;
  int nd = 0, nk = 0, ns = 0;
  // cut.swap: the pool's interchange rows, rebuilt in this node's indices (dropped without cp.swap)
  SwapNode snode;
  std::vector<SwapPrice> swaps;
  if (cp.pool_in && cp.other_orig) {
    nk = remap_pool(*cp.pool_in, free_orig, n_orig, cp, regions, cuts, nd);
    ns = remap_swaps(*cp.pool_in, snode.init(cp.swap, m) ? &snode : NULL, swaps, nd);
    nk += ns;
  }
  if (kept) *kept = nk;
  if (dropped) *dropped = nd;
  if (kept_swaps) *kept_swaps = ns;
  if (kept_rows) { *kept_rows = 0; for (const Cut &c : cuts) *kept_rows += c.mem.size() > 3; }
  std::vector<double> L;
  DNNParams p = par;
  FrozenRC frozen;
  p.frozen_rc = nullptr;
  double abs_add = 0, hsum = 0;
  if (nk > 0) {
    L.assign((size_t)n1 * n1, 0.0);
    assemble(cuts, regions, lift, n1, L, abs_add, hsum);
    if (cp.pool_check > 0) {
      const double w = check_term(L, hsum, m, cp.pool_check, 54321u);
      if (w > 1e-7 * (1 + fabs(hsum))) {
        fprintf(stderr, "dnn_pool_bound: the pool term is positive (%g) at a permutation\n", w); abort(); }
    }
    // after the check: an interchange row's term can be positive at a permutation (an optimality cut)
    double swap_abs = 0;
    if (!swaps.empty()) {
      if (cp.pool_check > 0)
        for (const SwapPrice &x : swaps)
          if (check_swap_row(snode, x.id, cp.pool_check, 97531u) > 1e-9) {
            fprintf(stderr, "dnn_pool_bound: an interchange row is not its exchange's cost difference\n"); abort(); }
      swap_abs = assemble_swaps(swaps, snode, L, abs_add, hsum);
    }
    p.L_add = L.data();
    p.L_add_abs = abs_add;
    if (cp.rc_frozen_nodes > 0 && start && p.warm_primal && p.time_limit <= 0) {
      // For a permutation each triangle contributes at most three
      // diagonals, three symmetric pairs (two halves each), and one
      // constant. Each entry is a sum of at most k terms. Bound the
      // assembly error by 7 gamma_(k+2) sum(mu), rounded up generously.
      // A row of more members weighs cut_weight in place of a triangle's 7.
      // An interchange row puts one product mu g (two halves off the diagonal) on each entry, and a
      // permutation picks entries of at most sum |g| in magnitude: its part of the same bound
      // is gamma_(k+2) sum(mu sum |g|), k now counting the rows too.
      long double sum = 0;
      for (const Cut &c : cuts) sum += c.mu * std::max(1.0L, (long double)cut_weight(c) / 7);
      const double err = 16 * DBL_EPSILON * (cuts.size() + swaps.size() + 2.0) * (sum + swap_abs);
      if (std::isfinite(err) && std::isfinite(hsum)) {
        frozen = {cp.rc_frozen_nodes, shift, hsum, err};
        p.frozen_rc = &frozen;
      }
    }
  }
  DNNResult r = dnn_bound(A, B, C, shift - hsum, cutoff, p, start, save);
  if (cp.pool_out && cp.other_orig) {
    export_pool(cuts, regions, free_orig, *cp.other_orig, cp.side, *cp.pool_out);
    export_swaps(swaps, *cp.pool_out);
  }
  return r;
}

// max(1, max |L|) of the lifted objective as dnn_bound forms it, without L_add:
// the scale of a CP solve, for nu = mu / (scale beta)
static double cp_lifted_scale(const MAT *A, const MAT *B, const MAT *C, int m)
{
  double mx = 0;
  for (int i = 0; i < m; i++)
    for (int j = 0; j < m; j++) {
      mx = std::max(mx, fabs(0.5 * C->me[i][j]));
      for (int k = 0; k < m; k++)
        for (int l = 0; l < m; l++)
          mx = std::max(mx, fabs(0.5 * (A->me[i][k] * B->me[j][l] + A->me[k][i] * B->me[l][j])));
    }
  return std::max(1.0, mx);
}

DNNCutResult dnn_cut_cp(MAT *A, MAT *B, MAT *C, double shift, double cutoff,
                        const DNNParams &base, const std::vector<int> &free_orig,
                        int n_orig, const DNNCutParams &cp, DNNWarm *warm,
                        double first_lb, double first_primal)
{
  if (cp.pool_out && !cp.other_orig)
    fprintf(stderr, "%s: a pool was asked for without the other side's indices (other_orig); none is exported\n",
            "dnn_cut_cp");
  const int m = A->m, n1 = m * m + 1;
  const size_t nn = (size_t)n1 * n1, mm = (size_t)m * m;
  DNNCutResult out;
  out.first_lb = first_lb; out.best_lb = first_lb; out.status = -1;
  out.rounds = 0; out.iterations = 0; out.cpu = 0; out.active = 0; out.stalled = 0; out.gaveup = 0;
  out.nregions = 0; out.hyp_rows = out.hyp_active = -1;
  // the phase starts from the first solve's state (dnn_bound always saves it)
  if ((cp.side != 0 && cp.side != 1) || !warm || warm->m != m || warm->Y.size() != nn || warm->Z.size() != nn ||
      !(warm->scale > 0)) {
    fprintf(stderr, "dnn_cut_cp: no state of the first solve to start from (or cut.side %d not 0 or 1)\n", cp.side);
    out.status = DNN_ERROR;
    return out;
  }
  const double t0 = CutProjector::tcpu();
  const Lift lift = {m, cp.side};
  std::vector<Region> regions = cut_regions(cp, free_orig, n_orig, m);
  out.nregions = (int)regions.size();
  std::vector<std::vector<int>> clusters;
  if (cp.cc_tri || cp.cc_pent) clusters = resolve_clusters(cp, A, B, free_orig, n_orig);
  if (regions.empty() && clusters.empty()) return out;
  std::vector<Cut> cuts;
  // the inherited pool at its multipliers, then round 0's separation on the first solve's Y
  const bool inherited = cp.pool_in && !cp.pool_in->cuts.empty() && cp.other_orig;
  if (inherited) {
    int dropped = 0;
    remap_pool(*cp.pool_in, free_orig, n_orig, cp, regions, cuts, dropped);
  }
  out.nregions = (int)regions.size();
  // The pool uses region IDs on both axes. Cluster-only regions supply
  // moments for mixed separation, without expanding the regional scan.
  std::vector<int> cluster_region;
  for (const auto &loc : clusters) {
    size_t i = 0;
    while (i < regions.size() && regions[i].loc != loc) i++;
    if (i == regions.size()) regions.push_back({"cluster" + std::to_string(i), loc});
    cluster_region.push_back((int)i);
  }
  CutProjector pj(m, regions, out.nregions, cluster_region, cuts, cp.side);
  pj.sep_pent = cp.reg_pent; pj.sep_cc3 = cp.cc_tri; pj.sep_cc5 = cp.cc_pent;
  pj.sweeps = std::max(1, cp.cp_sweeps); pj.passes = std::max(1, cp.cp_passes);
  pj.hyp_k = std::max(0, cp.hyp_k); pj.hyp_max = cp.hyp_max; pj.hyp_starts = cp.hyp_starts;
  // cut.swap: the inherited interchange rows at their multipliers; separation below and in the solve
  SwapNode snode;
  const bool swapping = snode.init(cp.swap, m);
  if (swapping) {
    pj.swap_setup(snode, std::max(0, cp.swap_k), cp.swap_eff);
    if (inherited) {
      std::vector<SwapPrice> rows;
      int dropped = 0;
      remap_swaps(*cp.pool_in, &snode, rows, dropped);
      for (const SwapPrice &x : rows) pj.add_swap(x.id, x.mu);
    }
  }
  {
    std::vector<std::vector<double>> P, WW;
    aggregate_all(regions, warm->Y, lift, n1, P, WW);
    for (int s = 0; s < pj.R; s++) {
      std::copy(P[s].begin(), P[s].end(), pj.Pag.begin() + (size_t)s * m);
      std::copy(WW[s].begin(), WW[s].end(), pj.Wag.begin() + s * mm);
    }
    for (int r = 0; r < pj.K; r++) for (int s = 0; s < pj.K; s++) {
      const int g = pj.product(r, s);
      if (r == s) {
        const int id = cluster_region[r];
        std::copy(P[id].begin(), P[id].end(), pj.Pag.begin() + (size_t)g * m);
        std::copy(WW[id].begin(), WW[id].end(), pj.Wag.begin() + g * mm);
      } else {
        for (int a : clusters[r]) for (int b : clusters[s])
          for (int i = 0; i < m; i++) for (int j = i+1; j < m; j++)
            pj.Wag[g * mm + (size_t)i * m + j] += warm->Y[lift(a,i) * n1 + lift(b,j)];
      }
    }
    pj.sep_k = std::max(0, cp.kcuts);
    if (pj.sep_k || pj.hyp_k || pj.sep_pent || pj.sep_cc3 || pj.sep_cc5) pj.separate(pj.Pag, pj.Wag);
    if (swapping) pj.separate_swaps(warm->Y.data());
  }
  if (pj.cuts.empty()) {
    // no cut at all: no solve, status -1, no pool
    if (cp.pool_out && cp.other_orig) *cp.pool_out = DNNPool();
    out.cpu = CutProjector::tcpu() - t0;
    return out;
  }
  if (inherited) {
    // nu from the inherited multipliers (the separated cuts start at zero)
    pj.init_scale = cp_lifted_scale(A, B, C, m);
    pj.init_mu.assign(pj.cuts.size(), 0.0);
    for (size_t t = 0; t < pj.cuts.size(); t++) pj.init_mu[t] = std::max(0.0, pj.mu0(t));
  }
  pj.sep_every = std::max(0, cp.cp_every); pj.sep_k = std::max(0, cp.cp_k);
  pj.stall_window = cp.stall_rounds > 0 ? cp.stall_rounds * cp.iters : 0;
  pj.trace_hist = cp.trace_hist;
  pj.stall_factor = cp.stall_factor; pj.stall_cutoff = cutoff; pj.stall_first = first_lb;
  pj.giveup = cp.giveup;
  pj.ho_w = cp.ho_w; pj.ho_n0 = cp.ho_n0; pj.ho_a = cp.ho_a; pj.ho_b = cp.ho_b; pj.ho_phi = cp.ho_phi;
  pj.ho_p = cp.ho_p; pj.ho_kappa = cp.ho_kappa;
  pj.ho_kids = m; pj.ho_unit = 0.001 * std::max(1.0, fabs(cutoff));
  DNNParams par = base;
  pj.diagnostics = par.verbose;
  par.ycuts = &pj;
  par.L_add = NULL; par.L_add_abs = 0;
  par.max_iter = cp.cp_iters > 0 ? cp.cp_iters : std::max(1, cp.rounds * cp.iters + std::max(0, cp.freeze_iters));
  par.hopeless_after = 0; par.hopeless_gap_ratio = 0;   // the phase never gives up on the bound's own rule
  par.warm_primal = cp.warm_primal;
  par.warm_basis = cp.warm_basis;
  par.save_basis = 0;
  if (cuts.empty() || !cp.warm_primal) par.rc_probe_nodes = 0;  // no inherited cuts or no warm Y
  par.cut_round = 1;   // dnn.beta_sched's wc
  // cut.cp_wc_gap: a phase that starts within this of the cutoff keeps the children's factor w
  // (not wc): the change of penalty costs the first 30-150 iterations, which is most of
  // a near miss's phase (bound_lab/cpfast)
  if (cp.cp_wc_gap > 0 && std::isfinite(cutoff) && cutoff - first_lb < cp.cp_wc_gap) par.cut_round = 2;
  // cut.cp_wc_deficit: wc only where the first solve's primal objective is at least this
  // fraction of |cutoff| below its certified bound. That deficit is 0.5-1.4% at unpooled far
  // misses, where a higher penalty shortens the phase 2.4-4.6x, and within +-0.2% of zero at
  // pooled children and on the path to the best known solution, where it gains nothing or loses
  if (cp.cp_wc_deficit > 0 && std::isfinite(cutoff) && std::isfinite(first_lb) && std::isfinite(first_primal) &&
      first_lb - first_primal < cp.cp_wc_deficit * std::max(1.0, fabs(cutoff))) par.cut_round = 2;
  if (cp.verbose)
    printf("cp phase start: shortfall %.1f, first-solve deficit (lb - primal) %.1f: penalty factor %s\n", cutoff - first_lb,
           first_lb - first_primal, par.cut_round == 2 ? "w (kept)" : "wc if set");
  par.cp_extrap = cp.cp_extrap; par.cp_extrap_gamma = cp.cp_extrap_gamma;
  par.cp_extrap_guard = cp.cp_extrap_guard; par.cp_extrap_mode = cp.cp_extrap_mode;
  // dnn_bound reads the initial state before replacing it.
  DNNResult res = dnn_bound(A, B, C, shift, cutoff, par, warm, warm);
  if (res.status == DNN_ERROR && res.iterations == 0) {   // a setting the CP solve refuses (dnn_bound)
    fprintf(stderr, "dnn_cut_cp: dnn_bound refused the CP solve\n");
    out.status = DNN_ERROR;
    out.cpu = CutProjector::tcpu() - t0;
    return out;
  }
  out.iterations = res.iterations;
  out.probes = res.probes;
  out.rounds = pj.n_sep;
  out.best_lb = std::max(first_lb, res.lb);
  out.stalled = pj.stalled ? 1 : 0;
  out.gaveup = pj.gaveup ? 1 : 0;
  out.status = out.best_lb > cutoff ? DNN_FATHOMED : res.status;
  out.hist = pj.best_hist;
  for (double v : pj.nu) out.active += v > 0;
  if (pj.hyp_k > 0) {
    out.hyp_rows = out.hyp_active = 0;
    for (size_t t = 0; t < pj.cuts.size(); t++)
      if (pj.cuts[t].s >= 0 && pj.pool[pj.cuts[t].src].mem.size() > 3) { out.hyp_rows++; out.hyp_active += pj.nu[t] > 0; }
  }
  out.swaps = (int)pj.swaps.size();
  for (size_t t = 0; t < pj.cuts.size(); t++) out.swap_active += pj.cuts[t].s < 0 && pj.nu[t] > 0;
  if (cp.pool_out && cp.other_orig && out.status != DNN_FATHOMED) {
    // the children's pool: the cuts with nu > 0 at the final mu_D = scale beta nu, handed
    // on with the final state; a phase that did not inherit hands on a pool only when
    // its solve beat the uncut bound
    *cp.pool_out = DNNPool();
    if ((inherited || res.lb > first_lb) && warm->scale > 0) {
      const long double f = (long double)warm->scale * (long double)pj.beta_last;
      std::vector<Cut> ex;
      for (size_t t = 0; t < pj.cuts.size(); t++) {
        if (pj.cuts[t].s < 0) continue;   // an interchange row: below
        Cut c = pj.pool[pj.cuts[t].src];
        c.mu = (double)(f * (long double)pj.nu[t]);
        if (c.mu > 0) ex.push_back(c);
      }
      if (cp.pool_check > 0 && !ex.empty()) {
        std::vector<double> L(nn, 0.0);
        double abs_add = 0, hsum = 0;
        assemble(ex, regions, lift, n1, L, abs_add, hsum);
        const double w = check_term(L, hsum, m, cp.pool_check, 24680u);
        if (w > 1e-7 * (1 + fabs(hsum))) {
          fprintf(stderr, "dnn_cut_cp: the pool term is positive (%g) at a permutation\n", w); abort(); }
      }
      export_pool(ex, regions, free_orig, *cp.other_orig, cp.side, *cp.pool_out);
      std::vector<SwapPrice> rows;
      pj.swap_prices(f, rows);
      if (cp.pool_check > 0)
        for (const SwapPrice &x : rows)
          if (check_swap_row(snode, x.id, cp.pool_check, 13579u) > 1e-9) {
            fprintf(stderr, "dnn_cut_cp: an interchange row is not its exchange's cost difference\n"); abort(); }
      export_swaps(rows, *cp.pool_out);
    }
  }
  out.cpu = CutProjector::tcpu() - t0;
  if (cp.verbose)
    printf("cp phase  lb %.4f (first %.4f)  status %s  iters %d  separations %d  pool %zu  active %d  stalled %d  gaveup %d  cpu %.1f\n",
           out.best_lb, first_lb, dnn_status_name(out.status), out.iterations, out.rounds, pj.cuts.size(), out.active,
           out.stalled, out.gaveup, out.cpu);
  if (cp.verbose && pj.hyp_k > 0)
    printf("cp phase  rows of four or more members: %d separated, %d in the pool, %d active\n", pj.hyp_rows, out.hyp_rows,
           out.hyp_active);
  return out;
}
