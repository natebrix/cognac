// dnncut.C: the cut phase on top of the DNN bound (see dnncut.h): regional
// Boolean triangle cuts, optional 5-point pentagonal/K5 hypermetrics, and
// disjoint-cluster cross-cluster cuts projected inside the ADMM's Y-step
// (CP-ADMM), and a parent's pool of them handed to its children.
#include "dnncut.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <cstdint>
#include <array>
#include <string>
#include <map>
#include <set>
#include <unordered_set>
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
}

namespace {

// Cut types:
//   0..3:   single-region triangle on region s, sorted fac[0..2] (apex 0/1/2 or sum 3)
//   10..25: single-region 5-point hypermetric on region s, sorted fac[0..4] (smask = type - 10)
//   30..33: cross-cluster triangle on regions cls[0..2], sorted fac[0..2] (tri_type = type - 30)
//   40..55: cross-cluster 5-point hypermetric on regions cls[0..4], sorted fac[0..4] (smask = type - 40)
struct Cut {
  int type = 0, a = 0, b = 0, c = 0, s = 0;
  int k = 3;
  int fac[5] = {0, 0, 0, 0, 0};
  int cls[5] = {0, 0, 0, 0, 0};
  double mu = 0.0;

  static Cut make_tri(int t, int i, int j, int l, int reg, double mu_ = 0.0) {
    Cut r;
    r.type = t; r.a = i; r.b = j; r.c = l; r.s = reg; r.k = 3;
    r.fac[0] = i; r.fac[1] = j; r.fac[2] = l;
    r.cls[0] = r.cls[1] = r.cls[2] = reg;
    r.mu = mu_;
    return r;
  }
  static Cut make_reg5(int smask, const std::array<int, 5> &f, int reg, double mu_ = 0.0) {
    Cut r;
    r.type = 10 + smask; r.a = f[0]; r.b = f[1]; r.c = f[2]; r.s = reg; r.k = 5;
    for (int p = 0; p < 5; p++) { r.fac[p] = f[p]; r.cls[p] = reg; }
    r.mu = mu_;
    return r;
  }
  static Cut make_cc_tri(int t, const std::array<int, 3> &cl, const std::array<int, 3> &f, double mu_ = 0.0) {
    Cut r;
    r.type = 30 + t; r.a = f[0]; r.b = f[1]; r.c = f[2]; r.s = cl[0]; r.k = 3;
    for (int p = 0; p < 3; p++) { r.fac[p] = f[p]; r.cls[p] = cl[p]; }
    r.mu = mu_;
    return r;
  }
  static Cut make_cc5(int smask, const std::array<int, 5> &cl, const std::array<int, 5> &f, double mu_ = 0.0) {
    Cut r;
    r.type = 40 + smask; r.a = f[0]; r.b = f[1]; r.c = f[2]; r.s = cl[0]; r.k = 5;
    for (int p = 0; p < 5; p++) { r.fac[p] = f[p]; r.cls[p] = cl[p]; }
    r.mu = mu_;
    return r;
  }
  bool is_ext() const { return type >= 10; }
  bool is_cc() const { return type >= 30; }
};

struct Region { std::string name; std::vector<int> loc; };   // local indices on `side`

// Abstract BQP inequality over k binary variables u_0..u_{k-1}:
//   sum_p lin[p] u_p + sum_{p<q} pair[p][q] u_p u_q <= h
struct BQPCutSpec {
  int k = 0;
  double lin[5] = {0, 0, 0, 0, 0};
  double pair[5][5] = {};
  double h = 0.0;
};

static BQPCutSpec make_tri_spec(int t)
{
  BQPCutSpec sp;
  sp.k = 3;
  if (t == 0) { sp.lin[0] = -1; sp.pair[0][1] = 1; sp.pair[0][2] = 1; sp.pair[1][2] = -1; sp.h = 0; }
  else if (t == 1) { sp.lin[1] = -1; sp.pair[0][1] = 1; sp.pair[1][2] = 1; sp.pair[0][2] = -1; sp.h = 0; }
  else if (t == 2) { sp.lin[2] = -1; sp.pair[0][2] = 1; sp.pair[1][2] = 1; sp.pair[0][1] = -1; sp.h = 0; }
  else { sp.lin[0] = 1; sp.lin[1] = 1; sp.lin[2] = 1; sp.pair[0][1] = -1; sp.pair[0][2] = -1; sp.pair[1][2] = -1; sp.h = 1; }
  return sp;
}

// All 16 +/-1 5-point hypermetric facets of BQP_5:
//   (sum_{p=0}^4 s_p (2 u_p - 1))^2 >= 1, with s[0] = +1, s[p] = (smask >> (p-1)) & 1 ? +1 : -1.
// Normalized so S1 = sum s_p in {1, 3, 5}.
static BQPCutSpec make_hyper5_spec(int smask)
{
  int s[5] = {1, (smask & 1) ? 1 : -1, (smask & 2) ? 1 : -1, (smask & 4) ? 1 : -1, (smask & 8) ? 1 : -1};
  int S1 = s[0] + s[1] + s[2] + s[3] + s[4];
  if (S1 < 0) { for (int p = 0; p < 5; p++) s[p] = -s[p]; S1 = -S1; }
  BQPCutSpec sp;
  sp.k = 5;
  for (int p = 0; p < 5; p++) {
    sp.lin[p] = 0.5 * (s[p] * S1 - 1);
    for (int q = p + 1; q < 5; q++) sp.pair[p][q] = -(double)(s[p] * s[q]);
  }
  sp.h = (double)(S1 * S1 - 1) / 8.0;
  return sp;
}

static int encode_hyper5_smask(std::array<int, 5> sg)
{
  if (sg[0] < 0) for (int &x : sg) x = -x;
  int mask = 0;
  for (int p = 1; p < 5; p++) if (sg[p] > 0) mask |= (1 << (p - 1));
  return mask;
}

static BQPCutSpec cut_spec(const Cut &c)
{
  if (c.type >= 0 && c.type <= 3) return make_tri_spec(c.type);
  if (c.type >= 10 && c.type <= 25) return make_hyper5_spec(c.type - 10);
  if (c.type >= 30 && c.type <= 33) return make_tri_spec(c.type - 30);
  return make_hyper5_spec(c.type - 40);
}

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
  if (t.type <= 3) return t.type == 3 ? 1.0 : 0.0;
  return cut_spec(t).h;
}

double rviolation(const Cut &t, const std::vector<double> &p, const std::vector<double> &W, int m)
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

double add_cut_to_L(const Cut &t, const std::vector<Region> &regions, std::vector<double> &L,
                    const Lift &lift, int n1, double mu)
{
  double abs_ = 0;
  auto lin = [&](int reg, int i, double v) {
    for (int a : regions[reg].loc) {
      const size_t r = lift(a, i);
      L[r * n1 + r] += v; abs_ += fabs(v);
    }
  };
  auto pair = [&](int reg1, int i, int reg2, int j, double v) {
    for (int a : regions[reg1].loc)
      for (int b : regions[reg2].loc) {
        if (a == b) continue;   // gangster zero
        const size_t r = lift(a, i), c = lift(b, j);
        L[r * n1 + c] += v / 2; L[c * n1 + r] += v / 2; abs_ += fabs(v);
      }
  };
  if (t.type >= 0 && t.type <= 3) {
    const int i = t.a, j = t.b, k = t.c, s = t.s;
    if (t.type < 3) {
      const int apex = t.type == 0 ? i : (t.type == 1 ? j : k);
      const int o1 = t.type == 0 ? j : i, o2 = t.type == 2 ? j : k;
      pair(s, apex, s, o1, mu); pair(s, apex, s, o2, mu); pair(s, o1, s, o2, -mu); lin(s, apex, -mu);
    } else {
      lin(s, i, mu); lin(s, j, mu); lin(s, k, mu);
      pair(s, i, s, j, -mu); pair(s, i, s, k, -mu); pair(s, j, s, k, -mu);
    }
    return abs_;
  }
  const BQPCutSpec sp = cut_spec(t);
  for (int p = 0; p < sp.k; p++) {
    if (sp.lin[p] != 0.0) lin(t.cls[p], t.fac[p], mu * sp.lin[p]);
    for (int q = p + 1; q < sp.k; q++)
      if (sp.pair[p][q] != 0.0) pair(t.cls[p], t.fac[p], t.cls[q], t.fac[q], mu * sp.pair[p][q]);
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
      abs_add += add_cut_to_L(t, regions, L, lift, n1, t.mu);
      hsum += t.mu * cut_rhs(t);
      active++;
    }
  return active;
}

// a parent's pool remapped to this node (dnncut.h, DNNPool): regions to the
// node's free region-side elements, matched to `regions` or appended (empty or
// full ones dropped with their cuts); any cut with a fixed member dropped, as
// is a retired cut type (box cuts, type 8). Supports types 0..3 (regional
// triangles), 10..25 (regional 5-point hypermetrics), 30..33 (cross-cluster
// triangles), and 40..55 (cross-cluster 5-point hypermetrics).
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
  const int nr = (int)rmap.size();
  for (const DNNPoolCut &c : in.cuts) {
    if (c.region < 0 || c.region >= nr || rmap[c.region] < 0 || !(c.mu > 0)) { dropped++; continue; }
    if (c.type >= 0 && c.type <= 3 && c.mem.size() == 3) {
      bool ok = true;
      for (int x : c.mem) ok = ok && x >= 0 && x < n_orig;
      if (!ok) { dropped++; continue; }
      const int a = olocal[c.mem[0]], b = olocal[c.mem[1]], d = olocal[c.mem[2]];
      if (a < 0 || b < 0 || d < 0 || !(a < b && b < d)) { dropped++; continue; }
      cuts.push_back(Cut::make_tri(c.type, a, b, d, rmap[c.region], c.mu));
      kept++;
    } else if (c.type >= 10 && c.type <= 25 && c.mem.size() == 5) {
      std::array<int, 5> f;
      bool ok = true;
      for (int p = 0; p < 5; p++) {
        int x = c.mem[p];
        if (x < 0 || x >= n_orig || olocal[x] < 0) { ok = false; break; }
        f[p] = olocal[x];
        if (p > 0 && !(f[p - 1] < f[p])) { ok = false; break; }
      }
      if (!ok) { dropped++; continue; }
      cuts.push_back(Cut::make_reg5(c.type - 10, f, rmap[c.region], c.mu));
      kept++;
    } else if (c.type >= 30 && c.type <= 33 && c.mem.size() == 5) {
      // region = r0, mem = {a0, r1, a1, r2, a2}
      std::array<int, 3> cl = {rmap[c.region], -1, -1}, f = {-1, -1, -1};
      const int raw_r[3] = {c.region, c.mem[1], c.mem[3]};
      const int raw_a[3] = {c.mem[0], c.mem[2], c.mem[4]};
      bool ok = true;
      for (int p = 0; p < 3; p++) {
        if (raw_r[p] < 0 || raw_r[p] >= nr || rmap[raw_r[p]] < 0 ||
            raw_a[p] < 0 || raw_a[p] >= n_orig || olocal[raw_a[p]] < 0) { ok = false; break; }
        cl[p] = rmap[raw_r[p]];
        f[p] = olocal[raw_a[p]];
        if (p > 0 && !(f[p - 1] < f[p])) { ok = false; break; }
      }
      if (!ok) { dropped++; continue; }
      cuts.push_back(Cut::make_cc_tri(c.type - 30, cl, f, c.mu));
      kept++;
    } else if (c.type >= 40 && c.type <= 55 && c.mem.size() == 9) {
      // region = r0, mem = {a0, r1, a1, r2, a2, r3, a3, r4, a4}
      std::array<int, 5> cl, f;
      bool ok = true;
      for (int p = 0; p < 5; p++) {
        const int rr = (p == 0) ? c.region : c.mem[2 * p - 1];
        const int ra = (p == 0) ? c.mem[0] : c.mem[2 * p];
        if (rr < 0 || rr >= nr || rmap[rr] < 0 ||
            ra < 0 || ra >= n_orig || olocal[ra] < 0) { ok = false; break; }
        cl[p] = rmap[rr];
        f[p] = olocal[ra];
        if (p > 0 && !(f[p - 1] < f[p])) { ok = false; break; }
      }
      if (!ok) { dropped++; continue; }
      cuts.push_back(Cut::make_cc5(c.type - 40, cl, f, c.mu));
      kept++;
    } else {
      dropped++;
    }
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
  auto ensure_reg = [&](int s) -> int {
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
    pc.type = c.type; pc.mu = c.mu; pc.b = 0;
    if (c.type >= 0 && c.type <= 3) {
      pc.region = ensure_reg(c.s);
      pc.mem = {other_orig[c.a], other_orig[c.b], other_orig[c.c]};
    } else if (c.type >= 10 && c.type <= 25) {
      pc.region = ensure_reg(c.s);
      pc.mem.resize(5);
      for (int p = 0; p < 5; p++) pc.mem[p] = other_orig[c.fac[p]];
    } else if (c.type >= 30 && c.type <= 33) {
      pc.region = ensure_reg(c.cls[0]);
      pc.mem = {other_orig[c.fac[0]], ensure_reg(c.cls[1]), other_orig[c.fac[1]],
                ensure_reg(c.cls[2]), other_orig[c.fac[2]]};
    } else if (c.type >= 40 && c.type <= 55) {
      pc.region = ensure_reg(c.cls[0]);
      pc.mem.reserve(9);
      pc.mem.push_back(other_orig[c.fac[0]]);
      for (int p = 1; p < 5; p++) {
        pc.mem.push_back(ensure_reg(c.cls[p]));
        pc.mem.push_back(other_orig[c.fac[p]]);
      }
    } else continue;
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
struct CPTerm { int i, j; double c; };          // j < 0: c p_i; else i < j: c W_ij
struct CPCut { int s, t0, t1, src; double h, g2, absrow; };   // terms [t0, t1); src: index in the pool

// the terms and right-hand side of a regional cut (the sign convention of
// add_rcut and cut_rhs), pairs normalised to i < j and merged
void cp_cut_terms(const Cut &t, std::vector<CPTerm> &out, double &h)
{
  std::map<std::pair<int, int>, double> acc;
  auto lin = [&](int i, double v) { acc[{i, -1}] += v; };
  auto pair = [&](int i, int j, double v) { acc[{std::min(i, j), std::max(i, j)}] += v; };
  const int i = t.a, j = t.b, k = t.c;
  if (t.type < 3) {
    const int apex = t.type == 0 ? i : (t.type == 1 ? j : k);
    const int o1 = t.type == 0 ? j : i, o2 = t.type == 2 ? j : k;
    pair(apex, o1, 1); pair(apex, o2, 1); pair(o1, o2, -1); lin(apex, -1);
  } else {
    lin(i, 1); lin(j, 1); lin(k, 1); pair(i, j, -1); pair(i, k, -1); pair(j, k, -1);
  }
  h = cut_rhs(t);
  out.clear();
  for (auto &e : acc) if (e.second != 0) out.push_back({e.first.first, e.first.second, e.second});
}

// Shared CP stopping rule (cut.giveup, cut.handover, cut.stall, trace_hist)
struct CPStopper {
  int stall_window = 0;
  bool trace_hist = false;
  double stall_factor = 3.0, stall_cutoff = HUGE_VAL, stall_first = -HUGE_VAL;
  bool stalled = false, gaveup = false;
  std::vector<std::pair<int, double>> giveup;
  int ho_w = 0, ho_kids = 0, ho_t0 = -1;
  double ho_n0 = 0, ho_a = 0, ho_b = 0, ho_phi = 1.5, ho_unit = 1, ho_p = 2, ho_kappa = 0;
  std::vector<std::pair<int, double>> best_hist;

  void configure(const DNNCutParams &cp, int m, double cutoff, double first_lb)
  {
    stall_window = cp.stall_rounds > 0 ? cp.stall_rounds * cp.iters : 0;
    trace_hist = cp.trace_hist;
    stall_factor = cp.stall_factor; stall_cutoff = cutoff; stall_first = first_lb;
    giveup = cp.giveup;
    ho_w = cp.ho_w; ho_n0 = cp.ho_n0; ho_a = cp.ho_a; ho_b = cp.ho_b; ho_phi = cp.ho_phi;
    ho_p = cp.ho_p; ho_kappa = cp.ho_kappa;
    ho_kids = m; ho_unit = 0.001 * std::max(1.0, fabs(cutoff));
  }

  bool stop(int it, double best)
  {
    const bool stopping = (stall_window > 0 || !giveup.empty() || ho_w > 0) && std::isfinite(stall_cutoff);
    if (!trace_hist && !stopping) return false;
    const double b = std::max(best, stall_first);
    best_hist.push_back({it, b});
    if (!stopping) return false;
    for (const auto &tg : giveup)
      if (it >= tg.first && stall_cutoff - b > tg.second) { gaveup = true; stalled = true; return true; }
    if (ho_w > 0) {
      if (ho_t0 < 0 && b > stall_first) ho_t0 = it;
      if (it < std::max(ho_w, 200)) return false;
      if (ho_t0 < 0) { if (it >= 400) { stalled = true; return true; } return false; }
      if (it < ho_t0 + ho_w) return false;
      double b0 = stall_first;
      for (const auto &h : best_hist) { if (h.first > it - ho_w) break; b0 = h.second; }
      const double gap = stall_cutoff - b, rate = std::max(0.0, b - b0) / ho_w, g = gap / ho_unit;
      const double C = ho_kids * (ho_n0 + ho_a * g + ho_b * pow(std::max(g, 0.0), ho_p));
      const double dC = ho_kids * (ho_a + ho_b * ho_p * pow(std::max(g, 0.0), ho_p - 1)) / ho_unit;
      if (ho_phi * gap > rate * C && (ho_kappa <= 0 || rate * dC < ho_kappa)) { stalled = true; return true; }
      return false;
    }
    if (stall_window <= 0 || it < stall_window) return false;
    double b0 = stall_first;
    for (const auto &h : best_hist) { if (h.first > it - stall_window) break; b0 = h.second; }
    if (stall_cutoff - b > stall_factor * std::max(0.0, b - b0)) { stalled = true; return true; }
    return false;
  }
};

struct OvlFast { int s2; double fk, fkk; };

class CutProjector : public DNNYCuts {
public:
  int m = 0, n1 = 0, R = 0;
  int side = 0;                    // the region side: 0 the first lifted index, 1 the second (Lift)
  int sweeps = 1, passes = 1;      // Dykstra sweeps per Y-step, half-space passes per sweep
  std::vector<double> init_mu;     // optional start multipliers (unscaled), applied at the first Y-step
  double init_scale = 0;           // as nu = mu / (scale beta)
  int sep_every = 0, sep_k = 0;
  std::vector<Cut> pool;           // the cuts (CPCut::src indexes it)
  std::unordered_set<uint64_t> keys; // packed (type, s, a, b, c) keys of pool triangles
  int n_sep = 0, last_found = 0, last_added = 0, n_added = 0;
  double last_maxv = 0, t_sep = 0;
  CPStopper stopper;
  std::vector<std::vector<int>> rloc;
  std::vector<CPCut> cuts;
  std::vector<CPTerm> terms;
  std::vector<double> nu;          // Dykstra corrections: nu_t G_t, nu_t >= 0
  std::vector<int> sig2;           // m x m: the sigma of (a, b), -1 when no region holds both
  std::vector<std::vector<int>> sig_reg;     // regions of each sigma
  std::vector<std::vector<OvlFast>> ovl;     // per region: (region, k, k(k-1)/2)
  std::vector<char> reg_act;       // whether region s has any active cut (nu > 0)
  std::vector<double> Pag, Wag;    // moments of the current y, per region (W: i < j used)
  std::vector<double> CPs, CWs;    // sum_t nu_t c_t per region (the P-step's G'nu)
  std::vector<double> Csig, Dsig, Gsig, Gdsig;   // per sigma: 1/2 sum CW, sum CP; block sums of y
  // scratch of dense_term and cert_term_at (review E10, Nov 9: no allocation per check)
  mutable std::vector<long double> dt_cp, dt_cw, dt_cs, dt_ds;
  mutable std::vector<std::vector<double>> dt_C, dt_D;
  mutable std::vector<char> dt_ract, dt_sact;
  mutable std::vector<double> ct_nu;
  double beta_last = 0;
  bool diagnostics = false;       // verbose dnn_bound reads trace()
  double last_viol = 0, last_dstep = 0, last_rnorm = 0;
  int last_nviol = 0, last_nact = 0;
  double t_p = 0, t_h = 0;
  int n_p = 0, n_h = 0;
  static double tcpu() { timespec ts; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &ts); return ts.tv_sec + 1e-9 * ts.tv_nsec; }

  static uint64_t pack_key(int type, int s, int a, int b, int c)
  {
    return ((uint64_t)(uint32_t)type << 56) | ((uint64_t)(uint32_t)s << 36) |
           ((uint64_t)(uint32_t)a << 24) | ((uint64_t)(uint32_t)b << 12) | (uint64_t)(uint32_t)c;
  }

  bool add_cut(int ci)
  {
    const Cut &c = pool[ci];
    if (c.s < 0 || c.s >= R) return false;
    std::vector<CPTerm> tt;
    double h;
    cp_cut_terms(c, tt, h);
    if (tt.empty()) return false;
    CPCut k;
    k.s = c.s; k.h = h; k.t0 = (int)terms.size(); k.src = ci;
    const double sz = (double)rloc[c.s].size();
    double g2 = 0, ab = 0;
    for (auto &x : tt) {
      terms.push_back(x);
      if (x.j < 0) { g2 += sz * x.c * x.c; ab += fabs(x.c) * sz; }
      else { g2 += 0.5 * sz * (sz - 1) * x.c * x.c; ab += fabs(x.c) * sz * (sz - 1); }
    }
    k.t1 = (int)terms.size(); k.g2 = g2; k.absrow = ab;
    if (!(g2 > 0)) { terms.resize(k.t0); return false; }
    cuts.push_back(k);
    nu.push_back(0.0);
    keys.insert(pack_key(c.type, c.s, c.a, c.b, c.c));
    return true;
  }

  CutProjector(int m_, const std::vector<Region> &regions, const std::vector<Cut> &src_pool, int side_ = 0)
  {
    m = m_; n1 = m * m + 1; R = (int)regions.size(); side = side_ == 1 ? 1 : 0;
    for (auto &r : regions) rloc.push_back(r.loc);
    pool = src_pool;
    keys.reserve(std::max<size_t>(4096, pool.size() * 2));
    for (size_t ci = 0; ci < pool.size(); ci++) add_cut((int)ci);
    std::vector<std::vector<char>> in(R, std::vector<char>(m, 0));
    for (int s = 0; s < R; s++) for (int a : rloc[s]) in[s][a] = 1;
    std::map<std::vector<int>, int> sid;
    sig2.assign((size_t)m * m, -1);
    for (int a = 0; a < m; a++)
      for (int b = 0; b < m; b++) {
        std::vector<int> key;
        for (int s = 0; s < R; s++) if (in[s][a] && in[s][b]) key.push_back(s);
        if (key.empty()) continue;
        auto it = sid.find(key);
        if (it == sid.end()) { it = sid.insert({key, (int)sig_reg.size()}).first; sig_reg.push_back(key); }
        sig2[(size_t)a * m + b] = it->second;
      }
    ovl.assign(R, {});
    for (int s = 0; s < R; s++)
      for (int s2 = 0; s2 < R; s2++) {
        int k = 0;
        for (int a = 0; a < m; a++) k += in[s][a] && in[s2][a];
        if (k > 0) ovl[s].push_back({s2, (double)k, 0.5 * k * (k - 1)});
      }
    reg_act.assign(R, 0);
    const size_t mm = (size_t)m * m, ns = sig_reg.size();
    Pag.assign((size_t)R * m, 0); Wag.assign((size_t)R * mm, 0);
    CPs.assign((size_t)R * m, 0); CWs.assign((size_t)R * mm, 0);
    Csig.assign(ns * mm, 0); Dsig.assign(ns * m, 0); Gsig.assign(ns * mm, 0); Gdsig.assign(ns * m, 0);
  }

  size_t nsig() const { return sig_reg.size(); }

  void rebuild_sums()
  {
    std::fill(CPs.begin(), CPs.end(), 0.0); std::fill(CWs.begin(), CWs.end(), 0.0);
    std::fill(reg_act.begin(), reg_act.end(), 0);
    const size_t mm = (size_t)m * m;
    for (size_t t = 0; t < cuts.size(); t++) {
      if (!(nu[t] > 0)) continue;
      const CPCut &c = cuts[t];
      reg_act[c.s] = 1;
      for (int q = c.t0; q < c.t1; q++) {
        const CPTerm &x = terms[q];
        if (x.j < 0) CPs[(size_t)c.s * m + x.i] += nu[t] * x.c;
        else CWs[c.s * mm + (size_t)x.i * m + x.j] += nu[t] * x.c;
      }
    }
  }

  // Intermediate projections need only the moments used by the next H-pass.
  // Supports elim != NULL as well so disjunctive branching keeps full P-step speed.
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

  // the P-step: Y = P(X - G'nu) (safe for X == Y in-place), and the regions' moments of Y
  void pstep(const double *X, double *Y, const unsigned char *elim, bool moments = true)
  {
    const size_t mm = (size_t)m * m, ns = nsig();
    std::fill(Csig.begin(), Csig.end(), 0.0); std::fill(Dsig.begin(), Dsig.end(), 0.0);
    for (size_t g = 0; g < ns; g++) {
      double *cs = &Csig[g * mm], *ds = &Dsig[g * m];
      bool any_g = false;
      for (int s : sig_reg[g]) {
        if (!reg_act[s]) continue;
        any_g = true;
        const double *cw = &CWs[s * mm], *cpv = &CPs[(size_t)s * m];
        for (int i = 0; i < m; i++) {
          ds[i] += cpv[i];
          for (int j = i + 1; j < m; j++) cs[(size_t)i * m + j] += 0.5 * cw[(size_t)i * m + j];
        }
      }
      if (any_g)
        for (int i = 0; i < m; i++) for (int j = i + 1; j < m; j++) cs[(size_t)j * m + i] = cs[(size_t)i * m + j];
    }
    if (moments) {
      std::fill(Gsig.begin(), Gsig.end(), 0.0);
      std::fill(Gdsig.begin(), Gdsig.end(), 0.0);
    }
    auto clip = [](double v) { return std::min(1.0, std::max(0.0, v)); };
    if (!write_y) {
      if (side == 1) pstep_groups<true>(X, elim);
      else pstep_groups<false>(X, elim);
      moments_from_groups();
      return;
    }
    Y[0] = 1.0;
    for (int c = 1; c < n1; c++) Y[c] = clip(X[c]);
    if (elim) for (int c = 1; c < n1; c++) if (elim[c - 1]) Y[c] = 0;
    if (side == 1) {
      pstep_rows1(X, Y, elim, moments);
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
            const double xi = xb[i];   // read before zeroing so X == Y in-place is exact
            for (int j = 0; j < m; j++) yb[j] = 0;   // gangster: same first index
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
    if (moments) moments_from_groups();
  }

  std::vector<double> rowx, rowy;
  bool write_y = true;
  void pstep_rows1(const double *X, double *Y, const unsigned char *elim, bool moments)
  {
    const size_t mm = (size_t)m * m, sm = (size_t)m;
    auto clip = [](double v) { return std::min(1.0, std::max(0.0, v)); };
    rowx.resize(n1); rowy.resize(n1);
    const int per = (n1 + 8 * m - 1) / (8 * m);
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
          const double *xc = xx + b;
          double *yc = yy + b;
          if (b == a) {
            for (int j = 0; j < m; j++) yc[j * sm] = 0;
            yc[i * sm] = clip(g >= 0 ? xc[i * sm] - Dsig[(size_t)g * m + i] : xc[i * sm]);
          } else {
            if (g >= 0) { const double *cs = &Csig[g * mm + (size_t)i * m]; for (int j = 0; j < m; j++) yc[j * sm] = clip(xc[j * sm] - cs[j]); }
            else for (int j = 0; j < m; j++) yc[j * sm] = clip(xc[j * sm]);
            yc[i * sm] = 0;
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
      for (int s : sig_reg[g]) {
        double *p = &Pag[(size_t)s * m], *w = &Wag[s * mm];
        for (int i = 0; i < m; i++) {
          p[i] += gd[i];
          for (int j = i + 1; j < m; j++) w[(size_t)i * m + j] += 0.5 * (gs[(size_t)i * m + j] + gs[(size_t)j * m + i]);
        }
      }
    }
  }

  double value(const CPCut &c) const
  {
    const double *p = &Pag[(size_t)c.s * m], *w = &Wag[(size_t)c.s * m * m];
    double v = -c.h;
    for (int q = c.t0; q < c.t1; q++) {
      const CPTerm &x = terms[q];
      v += x.c * (x.j < 0 ? p[x.i] : w[(size_t)x.i * m + x.j]);
    }
    return v;
  }

  double hpass()
  {
    const size_t mm = (size_t)m * m;
    double dmax = 0;
    for (size_t t = 0; t < cuts.size(); t++) {
      const CPCut &c = cuts[t];
      const double v = value(c);
      const double nu_old = nu[t];
      if (nu_old == 0.0 && v <= 0.0) continue;
      const double nn = std::max(0.0, nu_old + v / c.g2), d = nn - nu_old;
      if (d == 0.0) continue;
      nu[t] = nn;
      if (nn > 0.0) reg_act[c.s] = 1;
      if (diagnostics) dmax = std::max(dmax, fabs(d) * sqrt(c.g2));
      for (const auto &o : ovl[c.s]) {
        const double fk = o.fk, fkk = o.fkk;
        double *p = &Pag[(size_t)o.s2 * m], *w = &Wag[(size_t)o.s2 * mm];
        for (int q = c.t0; q < c.t1; q++) {
          const CPTerm &x = terms[q];
          if (x.j < 0) p[x.i] -= d * x.c * fk;
          else if (fkk > 0) w[(size_t)x.i * m + x.j] -= d * x.c * fkk;
        }
      }
      for (int q = c.t0; q < c.t1; q++) {
        const CPTerm &x = terms[q];
        if (x.j < 0) CPs[(size_t)c.s * m + x.i] += d * x.c;
        else CWs[(size_t)c.s * mm + (size_t)x.i * m + x.j] += d * x.c;
      }
    }
    return dmax;
  }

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
    write_y = nsweeps <= 0;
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
    if (beta_last > 0 && beta != beta_last) for (double &v : nu) v *= beta_last / beta;
    beta_last = beta;
    const bool separating = sep_every > 0 && sep_k > 0 && it % sep_every == 0;
    run(X, Y, elim, sweeps, separating || diagnostics);
    if (diagnostics) residuals();
    if (separating) separate(Pag, Wag);
  }

  void separate(const std::vector<double> &Pm, const std::vector<double> &Wm)
  {
    const double t0 = tcpu();
    const size_t mm = (size_t)m * m;
    std::vector<std::pair<double, Cut>> found;
    double vmax = 0;
    for (int s = 0; s < R; s++) {
      const double *p = Pm.data() + (size_t)s * m;
      const double *W = Wm.data() + (size_t)s * mm;
      for (int i = 0; i < m; i++) {
        const double pi = p[i];
        const double *Wi = W + (size_t)i * m;
        for (int j = i + 1; j < m; j++) {
          const double pj = p[j], wij = Wi[j];
          const double *Wj = W + (size_t)j * m;
          for (int k = j + 1; k < m; k++) {
            const double pk = p[k], wik = Wi[k], wjk = Wj[k];
            const double v0 = wij + wik - wjk - pi;
            const double v1 = wij + wjk - wik - pj;
            const double v2 = wik + wjk - wij - pk;
            const double v3 = pi + pj + pk - wij - wik - wjk - 1.0;
            if (v0 > vmax) vmax = v0;
            if (v1 > vmax) vmax = v1;
            if (v2 > vmax) vmax = v2;
            if (v3 > vmax) vmax = v3;
            if (v0 > 1e-4) found.push_back({v0, Cut::make_tri(0, i, j, k, s)});
            if (v1 > 1e-4) found.push_back({v1, Cut::make_tri(1, i, j, k, s)});
            if (v2 > 1e-4) found.push_back({v2, Cut::make_tri(2, i, j, k, s)});
            if (v3 > 1e-4) found.push_back({v3, Cut::make_tri(3, i, j, k, s)});
          }
        }
      }
    }
    const size_t want = std::min(found.size(), std::max<size_t>(1, (size_t)sep_k + cuts.size()));
    std::partial_sort(found.begin(), found.begin() + want, found.end(),
                      [](const std::pair<double, Cut> &u, const std::pair<double, Cut> &w) { return u.first > w.first; });
    int added = 0;
    for (size_t q = 0; q < want; q++) {
      auto &f = found[q];
      if (added >= sep_k) break;
      if (keys.count(pack_key(f.second.type, f.second.s, f.second.a, f.second.b, f.second.c))) continue;
      pool.push_back(f.second);
      if (add_cut((int)pool.size() - 1)) added++;
      else pool.pop_back();
    }
    n_sep++; n_added += added; last_added = added; last_found = (int)found.size(); last_maxv = vmax;
    t_sep += tcpu() - t0;
  }

  bool dense_term(long double f, const std::vector<double> &nuv, double *L, double &abs_add, double &hsum) const
  {
    const size_t mm = (size_t)m * m;
    std::vector<long double> &cp = dt_cp, &cw = dt_cw;
    cp.assign((size_t)R * m, 0.0L); cw.assign((size_t)R * mm, 0.0L);
    dt_ract.assign(R, 0);
    long double hs = 0, hab = 0, ab = 0;
    bool any = false;
    for (size_t t = 0; t < cuts.size(); t++) {
      if (!(nuv[t] > 0)) continue;
      any = true;
      const CPCut &c = cuts[t];
      dt_ract[c.s] = 1;
      const long double mu = f * (long double)nuv[t];
      for (int q = c.t0; q < c.t1; q++) {
        const CPTerm &x = terms[q];
        if (x.j < 0) cp[(size_t)c.s * m + x.i] += mu * x.c;
        else cw[c.s * mm + (size_t)x.i * m + x.j] += mu * x.c;
      }
      hs += mu * c.h; hab += fabsl(mu * c.h); ab += fabsl(mu) * c.absrow;
    }
    abs_add = (double)ab * (1 + 1e-12);
    hsum = (double)hs;
    hsum = nextafter(hsum + 4.0 * (DBL_EPSILON / 2) * (double)hab + DBL_TRUE_MIN, HUGE_VAL);
    if (!any) { hsum = 0; abs_add = 0; return false; }
    const size_t ns = nsig();
    std::vector<long double> &cs = dt_cs, &ds = dt_ds;
    cs.resize(mm); ds.resize(m);
    std::vector<std::vector<double>> &C = dt_C, &D = dt_D;
    C.resize(ns); D.resize(ns);
    dt_sact.assign(ns, 0);
    for (size_t g = 0; g < ns; g++) {
      bool act = false;
      for (int s : sig_reg[g]) if (dt_ract[s]) { act = true; break; }
      if (!act) continue;
      dt_sact[g] = 1;
      std::fill(cs.begin(), cs.end(), 0.0L); std::fill(ds.begin(), ds.end(), 0.0L);
      for (int s : sig_reg[g]) {
        if (!dt_ract[s]) continue;
        for (int i = 0; i < m; i++) {
          ds[i] += cp[(size_t)s * m + i];
          for (int j = i + 1; j < m; j++) cs[(size_t)i * m + j] += 0.5L * cw[s * mm + (size_t)i * m + j];
        }
      }
      C[g].assign(mm, 0.0); D[g].assign(m, 0.0);
      for (int i = 0; i < m; i++) {
        D[g][i] = (double)ds[i];
        for (int j = i + 1; j < m; j++) C[g][(size_t)i * m + j] = C[g][(size_t)j * m + i] = (double)cs[(size_t)i * m + j];
      }
    }
    if (side == 1) {
      const size_t sm = (size_t)m;
      for (int i = 0; i < m; i++)
        for (int a = 0; a < m; a++) {
          double *lr = L + (1 + (size_t)i * m + a) * n1;
          for (int b = 0; b < m; b++) {
            const int g = sig2[(size_t)a * m + b];
            if (g < 0 || !dt_sact[g]) continue;
            double *lc = lr + 1 + b;
            if (b == a) lc[i * sm] += D[g][i];
            else { const double *cg = &C[g][(size_t)i * m]; for (int j = 0; j < m; j++) if (j != i) lc[j * sm] += cg[j]; }
          }
        }
      return true;
    }
    for (int a = 0; a < m; a++)
      for (int i = 0; i < m; i++) {
        double *lr = L + (1 + (size_t)a * m + i) * n1;
        for (int b = 0; b < m; b++) {
          const int g = sig2[(size_t)a * m + b];
          if (g < 0 || !dt_sact[g]) continue;
          double *lb = lr + 1 + (size_t)b * m;
          if (b == a) lb[i] += D[g][i];
          else { const double *cg = &C[g][(size_t)i * m]; for (int j = 0; j < m; j++) if (j != i) lb[j] += cg[j]; }
        }
      }
    return true;
  }

  bool cert_term(double scale, double beta, double *Ladd, double &abs_add, double &hsum) override
  {
    return dense_term((long double)scale * (long double)beta, nu, Ladd, abs_add, hsum);
  }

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

  bool stop(int it, double best) override { return stopper.stop(it, best); }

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
    }
    return s;
  }
};

// ---- Extended CP-ADMM projector (experiments/tai80b_transform/cross_cuts)
// Combines single-region triangles (0..3), single-region 5-point hypermetrics (10..25),
// mixed cross-cluster triangles (30..33), and cross-cluster 5-point hypermetrics (40..55)
// over a disjoint cluster partition, with full DNNPool inheritance and both cut.side 0 and 1.

// Deterministic average-linkage (UPGMA) clustering of symmetric distance (M + M')/2 into K clusters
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

class ExtendedCutProjector : public DNNYCuts {
public:
  struct CCTerm { int r, a, s, b; double c; };   // s < 0: c Pcl[r, a]; else a < b: c Mcl[(r, s), (a, b)]
  struct CCCut { int t0, t1, src; double h, g2, absrow; };
  struct USig { std::vector<int> regs; int r, s; };
  struct OvlCRR { int s, kr, ks; };

  int m = 0, n1 = 0, R = 0, K = 0, side = 0;
  bool has_reg = false, has_cc = false;
  int sweeps = 1, passes = 1;
  int sep_every = 0, sep_tri = 0, sep_reg5 = 0, sep_cc_tri = 0, sep_cc5 = 0;
  double init_scale = 0, beta_last = 0;
  bool diagnostics = false;
  CPStopper stopper;

  std::vector<std::vector<int>> rloc;       // regional sets (size R)
  std::vector<std::vector<int>> cloc;       // disjoint clusters (size K)
  std::vector<int> loc2cl;                  // local site -> cluster [0..K-1] or -1

  std::vector<Cut> rpool, cpool;            // exported cuts (src indexes into rpool/cpool)
  std::vector<CPCut> rcuts;
  std::vector<CPTerm> rterms;
  std::vector<double> rnu, init_rmu;
  std::set<std::vector<int>> rkeys;

  std::vector<CCCut> ccuts;
  std::vector<CCTerm> cterms;
  std::vector<double> cnu, init_cmu;
  std::set<std::vector<int>> ckeys;

  std::vector<int> usig2;                   // m x m -> unified signature id or -1
  std::vector<USig> usigs;
  std::vector<std::vector<OvlFast>> ovl_rr;
  std::vector<std::vector<std::pair<int, int>>> ovl_rc, ovl_cr;
  std::vector<std::vector<OvlCRR>> ovl_crr;

  std::vector<double> Pag, Wag, CPs, CWs;
  std::vector<double> Pcl, Mcl, CPcl, CWcl;
  std::vector<double> Csig, Dsig, Gsig, Gdsig, Gcl_buf;
  std::vector<double> rowx, rowy;

  int n_sep = 0, n_p = 0, n_h = 0;
  double t_p = 0, t_h = 0, t_sep = 0;

  std::vector<double> snap_rnu[2], snap_cnu[2];
  long double snap_f[2] = {0, 0};
  bool snapped[2] = {false, false};
  std::vector<double> ex_rck, ex_rsg, ex_cck, ex_csg;
  bool ex_ck_set = false, ex_sg_set = false;

  static std::vector<int> reg_key(const Cut &c)
  {
    if (c.k == 3) return {0, c.type, c.s, c.fac[0], c.fac[1], c.fac[2]};
    return {1, c.type, c.s, c.fac[0], c.fac[1], c.fac[2], c.fac[3], c.fac[4]};
  }
  static std::vector<int> cc_key(const Cut &c)
  {
    if (c.k == 3) return {0, c.type, c.cls[0], c.cls[1], c.cls[2], c.fac[0], c.fac[1], c.fac[2]};
    return {1, c.type, c.cls[0], c.cls[1], c.cls[2], c.cls[3], c.cls[4],
            c.fac[0], c.fac[1], c.fac[2], c.fac[3], c.fac[4]};
  }

  ExtendedCutProjector(int m_, const std::vector<Region> &regions,
                       const std::vector<std::vector<int>> &clusters, int side_)
  {
    m = m_; n1 = m * m + 1; R = (int)regions.size(); K = (int)clusters.size();
    side = side_ == 1 ? 1 : 0;
    has_reg = R > 0;
    has_cc = K >= 2;
    for (const auto &r : regions) rloc.push_back(r.loc);
    cloc = clusters;
    loc2cl.assign(m, -1);
    for (int r = 0; r < K; r++) for (int a : cloc[r]) loc2cl[a] = r;

    std::vector<std::vector<char>> in(R, std::vector<char>(m, 0));
    for (int s = 0; s < R; s++) for (int a : rloc[s]) in[s][a] = 1;

    std::map<std::vector<int>, int> sid;
    usig2.assign((size_t)m * m, -1);
    for (int a = 0; a < m; a++)
      for (int b = 0; b < m; b++) {
        std::vector<int> regs;
        if (has_reg) for (int s = 0; s < R; s++) if (in[s][a] && in[s][b]) regs.push_back(s);
        const int ra = has_cc ? loc2cl[a] : -1, rb = has_cc ? loc2cl[b] : -1;
        if (regs.empty() && (ra < 0 || rb < 0)) continue;
        std::vector<int> key;
        key.reserve(regs.size() + 2);
        key.push_back(ra); key.push_back(rb);
        key.insert(key.end(), regs.begin(), regs.end());
        auto it = sid.find(key);
        if (it == sid.end()) {
          int id = (int)usigs.size();
          sid.insert({key, id});
          usigs.push_back({regs, ra, rb});
          usig2[(size_t)a * m + b] = id;
        } else usig2[(size_t)a * m + b] = it->second;
      }

    ovl_rr.assign(R, {});
    for (int s = 0; s < R; s++)
      for (int s2 = 0; s2 < R; s2++) {
        int k = 0;
        for (int a = 0; a < m; a++) k += in[s][a] && in[s2][a];
        if (k > 0) ovl_rr[s].push_back({s2, (double)k, 0.5 * k * (k - 1)});
      }
    if (has_cc && has_reg) {
      ovl_rc.assign(R, {}); ovl_cr.assign(K, {});
      std::vector<int> ksr((size_t)R * K, 0);
      for (int s = 0; s < R; s++)
        for (int r = 0; r < K; r++) {
          int k = 0;
          for (int a : cloc[r]) k += in[s][a];
          ksr[(size_t)s * K + r] = k;
          if (k > 0) { ovl_rc[s].push_back({r, k}); ovl_cr[r].push_back({s, k}); }
        }
      ovl_crr.assign((size_t)K * K, {});
      for (int r = 0; r < K; r++)
        for (int r2 = 0; r2 < K; r2++)
          for (int s = 0; s < R; s++) {
            int kr = ksr[(size_t)s * K + r], kr2 = ksr[(size_t)s * K + r2];
            if (kr > 0 && kr2 > 0) ovl_crr[(size_t)r * K + r2].push_back({s, kr, kr2});
          }
    }
    const size_t mm = (size_t)m * m, ns = usigs.size();
    Pag.assign((size_t)R * m, 0.0); Wag.assign((size_t)R * mm, 0.0);
    CPs.assign((size_t)R * m, 0.0); CWs.assign((size_t)R * mm, 0.0);
    Pcl.assign((size_t)K * m, 0.0); Mcl.assign((size_t)K * K * mm, 0.0);
    CPcl.assign((size_t)K * m, 0.0); CWcl.assign((size_t)K * K * mm, 0.0);
    Csig.assign(ns * mm, 0.0); Dsig.assign(ns * m, 0.0);
    Gsig.assign(ns * mm, 0.0); Gdsig.assign(ns * m, 0.0);
    if (has_cc) Gcl_buf.assign((size_t)K * K * mm, 0.0);
  }

  bool add_reg_cut(const Cut &c, double mu0 = 0.0)
  {
    if (!has_reg || c.s < 0 || c.s >= R) return false;
    std::vector<int> key = reg_key(c);
    if (rkeys.count(key)) return false;
    const BQPCutSpec sp = cut_spec(c);
    CPCut k;
    k.s = c.s; k.h = sp.h; k.t0 = (int)rterms.size(); k.src = (int)rpool.size();
    const double sz = (double)rloc[c.s].size();
    double g2 = 0, ab = 0;
    for (int p = 0; p < sp.k; p++) {
      if (sp.lin[p] != 0.0) {
        rterms.push_back({c.fac[p], -1, sp.lin[p]});
        g2 += sz * sp.lin[p] * sp.lin[p];
        ab += fabs(sp.lin[p]) * sz;
      }
      for (int q = p + 1; q < sp.k; q++) {
        if (sp.pair[p][q] != 0.0 && sz > 1.0) {
          rterms.push_back({c.fac[p], c.fac[q], sp.pair[p][q]});
          g2 += 0.5 * sz * (sz - 1.0) * sp.pair[p][q] * sp.pair[p][q];
          ab += fabs(sp.pair[p][q]) * sz * (sz - 1.0);
        }
      }
    }
    k.t1 = (int)rterms.size(); k.g2 = g2; k.absrow = ab;
    if (!(g2 > 0.0)) { rterms.resize(k.t0); return false; }
    rpool.push_back(c);
    rcuts.push_back(k);
    rnu.push_back(0.0);
    if (mu0 > 0.0) { init_rmu.resize(rcuts.size(), 0.0); init_rmu.back() = mu0; }
    rkeys.insert(key);
    return true;
  }

  bool add_cc_cut(const Cut &c, double mu0 = 0.0)
  {
    if (!has_cc) return false;
    for (int p = 0; p < c.k; p++) if (c.cls[p] < 0 || c.cls[p] >= K) return false;
    std::vector<int> key = cc_key(c);
    if (ckeys.count(key)) return false;
    const BQPCutSpec sp = cut_spec(c);
    CCCut k;
    k.h = sp.h; k.t0 = (int)cterms.size(); k.src = (int)cpool.size();
    double g2 = 0, ab = 0;
    for (int p = 0; p < sp.k; p++) {
      const int rp = c.cls[p], ap = c.fac[p];
      const double szp = (double)cloc[rp].size();
      if (sp.lin[p] != 0.0) {
        cterms.push_back({rp, ap, -1, -1, sp.lin[p]});
        g2 += szp * sp.lin[p] * sp.lin[p];
        ab += fabs(sp.lin[p]) * szp;
      }
      for (int q = p + 1; q < sp.k; q++) {
        if (sp.pair[p][q] != 0.0) {
          const int rq = c.cls[q], aq = c.fac[q];
          const double szq = (double)cloc[rq].size();
          const double Nrs = (rp == rq) ? szp * (szp - 1.0) : szp * szq;
          if (Nrs > 0.0) {
            cterms.push_back({rp, ap, rq, aq, sp.pair[p][q]});
            g2 += 0.5 * Nrs * sp.pair[p][q] * sp.pair[p][q];
            ab += fabs(sp.pair[p][q]) * Nrs;
          }
        }
      }
    }
    k.t1 = (int)cterms.size(); k.g2 = g2; k.absrow = ab;
    if (!(g2 > 0.0)) { cterms.resize(k.t0); return false; }
    cpool.push_back(c);
    ccuts.push_back(k);
    cnu.push_back(0.0);
    if (mu0 > 0.0) { init_cmu.resize(ccuts.size(), 0.0); init_cmu.back() = mu0; }
    ckeys.insert(key);
    return true;
  }

  size_t total_cuts() const { return rcuts.size() + ccuts.size(); }

  void rebuild_sums()
  {
    const size_t mm = (size_t)m * m;
    if (has_reg) {
      std::fill(CPs.begin(), CPs.end(), 0.0); std::fill(CWs.begin(), CWs.end(), 0.0);
      for (size_t t = 0; t < rcuts.size(); t++) {
        if (!(rnu[t] > 0.0)) continue;
        const CPCut &c = rcuts[t];
        const double nv = rnu[t];
        for (int q = c.t0; q < c.t1; q++) {
          const CPTerm &x = rterms[q];
          if (x.j < 0) CPs[(size_t)c.s * m + x.i] += nv * x.c;
          else CWs[(size_t)c.s * mm + (size_t)x.i * m + x.j] += nv * x.c;
        }
      }
    }
    if (has_cc) {
      std::fill(CPcl.begin(), CPcl.end(), 0.0); std::fill(CWcl.begin(), CWcl.end(), 0.0);
      for (size_t t = 0; t < ccuts.size(); t++) {
        if (!(cnu[t] > 0.0)) continue;
        const CCCut &c = ccuts[t];
        const double nv = cnu[t];
        for (int q = c.t0; q < c.t1; q++) {
          const CCTerm &x = cterms[q];
          if (x.s < 0) CPcl[(size_t)x.r * m + x.a] += nv * x.c;
          else CWcl[((size_t)x.r * K + x.s) * mm + (size_t)x.a * m + x.b] += nv * x.c;
        }
      }
    }
  }

  void moments_from_groups()
  {
    const size_t mm = (size_t)m * m, ns = usigs.size();
    if (has_reg) { std::fill(Pag.begin(), Pag.end(), 0.0); std::fill(Wag.begin(), Wag.end(), 0.0); }
    if (has_cc) {
      std::fill(Pcl.begin(), Pcl.end(), 0.0); std::fill(Mcl.begin(), Mcl.end(), 0.0);
      std::fill(Gcl_buf.begin(), Gcl_buf.end(), 0.0);
    }
    for (size_t g = 0; g < ns; g++) {
      const double *gs = &Gsig[g * mm], *gd = &Gdsig[g * m];
      const USig &u = usigs[g];
      if (has_reg) {
        for (int s : u.regs) {
          double *p = &Pag[(size_t)s * m], *w = &Wag[(size_t)s * mm];
          for (int i = 0; i < m; i++) {
            p[i] += gd[i];
            for (int j = i + 1; j < m; j++)
              w[(size_t)i * m + j] += 0.5 * (gs[(size_t)i * m + j] + gs[(size_t)j * m + i]);
          }
        }
      }
      if (has_cc && u.r >= 0 && u.s >= 0) {
        if (u.r == u.s) {
          double *pc = &Pcl[(size_t)u.r * m];
          for (int i = 0; i < m; i++) pc[i] += gd[i];
        }
        double *gc = &Gcl_buf[((size_t)u.r * K + u.s) * mm];
        for (size_t idx = 0; idx < mm; idx++) gc[idx] += gs[idx];
      }
    }
    if (has_cc) {
      for (int r = 0; r < K; r++)
        for (int s = 0; s < K; s++) {
          const double *grs = &Gcl_buf[((size_t)r * K + s) * mm];
          const double *gsr = &Gcl_buf[((size_t)s * K + r) * mm];
          double *mrs = &Mcl[((size_t)r * K + s) * mm];
          for (int a = 0; a < m; a++)
            for (int b = a + 1; b < m; b++)
              mrs[(size_t)a * m + b] = 0.5 * (grs[(size_t)a * m + b] + gsr[(size_t)b * m + a]);
        }
    }
  }

  void aggregate_from_Y(const double *Y)
  {
    const size_t mm = (size_t)m * m;
    const Lift lift = {m, side};
    std::fill(Gsig.begin(), Gsig.end(), 0.0);
    std::fill(Gdsig.begin(), Gdsig.end(), 0.0);
    for (int a = 0; a < m; a++)
      for (int i = 0; i < m; i++) {
        const size_t row = lift(a, i);
        const double *yr = Y + row * n1;
        for (int b = 0; b < m; b++) {
          const int g = usig2[(size_t)a * m + b];
          if (g < 0) continue;
          if (b == a) {
            Gdsig[(size_t)g * m + i] += yr[row];
          } else {
            double *gs = &Gsig[(size_t)g * mm + (size_t)i * m];
            for (int j = 0; j < m; j++) if (j != i) gs[j] += yr[lift(b, j)];
          }
        }
      }
    moments_from_groups();
  }

  void pstep(const double *X, double *Y, const unsigned char *elim, bool write_y, bool moments)
  {
    const size_t mm = (size_t)m * m, ns = usigs.size();
    std::fill(Csig.begin(), Csig.end(), 0.0); std::fill(Dsig.begin(), Dsig.end(), 0.0);
    for (size_t g = 0; g < ns; g++) {
      double *cs = &Csig[g * mm], *ds = &Dsig[g * m];
      const USig &u = usigs[g];
      if (has_reg) {
        for (int s : u.regs) {
          const double *cw = &CWs[(size_t)s * mm], *cpv = &CPs[(size_t)s * m];
          for (int i = 0; i < m; i++) {
            ds[i] += cpv[i];
            for (int j = i + 1; j < m; j++) cs[(size_t)i * m + j] += 0.5 * cw[(size_t)i * m + j];
          }
        }
        for (int i = 0; i < m; i++) for (int j = i + 1; j < m; j++) cs[(size_t)j * m + i] = cs[(size_t)i * m + j];
      }
      if (has_cc && u.r >= 0 && u.s >= 0) {
        if (u.r == u.s) {
          const double *cpv = &CPcl[(size_t)u.r * m];
          for (int i = 0; i < m; i++) ds[i] += cpv[i];
        }
        const double *cw_rs = &CWcl[((size_t)u.r * K + u.s) * mm];
        const double *cw_sr = &CWcl[((size_t)u.s * K + u.r) * mm];
        for (int a = 0; a < m; a++)
          for (int b = a + 1; b < m; b++) {
            cs[(size_t)a * m + b] += 0.5 * cw_rs[(size_t)a * m + b];
            cs[(size_t)b * m + a] += 0.5 * cw_sr[(size_t)a * m + b];
          }
      }
    }
    if (moments) {
      std::fill(Gsig.begin(), Gsig.end(), 0.0); std::fill(Gdsig.begin(), Gdsig.end(), 0.0);
    }
    auto clip = [](double v) { return std::min(1.0, std::max(0.0, v)); };
    if (!write_y) {
      const size_t stride = side == 1 ? (size_t)m : 1;
      if (side == 1) rowx.resize(n1);
      for (int u = 0; u < m; u++)
        for (int v = 0; v < m; v++) {
          const int a = side == 1 ? v : u, i = side == 1 ? u : v;
          const size_t r = 1 + (size_t)u * m + v;
          if (elim && elim[r - 1]) continue;
          const double *xr = X + r * n1;
          if (side == 1) std::copy(xr, xr + n1, rowx.begin());
          const double *xx = (side == 1 ? rowx.data() : xr) + 1;
          for (int b = 0; b < m; b++) {
            const int g = usig2[(size_t)a * m + b];
            if (g < 0) continue;
            const double *xb = xx + (side == 1 ? (size_t)b : (size_t)b * m);
            if (b == a) {
              const size_t di = (size_t)g * m + i;
              Gdsig[di] += clip(xb[i * stride] - Dsig[di]);
            } else {
              const size_t gi = (size_t)g * mm + (size_t)i * m;
              const double *cs = Csig.data() + gi;
              double *gs = Gsig.data() + gi;
              if (!elim) {
                for (int j = 0; j < m; j++) gs[j] += clip(xb[j * stride] - cs[j]);
                gs[i] = 0.0;
              } else {
                for (int j = 0; j < m; j++) {
                  if (j == i) continue;
                  const size_t col0 = side == 1 ? (size_t)j * m + b : (size_t)b * m + j;
                  if (!elim[col0]) gs[j] += clip(xb[j * stride] - cs[j]);
                }
              }
            }
          }
        }
      if (moments) moments_from_groups();
      return;
    }

    Y[0] = 1.0;
    for (int c = 1; c < n1; c++) Y[c] = clip(X[c]);
    if (elim) for (int c = 1; c < n1; c++) if (elim[c - 1]) Y[c] = 0.0;
    if (side == 1) {
      const size_t sm = (size_t)m;
      rowx.resize(n1); rowy.resize(n1);
      for (int i = 0; i < m; i++)
        for (int a = 0; a < m; a++) {
          const size_t r = 1 + (size_t)i * m + a;
          const double *xr = X + r * n1;
          double *yr = Y + r * n1;
          const bool erow = elim && elim[r - 1];
          std::copy(xr, xr + n1, rowx.begin());
          const double *xx = rowx.data() + 1;
          double *yy = rowy.data() + 1;
          for (int b = 0; b < m; b++) {
            const int g = usig2[(size_t)a * m + b];
            const double *xc = xx + b;
            double *yc = yy + b;
            if (b == a) {
              for (int j = 0; j < m; j++) yc[j * sm] = 0.0;
              yc[i * sm] = clip(g >= 0 ? xc[i * sm] - Dsig[(size_t)g * m + i] : xc[i * sm]);
            } else {
              if (g >= 0) { const double *cs = &Csig[(size_t)g * mm + (size_t)i * m]; for (int j = 0; j < m; j++) yc[j * sm] = clip(xc[j * sm] - cs[j]); }
              else for (int j = 0; j < m; j++) yc[j * sm] = clip(xc[j * sm]);
              yc[i * sm] = 0.0;
            }
          }
          rowy[0] = clip(rowx[0]);
          if (erow) std::fill(rowy.begin(), rowy.end(), 0.0);
          else if (elim) for (int c = 1; c < n1; c++) if (elim[c - 1]) rowy[c] = 0.0;
          if (moments) for (int b = 0; b < m; b++) {
            const int g = usig2[(size_t)a * m + b];
            if (g < 0) continue;
            const double *yc = yy + b;
            if (b == a) Gdsig[(size_t)g * m + i] += yc[i * sm];
            else { double *gs = &Gsig[(size_t)g * mm + (size_t)i * m]; for (int j = 0; j < m; j++) gs[j] += yc[j * sm]; }
          }
          std::copy(rowy.begin(), rowy.end(), yr);
        }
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
          const int g = usig2[(size_t)a * m + b];
          const double *xb = xr + 1 + (size_t)b * m;
          double *yb = yr + 1 + (size_t)b * m;
          if (b == a) {
            const double xi = xb[i];   // in-place safe for X == Y
            for (int j = 0; j < m; j++) yb[j] = 0.0;
            yb[i] = clip(g >= 0 ? xi - Dsig[(size_t)g * m + i] : xi);
          } else {
            if (g >= 0) { const double *cs = &Csig[(size_t)g * mm + (size_t)i * m]; for (int j = 0; j < m; j++) yb[j] = clip(xb[j] - cs[j]); }
            else for (int j = 0; j < m; j++) yb[j] = clip(xb[j]);
            yb[i] = 0.0;
          }
        }
        yr[0] = clip(xr[0]);
        if (erow) for (int c = 0; c < n1; c++) yr[c] = 0.0;
        else if (elim) for (int c = 1; c < n1; c++) if (elim[c - 1]) yr[c] = 0.0;
        if (!moments) continue;
        for (int b = 0; b < m; b++) {
          const int g = usig2[(size_t)a * m + b];
          if (g < 0) continue;
          const double *yb = yr + 1 + (size_t)b * m;
          if (b == a) Gdsig[(size_t)g * m + i] += yb[i];
          else { double *gs = &Gsig[(size_t)g * mm + (size_t)i * m]; for (int j = 0; j < m; j++) gs[j] += yb[j]; }
        }
      }
    if (moments) moments_from_groups();
  }

  double reg_value(const CPCut &c) const
  {
    const double *p = &Pag[(size_t)c.s * m], *w = &Wag[(size_t)c.s * m * m];
    double v = -c.h;
    for (int q = c.t0; q < c.t1; q++) {
      const CPTerm &x = rterms[q];
      v += x.c * (x.j < 0 ? p[x.i] : w[(size_t)x.i * m + x.j]);
    }
    return v;
  }

  double cc_value(const CCCut &c) const
  {
    const size_t mm = (size_t)m * m;
    double v = -c.h;
    for (int q = c.t0; q < c.t1; q++) {
      const CCTerm &x = cterms[q];
      if (x.s < 0) v += x.c * Pcl[(size_t)x.r * m + x.a];
      else v += x.c * Mcl[((size_t)x.r * K + x.s) * mm + (size_t)x.a * m + x.b];
    }
    return v;
  }

  void hpass()
  {
    const size_t mm = (size_t)m * m;
    for (size_t t = 0; t < rcuts.size(); t++) {
      const CPCut &c = rcuts[t];
      const double v = reg_value(c);
      if (rnu[t] == 0.0 && v <= 0.0) continue;
      const double nn = std::max(0.0, rnu[t] + v / c.g2), d = nn - rnu[t];
      if (d == 0.0) continue;
      rnu[t] = nn;
      for (const auto &o : ovl_rr[c.s]) {
        double *p = &Pag[(size_t)o.s2 * m], *w = &Wag[(size_t)o.s2 * mm];
        for (int q = c.t0; q < c.t1; q++) {
          const CPTerm &x = rterms[q];
          if (x.j < 0) p[x.i] -= d * x.c * o.fk;
          else if (o.fkk > 0) w[(size_t)x.i * m + x.j] -= d * x.c * o.fkk;
        }
      }
      if (has_cc) {
        const auto &orc = ovl_rc[c.s];
        for (int q = c.t0; q < c.t1; q++) {
          const CPTerm &x = rterms[q];
          if (x.j < 0) {
            for (const auto &rk : orc) Pcl[(size_t)rk.first * m + x.i] -= d * x.c * rk.second;
          } else {
            for (const auto &rk1 : orc)
              for (const auto &rk2 : orc) {
                const double mult = (rk1.first == rk2.first) ? 0.5 * rk1.second * (rk1.second - 1)
                                                             : 0.5 * rk1.second * rk2.second;
                if (mult > 0.0)
                  Mcl[((size_t)rk1.first * K + rk2.first) * mm + (size_t)x.i * m + x.j] -= d * x.c * mult;
              }
          }
        }
      }
      for (int q = c.t0; q < c.t1; q++) {
        const CPTerm &x = rterms[q];
        if (x.j < 0) CPs[(size_t)c.s * m + x.i] += d * x.c;
        else CWs[(size_t)c.s * mm + (size_t)x.i * m + x.j] += d * x.c;
      }
    }
    for (size_t t = 0; t < ccuts.size(); t++) {
      const CCCut &c = ccuts[t];
      const double v = cc_value(c);
      if (cnu[t] == 0.0 && v <= 0.0) continue;
      const double nn = std::max(0.0, cnu[t] + v / c.g2), d = nn - cnu[t];
      if (d == 0.0) continue;
      cnu[t] = nn;
      for (int q = c.t0; q < c.t1; q++) {
        const CCTerm &x = cterms[q];
        if (x.s < 0) {
          const double sz = (double)cloc[x.r].size();
          Pcl[(size_t)x.r * m + x.a] -= d * x.c * sz;
          CPcl[(size_t)x.r * m + x.a] += d * x.c;
          if (has_reg)
            for (const auto &sk : ovl_cr[x.r]) Pag[(size_t)sk.first * m + x.a] -= d * x.c * sk.second;
        } else {
          const double sz1 = (double)cloc[x.r].size(), sz2 = (double)cloc[x.s].size();
          const double mult_self = (x.r == x.s) ? 0.5 * sz1 * (sz1 - 1.0) : 0.5 * sz1 * sz2;
          Mcl[((size_t)x.r * K + x.s) * mm + (size_t)x.a * m + x.b] -= d * x.c * mult_self;
          CWcl[((size_t)x.r * K + x.s) * mm + (size_t)x.a * m + x.b] += d * x.c;
          if (has_reg)
            for (const auto &o : ovl_crr[(size_t)x.r * K + x.s]) {
              const double mult = (x.r == x.s) ? 0.5 * o.kr * (o.kr - 1.0) : 0.5 * o.kr * o.ks;
              if (mult > 0.0) Wag[(size_t)o.s * mm + (size_t)x.a * m + x.b] -= d * x.c * mult;
            }
        }
      }
    }
  }

  int separate_reg_tri(int kmax)
  {
    if (!has_reg || kmax <= 0 || m < 3) return 0;
    const size_t mm = (size_t)m * m;
    std::vector<std::pair<double, Cut>> found;
    for (int s = 0; s < R; s++) {
      const double *p = &Pag[(size_t)s * m], *W = &Wag[(size_t)s * mm];
      for (int i = 0; i < m; i++) {
        const double pi = p[i];
        const double *Wi = W + (size_t)i * m;
        for (int j = i + 1; j < m; j++) {
          const double pj = p[j], wij = Wi[j];
          const double *Wj = W + (size_t)j * m;
          for (int k = j + 1; k < m; k++) {
            const double pk = p[k], wik = Wi[k], wjk = Wj[k];
            const double v0 = wij + wik - wjk - pi;
            const double v1 = wij + wjk - wik - pj;
            const double v2 = wik + wjk - wij - pk;
            const double v3 = pi + pj + pk - wij - wik - wjk - 1.0;
            if (v0 > 1e-4) found.push_back({v0, Cut::make_tri(0, i, j, k, s)});
            if (v1 > 1e-4) found.push_back({v1, Cut::make_tri(1, i, j, k, s)});
            if (v2 > 1e-4) found.push_back({v2, Cut::make_tri(2, i, j, k, s)});
            if (v3 > 1e-4) found.push_back({v3, Cut::make_tri(3, i, j, k, s)});
          }
        }
      }
    }
    if (found.empty()) return 0;
    const size_t want = std::min(found.size(), (size_t)kmax + rcuts.size());
    std::partial_sort(found.begin(), found.begin() + want, found.end(),
                      [](const auto &u, const auto &w) { return u.first > w.first; });
    int added = 0;
    for (size_t q = 0; q < want && added < kmax; q++)
      if (add_reg_cut(found[q].second)) added++;
    return added;
  }

  // Scalable O(trials * m) coordinate-descent separator for single-region 5-point hypermetrics
  int separate_reg_pent(int kmax)
  {
    if (!has_reg || kmax <= 0 || m < 5) return 0;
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
    const size_t want = std::min(found.size(), (size_t)kmax + rcuts.size());
    std::partial_sort(found.begin(), found.begin() + want, found.end(),
                      [](const R5Cand &a, const R5Cand &b) { return a.v > b.v; });
    int added = 0;
    for (size_t q = 0; q < want && added < kmax; q++)
      if (add_reg_cut(Cut::make_reg5(found[q].smask, found[q].fac, found[q].s))) added++;
    return added;
  }

  // Mixed cross-cluster triangles (filtered by fractional cluster marginals so m=80 is <0.2s)
  int separate_cc_tri(int kmax)
  {
    if (!has_cc || kmax <= 0 || m < 3) return 0;
    const size_t mm = (size_t)m * m;
    // Active clusters per facility: skip nearly integral (p <= 0.002 or p >= 0.998) when m > 35
    std::vector<std::vector<int>> fcls(m);
    const double eps = (m > 35) ? 0.005 : 0.0;
    for (int a = 0; a < m; a++)
      for (int r = 0; r < K; r++) {
        const double p = Pcl[(size_t)r * m + a];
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
            const double p1 = Pcl[(size_t)r1 * m + a1];
            for (int r2 : fcls[a2]) {
              const double p2 = Pcl[(size_t)r2 * m + a2];
              const double m12 = Mcl[((size_t)r1 * K + r2) * mm + (size_t)a1 * m + a2];
              for (int r3 : fcls[a3]) {
                if (r1 == r2 && r2 == r3) continue;   // mixed-only
                const double p3 = Pcl[(size_t)r3 * m + a3];
                const double m13 = Mcl[((size_t)r1 * K + r3) * mm + (size_t)a1 * m + a3];
                const double m23 = Mcl[((size_t)r2 * K + r3) * mm + (size_t)a2 * m + a3];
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
    const size_t want = std::min(found.size(), (size_t)kmax + ccuts.size());
    std::partial_sort(found.begin(), found.begin() + want, found.end(),
                      [](const C3 &a, const C3 &b) { return a.v > b.v; });
    int added = 0;
    for (size_t q = 0; q < want && added < kmax; q++)
      if (add_cc_cut(Cut::make_cc_tri(found[q].t, found[q].cl, found[q].f))) added++;
    return added;
  }

  // Cross-cluster 5-point pentagonal/K5 hypermetrics via randomized coordinate descent on Km x Km C-matrix
  int separate_cc_pent(int kmax)
  {
    if (!has_cc || kmax <= 0 || m < 5) return 0;
    const int N = K * m;
    const size_t mm = (size_t)m * m;
    auto getM = [&](int r, int a, int s, int b) -> double {
      if (a < b) return Mcl[((size_t)r * K + s) * mm + (size_t)a * m + b];
      return Mcl[((size_t)s * K + r) * mm + (size_t)b * m + a];
    };
    std::vector<double> Cmat((size_t)N * N, 0.0);
    for (int u = 0; u < N; u++) {
      const int r = u / m, a = u % m;
      const double pr = Pcl[(size_t)r * m + a];
      for (int v = u + 1; v < N; v++) {
        const int s = v / m, b = v % m;
        if (a == b) continue;
        const double val = 4.0 * getM(r, a, s, b) - 2.0 * pr - 2.0 * Pcl[(size_t)s * m + b] + 1.0;
        Cmat[(size_t)u * N + v] = Cmat[(size_t)v * N + u] = val;
      }
    }
    std::vector<int> act;
    for (int r = 0; r < K; r++)
      for (int a = 0; a < m; a++) {
        const double p = Pcl[(size_t)r * m + a];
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
      if (add_cc_cut(Cut::make_cc5(c.smask, c.cl, c.f))) added++;
    }
    return added;
  }

  void separate_all(int k_tri, int k_reg5, int k_cc3, int k_cc5)
  {
    const double t0 = CutProjector::tcpu();
    if (k_tri > 0) separate_reg_tri(k_tri);
    if (k_reg5 > 0) separate_reg_pent(k_reg5);
    if (k_cc3 > 0) separate_cc_tri(k_cc3);
    if (k_cc5 > 0) separate_cc_pent(k_cc5);
    n_sep++;
    t_sep += CutProjector::tcpu() - t0;
  }

  void project(const double *X, double *Y, double beta, const unsigned char *elim, int it) override
  {
    if ((!init_rmu.empty() || !init_cmu.empty()) && init_scale > 0) {
      for (size_t t = 0; t < rnu.size() && t < init_rmu.size(); t++)
        rnu[t] = std::max(0.0, init_rmu[t] / (init_scale * beta));
      for (size_t t = 0; t < cnu.size() && t < init_cmu.size(); t++)
        cnu[t] = std::max(0.0, init_cmu[t] / (init_scale * beta));
      init_rmu.clear(); init_cmu.clear();
      beta_last = beta;
    }
    if (beta_last > 0 && beta != beta_last) {
      const double ratio = beta_last / beta;
      for (double &v : rnu) v *= ratio;
      for (double &v : cnu) v *= ratio;
    }
    beta_last = beta;
    const bool separating = sep_every > 0 && it % sep_every == 0 &&
                            (sep_tri > 0 || sep_reg5 > 0 || sep_cc_tri > 0 || sep_cc5 > 0);
    double t0 = CutProjector::tcpu(), t1;
    rebuild_sums();
    pstep(X, Y, elim, sweeps <= 0, sweeps > 0 || separating);
    t1 = CutProjector::tcpu(); t_p += t1 - t0; t0 = t1; n_p++;
    for (int k = 0; k < sweeps; k++) {
      for (int p = 0; p < passes; p++) hpass();
      t1 = CutProjector::tcpu(); t_h += t1 - t0; t0 = t1; n_h += passes;
      const bool last = (k == sweeps - 1);
      pstep(X, Y, elim, last, !last || separating);
      t1 = CutProjector::tcpu(); t_p += t1 - t0; t0 = t1; n_p++;
    }
    if (separating) separate_all(sep_tri, sep_reg5, sep_cc_tri, sep_cc5);
  }

  bool dense_term(long double f, const std::vector<double> &rnuv, const std::vector<double> &cnuv,
                  double *L, double &abs_add, double &hsum) const
  {
    const size_t mm = (size_t)m * m;
    std::vector<long double> cp_r((size_t)R * m, 0.0L), cw_r((size_t)R * mm, 0.0L);
    std::vector<long double> cp_c((size_t)K * m, 0.0L), cw_c((size_t)K * K * mm, 0.0L);
    std::vector<char> ract(R, 0), cact(K, 0);
    long double hs = 0, hab = 0, ab = 0;
    bool any = false;
    for (size_t t = 0; t < rcuts.size(); t++) {
      if (!(rnuv[t] > 0.0)) continue;
      any = true;
      const CPCut &c = rcuts[t];
      ract[c.s] = 1;
      const long double mu = f * (long double)rnuv[t];
      for (int q = c.t0; q < c.t1; q++) {
        const CPTerm &x = rterms[q];
        if (x.j < 0) cp_r[(size_t)c.s * m + x.i] += mu * x.c;
        else cw_r[(size_t)c.s * mm + (size_t)x.i * m + x.j] += mu * x.c;
      }
      hs += mu * c.h; hab += fabsl(mu * c.h); ab += fabsl(mu) * c.absrow;
    }
    for (size_t t = 0; t < ccuts.size(); t++) {
      if (!(cnuv[t] > 0.0)) continue;
      any = true;
      const CCCut &c = ccuts[t];
      const long double mu = f * (long double)cnuv[t];
      for (int q = c.t0; q < c.t1; q++) {
        const CCTerm &x = cterms[q];
        cact[x.r] = 1;
        if (x.s < 0) cp_c[(size_t)x.r * m + x.a] += mu * x.c;
        else { cact[x.s] = 1; cw_c[((size_t)x.r * K + x.s) * mm + (size_t)x.a * m + x.b] += mu * x.c; }
      }
      hs += mu * c.h; hab += fabsl(mu * c.h); ab += fabsl(mu) * c.absrow;
    }
    abs_add = (double)ab * (1.0 + 1e-12);
    hsum = (double)hs;
    hsum = nextafter(hsum + 4.0 * (DBL_EPSILON / 2) * (double)hab + DBL_TRUE_MIN, HUGE_VAL);
    if (!any) { hsum = 0; abs_add = 0; return false; }

    const size_t ns = usigs.size();
    std::vector<std::vector<double>> Cg(ns), Dg(ns);
    std::vector<char> sact(ns, 0);
    std::vector<long double> cs(mm), ds(m);
    for (size_t g = 0; g < ns; g++) {
      const USig &u = usigs[g];
      bool act = (has_cc && u.r >= 0 && u.s >= 0 && (cact[u.r] || cact[u.s]));
      if (!act && has_reg) for (int s : u.regs) if (ract[s]) { act = true; break; }
      if (!act) continue;
      sact[g] = 1;
      std::fill(cs.begin(), cs.end(), 0.0L); std::fill(ds.begin(), ds.end(), 0.0L);
      if (has_reg) {
        for (int s : u.regs) {
          if (!ract[s]) continue;
          for (int i = 0; i < m; i++) {
            ds[i] += cp_r[(size_t)s * m + i];
            for (int j = i + 1; j < m; j++) {
              const long double v = 0.5L * cw_r[(size_t)s * mm + (size_t)i * m + j];
              cs[(size_t)i * m + j] += v; cs[(size_t)j * m + i] += v;
            }
          }
        }
      }
      if (has_cc && u.r >= 0 && u.s >= 0) {
        if (u.r == u.s) for (int i = 0; i < m; i++) ds[i] += cp_c[(size_t)u.r * m + i];
        const long double *cw_rs = &cw_c[((size_t)u.r * K + u.s) * mm];
        const long double *cw_sr = &cw_c[((size_t)u.s * K + u.r) * mm];
        for (int a = 0; a < m; a++)
          for (int b = a + 1; b < m; b++) {
            cs[(size_t)a * m + b] += 0.5L * cw_rs[(size_t)a * m + b];
            cs[(size_t)b * m + a] += 0.5L * cw_sr[(size_t)a * m + b];
          }
      }
      Dg[g].resize(m); Cg[g].resize(mm);
      for (int i = 0; i < m; i++) Dg[g][i] = (double)ds[i];
      for (size_t idx = 0; idx < mm; idx++) Cg[g][idx] = (double)cs[idx];
    }
    if (side == 1) {
      const size_t sm = (size_t)m;
      for (int i = 0; i < m; i++)
        for (int a = 0; a < m; a++) {
          double *lr = L + (1 + (size_t)i * m + a) * n1;
          for (int b = 0; b < m; b++) {
            const int g = usig2[(size_t)a * m + b];
            if (g < 0 || !sact[g]) continue;
            double *lc = lr + 1 + b;
            if (b == a) lc[i * sm] += Dg[g][i];
            else { const double *cg = &Cg[g][(size_t)i * m]; for (int j = 0; j < m; j++) if (j != i) lc[j * sm] += cg[j]; }
          }
        }
      return true;
    }
    for (int a = 0; a < m; a++)
      for (int i = 0; i < m; i++) {
        double *lr = L + (1 + (size_t)a * m + i) * n1;
        for (int b = 0; b < m; b++) {
          const int g = usig2[(size_t)a * m + b];
          if (g < 0 || !sact[g]) continue;
          double *lb = lr + 1 + (size_t)b * m;
          if (b == a) lb[i] += Dg[g][i];
          else { const double *cg = &Cg[g][(size_t)i * m]; for (int j = 0; j < m; j++) if (j != i) lb[j] += cg[j]; }
        }
      }
    return true;
  }

  bool cert_term(double scale, double beta, double *Ladd, double &abs_add, double &hsum) override
  {
    return dense_term((long double)scale * (long double)beta, rnu, cnu, Ladd, abs_add, hsum);
  }
  void snapshot(int slot, double scale, double beta) override
  {
    if (slot < 0 || slot > 1) return;
    snap_rnu[slot] = rnu; snap_cnu[slot] = cnu;
    snap_f[slot] = (long double)scale * (long double)beta; snapped[slot] = true;
  }
  int cert_term_at(int slot, double *Ladd, double &abs_add, double &hsum) override
  {
    if (slot < 0 || slot > 1 || !snapped[slot]) return -1;
    std::vector<double> vr = snap_rnu[slot]; vr.resize(rcuts.size(), 0.0);
    std::vector<double> vc = snap_cnu[slot]; vc.resize(ccuts.size(), 0.0);
    return dense_term(snap_f[slot], vr, vc, Ladd, abs_add, hsum) ? 1 : 0;
  }
  void extrap(int op, double gamma) override
  {
    const double b = beta_last > 0 ? beta_last : 1.0;
    if (op == 0) {
      ex_rck.resize(rnu.size()); for (size_t t = 0; t < rnu.size(); t++) ex_rck[t] = b * rnu[t];
      ex_cck.resize(cnu.size()); for (size_t t = 0; t < cnu.size(); t++) ex_cck[t] = b * cnu[t];
      ex_ck_set = true;
    } else if (op == 1) {
      ex_rsg.resize(rnu.size()); for (size_t t = 0; t < rnu.size(); t++) ex_rsg[t] = b * rnu[t];
      ex_csg.resize(cnu.size()); for (size_t t = 0; t < cnu.size(); t++) ex_csg[t] = b * cnu[t];
      ex_sg_set = true;
      if (!ex_ck_set) return;
      for (size_t t = 0; t < rnu.size(); t++) {
        const double c = t < ex_rck.size() ? ex_rck[t] : 0.0, v = b * rnu[t];
        rnu[t] = std::max(0.0, v + gamma * (v - c)) / b;
      }
      for (size_t t = 0; t < cnu.size(); t++) {
        const double c = t < ex_cck.size() ? ex_cck[t] : 0.0, v = b * cnu[t];
        cnu[t] = std::max(0.0, v + gamma * (v - c)) / b;
      }
      rebuild_sums();
    } else if (op == 2 && ex_sg_set) {
      for (size_t t = 0; t < rnu.size(); t++) rnu[t] = (t < ex_rsg.size() ? ex_rsg[t] : 0.0) / b;
      for (size_t t = 0; t < cnu.size(); t++) cnu[t] = (t < ex_csg.size() ? ex_csg[t] : 0.0) / b;
      rebuild_sums();
    }
  }
  bool stop(int it, double best) override { return stopper.stop(it, best); }

  std::string trace() const override
  {
    int ar = 0, ac = 0;
    for (double v : rnu) ar += v > 0.0;
    for (double v : cnu) ac += v > 0.0;
    char buf[256];
    snprintf(buf, sizeof buf, "ext_cuts reg %zu(%d) cc %zu(%d) | ms pstep %.2f hpass %.2f | sep %d (%.1f s)",
             rcuts.size(), ar, ccuts.size(), ac, n_p ? 1e3 * t_p / n_p : 0.0,
             n_h ? 1e3 * t_h / n_h : 0.0, n_sep, t_sep);
    return buf;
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
    if (!std::isfinite(c.mu) || c.mu < 0 || c.region < 0 || c.region >= nr) return false;
    for (size_t x = 4; x < t.size(); x++) c.mem.push_back(atoi(t[x].c_str()));
    p.cuts.push_back(c);
  }
  return true;
}

DNNResult dnn_pool_bound(MAT *A, MAT *B, MAT *C, double shift, double cutoff,
                         const DNNParams &par, const std::vector<int> &free_orig, int n_orig,
                         const DNNCutParams &cp, const DNNWarm *start, DNNWarm *save,
                         int *kept, int *dropped)
{
  const int m = A->m, n1 = m * m + 1;
  const Lift lift = {m, cp.side};
  std::vector<Region> regions;
  std::vector<Cut> cuts;
  int nd = 0, nk = 0;
  if (cp.pool_in && cp.other_orig)
    nk = remap_pool(*cp.pool_in, free_orig, n_orig, cp, regions, cuts, nd);
  if (kept) *kept = nk;
  if (dropped) *dropped = nd;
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
    p.L_add = L.data();
    p.L_add_abs = abs_add;
    if (cp.rc_frozen_nodes > 0 && start && p.warm_primal && p.time_limit <= 0) {
      // For a permutation each triangle contributes at most three diagonals, three
      // symmetric pairs (two halves each), and one constant (5-point hypermetrics:
      // up to 5 diagonals, 10 pairs, h <= 3). Bound assembly error generously.
      long double sum = 0;
      bool any_ext = false;
      for (const Cut &c : cuts) { sum += c.mu; if (c.is_ext()) any_ext = true; }
      const double err = (any_ext ? 64.0 : 16.0) * DBL_EPSILON * (cuts.size() + 2.0) * sum;
      if (std::isfinite(err) && std::isfinite(hsum)) {
        frozen = {cp.rc_frozen_nodes, shift, hsum, err};
        p.frozen_rc = &frozen;
      }
    }
  }
  DNNResult r = dnn_bound(A, B, C, shift - hsum, cutoff, p, start, save);
  if (cp.pool_out && cp.other_orig) export_pool(cuts, regions, free_orig, *cp.other_orig, cp.side, *cp.pool_out);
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
  out.nregions = 0;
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
  std::vector<std::vector<int>> clusters = resolve_clusters(cp, A, B, free_orig, n_orig);
  out.nregions = (int)regions.size();
  if (regions.empty() && clusters.size() < 2) return out;
  std::vector<Cut> cuts;
  const bool inherited = cp.pool_in && !cp.pool_in->cuts.empty() && cp.other_orig;
  if (inherited) {
    int dropped = 0;
    remap_pool(*cp.pool_in, free_orig, n_orig, cp, regions, cuts, dropped);
  }
  out.nregions = (int)regions.size();
  bool inherited_ext = false;
  for (const Cut &c : cuts) if (c.is_ext()) { inherited_ext = true; break; }
  const bool want_cc = !clusters.empty() && (cp.cc_tri > 0 || cp.cc_pent > 0);
  const bool use_ext = inherited_ext || cp.reg_pent > 0 || want_cc;

  DNNParams par = base;
  par.L_add = NULL; par.L_add_abs = 0;
  par.max_iter = cp.cp_iters > 0 ? cp.cp_iters : std::max(1, cp.rounds * cp.iters + std::max(0, cp.freeze_iters));
  par.hopeless_after = 0; par.hopeless_gap_ratio = 0;
  par.warm_primal = cp.warm_primal;
  par.warm_basis = cp.warm_basis ? 1 : 0;
  par.save_basis = 0;   // children never store Xs
  if (cuts.empty() || !cp.warm_primal) par.rc_probe_nodes = 0;
  par.cut_round = 1;
  if (cp.cp_wc_gap > 0 && std::isfinite(cutoff) && cutoff - first_lb < cp.cp_wc_gap) par.cut_round = 2;
  if (cp.cp_wc_deficit > 0 && std::isfinite(cutoff) && std::isfinite(first_lb) && std::isfinite(first_primal) &&
      first_lb - first_primal < cp.cp_wc_deficit * std::max(1.0, fabs(cutoff))) par.cut_round = 2;
  if (cp.verbose)
    printf("cp phase start: shortfall %.1f, first-solve deficit (lb - primal) %.1f: penalty factor %s\n", cutoff - first_lb,
           first_lb - first_primal, par.cut_round == 2 ? "w (kept)" : "wc if set");
  par.cp_extrap = cp.cp_extrap; par.cp_extrap_gamma = cp.cp_extrap_gamma;
  par.cp_extrap_guard = cp.cp_extrap_guard; par.cp_extrap_mode = cp.cp_extrap_mode;

  if (!use_ext) {
    CutProjector pj(m, regions, cuts, cp.side);
    pj.sweeps = std::max(1, cp.cp_sweeps); pj.passes = std::max(1, cp.cp_passes);
    {
      const int R = (int)regions.size();
      std::vector<double> Pm((size_t)R * m, 0.0), Wm((size_t)R * mm, 0.0);
      std::vector<std::vector<double>> P, WW;
      aggregate_all(regions, warm->Y, lift, n1, P, WW);
      for (int s = 0; s < R; s++) {
        std::copy(P[s].begin(), P[s].end(), Pm.begin() + (size_t)s * m);
        std::copy(WW[s].begin(), WW[s].end(), Wm.begin() + s * mm);
      }
      pj.sep_k = std::max(0, cp.kcuts);
      if (pj.sep_k > 0) pj.separate(Pm, Wm);
    }
    if (pj.cuts.empty()) {
      if (cp.pool_out && cp.other_orig) *cp.pool_out = DNNPool();
      out.cpu = CutProjector::tcpu() - t0;
      return out;
    }
    if (inherited) {
      pj.init_scale = cp_lifted_scale(A, B, C, m);
      pj.init_mu.assign(pj.cuts.size(), 0.0);
      for (size_t t = 0; t < pj.cuts.size(); t++) pj.init_mu[t] = std::max(0.0, pj.pool[pj.cuts[t].src].mu);
    }
    pj.sep_every = std::max(0, cp.cp_every); pj.sep_k = std::max(0, cp.cp_k);
    pj.stopper.configure(cp, m, cutoff, first_lb);
    pj.diagnostics = par.verbose;
    par.ycuts = &pj;
    // In-place warm start/save avoids a 600 MB DNNWarm copy at m = 80 (dnn_bound reads start before modifying save).
    DNNResult res = dnn_bound(A, B, C, shift, cutoff, par, warm, warm);
    if (res.status == DNN_ERROR && res.iterations == 0) {
      fprintf(stderr, "dnn_cut_cp: dnn_bound refused the CP solve\n");
      out.status = DNN_ERROR;
      out.cpu = CutProjector::tcpu() - t0;
      return out;
    }
    out.iterations = res.iterations;
    out.probes = res.probes;
    out.rounds = pj.n_sep;
    out.best_lb = std::max(first_lb, res.lb);
    out.stalled = pj.stopper.stalled ? 1 : 0;
    out.gaveup = pj.stopper.gaveup ? 1 : 0;
    out.status = out.best_lb > cutoff ? DNN_FATHOMED : res.status;
    out.hist = pj.stopper.best_hist;
    for (double v : pj.nu) out.active += v > 0;
    if (cp.pool_out && cp.other_orig && out.status != DNN_FATHOMED) {
      *cp.pool_out = DNNPool();
      if ((inherited || res.lb > first_lb) && warm->scale > 0) {
        const long double f = (long double)warm->scale * (long double)pj.beta_last;
        std::vector<Cut> ex;
        for (size_t t = 0; t < pj.cuts.size(); t++) {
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
      }
    }
    out.cpu = CutProjector::tcpu() - t0;
    if (cp.verbose)
      printf("cp phase  lb %.4f (first %.4f)  status %s  iters %d  separations %d  pool %zu  active %d  stalled %d  gaveup %d  cpu %.1f\n",
             out.best_lb, first_lb, dnn_status_name(out.status), out.iterations, out.rounds, pj.cuts.size(), out.active,
             out.stalled, out.gaveup, out.cpu);
    return out;
  }

  // Extended path: regional triangles + optional regional 5-point hypermetrics + cross-cluster cuts
  ExtendedCutProjector pj(m, regions, clusters, cp.side);
  pj.sweeps = std::max(1, cp.cp_sweeps); pj.passes = std::max(1, cp.cp_passes);
  // Map inherited cuts into rpool (single-region) or cpool (cross-cluster)
  if (!cuts.empty()) {
    std::map<std::vector<int>, int> cl_lookup;
    for (int r = 0; r < (int)clusters.size(); r++) cl_lookup[clusters[r]] = r;
    for (const Cut &c : cuts) {
      if (!c.is_cc()) {
        pj.add_reg_cut(c, c.mu);
      } else if (pj.has_cc) {
        Cut mc = c;
        bool ok = true;
        for (int p = 0; p < mc.k; p++) {
          auto it = cl_lookup.find(regions[c.cls[p]].loc);
          if (it == cl_lookup.end()) { ok = false; break; }
          mc.cls[p] = it->second;
        }
        if (ok) { mc.s = mc.cls[0]; pj.add_cc_cut(mc, mc.mu); }
      }
    }
  }
  pj.aggregate_from_Y(warm->Y.data());
  pj.separate_all(std::max(0, cp.kcuts), std::max(0, cp.reg_pent),
                  want_cc ? std::max(0, cp.cc_tri) : 0, want_cc ? std::max(0, cp.cc_pent) : 0);
  if (pj.total_cuts() == 0) {
    if (cp.pool_out && cp.other_orig) *cp.pool_out = DNNPool();
    out.cpu = CutProjector::tcpu() - t0;
    return out;
  }
  if (inherited) pj.init_scale = cp_lifted_scale(A, B, C, m);
  pj.sep_every = std::max(0, cp.cp_every);
  pj.sep_tri = std::max(0, cp.cp_k);
  pj.sep_reg5 = std::max(0, cp.reg_pent);
  pj.sep_cc_tri = want_cc ? std::max(0, cp.cc_tri) : 0;
  pj.sep_cc5 = want_cc ? std::max(0, cp.cc_pent) : 0;
  pj.stopper.configure(cp, m, cutoff, first_lb);
  pj.diagnostics = par.verbose;
  par.ycuts = &pj;
  DNNResult res = dnn_bound(A, B, C, shift, cutoff, par, warm, warm);
  if (res.status == DNN_ERROR && res.iterations == 0) {
    fprintf(stderr, "dnn_cut_cp: dnn_bound refused the CP solve\n");
    out.status = DNN_ERROR;
    out.cpu = CutProjector::tcpu() - t0;
    return out;
  }
  out.iterations = res.iterations;
  out.probes = res.probes;
  out.rounds = pj.n_sep;
  out.best_lb = std::max(first_lb, res.lb);
  out.stalled = pj.stopper.stalled ? 1 : 0;
  out.gaveup = pj.stopper.gaveup ? 1 : 0;
  out.status = out.best_lb > cutoff ? DNN_FATHOMED : res.status;
  out.hist = pj.stopper.best_hist;
  for (double v : pj.rnu) out.active += v > 0;
  for (double v : pj.cnu) out.active += v > 0;
  if (cp.pool_out && cp.other_orig && out.status != DNN_FATHOMED) {
    *cp.pool_out = DNNPool();
    if ((inherited || res.lb > first_lb) && warm->scale > 0) {
      const long double f = (long double)warm->scale * (long double)pj.beta_last;
      std::vector<Region> exp_reg = regions;
      std::vector<int> cl_to_exp(clusters.size(), -1);
      for (size_t r = 0; r < clusters.size(); r++) {
        size_t idx = 0;
        while (idx < exp_reg.size() && exp_reg[idx].loc != clusters[r]) idx++;
        if (idx == exp_reg.size()) exp_reg.push_back({"cl" + std::to_string(r), clusters[r]});
        cl_to_exp[r] = (int)idx;
      }
      std::vector<Cut> ex;
      for (size_t t = 0; t < pj.rcuts.size(); t++) {
        Cut c = pj.rpool[pj.rcuts[t].src];
        c.mu = (double)(f * (long double)pj.rnu[t]);
        if (c.mu > 0) ex.push_back(c);
      }
      for (size_t t = 0; t < pj.ccuts.size(); t++) {
        Cut c = pj.cpool[pj.ccuts[t].src];
        c.mu = (double)(f * (long double)pj.cnu[t]);
        if (c.mu > 0) {
          for (int p = 0; p < c.k; p++) c.cls[p] = cl_to_exp[c.cls[p]];
          c.s = c.cls[0];
          ex.push_back(c);
        }
      }
      if (cp.pool_check > 0 && !ex.empty()) {
        std::vector<double> L(nn, 0.0);
        double abs_add = 0, hsum = 0;
        assemble(ex, exp_reg, lift, n1, L, abs_add, hsum);
        const double w = check_term(L, hsum, m, cp.pool_check, 24680u);
        if (w > 1e-7 * (1 + fabs(hsum))) {
          fprintf(stderr, "dnn_cut_cp: the pool term is positive (%g) at a permutation\n", w); abort(); }
      }
      export_pool(ex, exp_reg, free_orig, *cp.other_orig, cp.side, *cp.pool_out);
    }
  }
  out.cpu = CutProjector::tcpu() - t0;
  if (cp.verbose)
    printf("cp phase  lb %.4f (first %.4f)  status %s  iters %d  separations %d  pool %zu  active %d  stalled %d  gaveup %d  cpu %.1f\n",
           out.best_lb, first_lb, dnn_status_name(out.status), out.iterations, out.rounds, pj.total_cuts(), out.active,
           out.stalled, out.gaveup, out.cpu);
  return out;
}
