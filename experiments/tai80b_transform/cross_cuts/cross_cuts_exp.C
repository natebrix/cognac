// cross_cuts_exp.C: Standalone rigorously-certified cutting-plane lab for tai*b
// Track 1: Cross-Cluster (Mixed-Region) Triangles, 5-Point Pentagonal & K5 Odd-Clique
// Cuts, and 2-D Regions + Higher Cut Cap (line4 + top at 100:2500).
//
// Links against latest/*.o and uses DNNYCuts directly inside real dnn_bound()
// so EVERY reported lower bound is 100% certified by Cognac's Cholesky + GL certifier.

#include <algorithm>
#include <array>
#include <cassert>
#include <cfloat>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <fstream>
#include <map>
#include <numeric>
#include <random>
#include <set>
#include <sstream>
#include <string>
#include <tuple>
#include <unordered_set>
#include <utility>
#include <vector>

#include "dnn.h"
#include "dnncut.h"
#include "qap.h"
#include "util.h"

namespace {

static double tcpu() {
  timespec ts;
  clock_gettime(CLOCK_THREAD_CPUTIME_ID, &ts);
  return ts.tv_sec + 1e-9 * ts.tv_nsec;
}

// ============================================================================
// 1. Cut family types and exact algebraic constructors
// ============================================================================

enum CutFamily {
  FAM_REG_TRI = 0,
  FAM_REG_PENT32 = 1,
  FAM_REG_PENT41 = 2,
  FAM_REG_K5_50 = 3,
  FAM_REG_K5_12 = 4,
  FAM_REG_K5_34 = 5,
  FAM_CC_TRI_SAME = 6,
  FAM_CC_TRI_21 = 7,
  FAM_CC_TRI_3D = 8,
  FAM_CC_PENT32 = 9,
  FAM_CC_PENT41 = 10,
  FAM_CC_K5_50 = 11,
  FAM_CC_K5_12 = 12,
  FAM_CC_K5_34 = 13,
  FAM_COUNT = 14
};

static const char *family_name(int f) {
  static const char *names[FAM_COUNT] = {
      "reg_tri",    "reg_pent32", "reg_pent41", "reg_k5_50", "reg_k5_12",
      "reg_k5_34",  "cc_tri_same","cc_tri_21",  "cc_tri_3d", "cc_pent32",
      "cc_pent41",  "cc_k5_50",   "cc_k5_12",   "cc_k5_34"};
  return (f >= 0 && f < FAM_COUNT) ? names[f] : "?";
}

// Abstract BQP inequality over k binary variables u_0..u_{k-1}:
//   sum_p lin[p] u_p + sum_{p<q} pair[p,q] u_p u_q <= h
struct BQPCutSpec {
  int k = 0;  // 3 or 5
  std::array<double, 5> lin = {0, 0, 0, 0, 0};
  std::array<std::array<double, 5>, 5> pair = {};
  double h = 0;
  int sub_family = 0;  // 0=tri, 1=pent32, 2=pent41, 3=k5_50, 4=k5_12, 5=k5_34
};

static BQPCutSpec make_tri_spec(int type) {
  BQPCutSpec sp;
  sp.k = 3;
  sp.sub_family = 0;
  if (type == 0) {
    sp.lin[0] = -1;
    sp.pair[0][1] = 1; sp.pair[0][2] = 1; sp.pair[1][2] = -1;
    sp.h = 0;
  } else if (type == 1) {
    sp.lin[1] = -1;
    sp.pair[0][1] = 1; sp.pair[1][2] = 1; sp.pair[0][2] = -1;
    sp.h = 0;
  } else if (type == 2) {
    sp.lin[2] = -1;
    sp.pair[0][2] = 1; sp.pair[1][2] = 1; sp.pair[0][1] = -1;
    sp.h = 0;
  } else {
    sp.lin[0] = 1; sp.lin[1] = 1; sp.lin[2] = 1;
    sp.pair[0][1] = -1; sp.pair[0][2] = -1; sp.pair[1][2] = -1;
    sp.h = 1;
  }
  return sp;
}

// Unified constructor for all 16 +/-1 5-point hypermetric facets of BQP_5:
//   (sum_{p=0}^4 s_p (2 u_p - 1))^2 >= 1
// Normalized so S1 = sum s_p in {1, 3, 5}.
// Yields:
//   sum_p ((s_p * S1 - 1) / 2) u_p + sum_{p<q} (-s_p * s_q) u_p u_q <= (S1^2 - 1) / 8
static BQPCutSpec make_hyper5_spec(std::array<int, 5> s) {
  int S1 = s[0] + s[1] + s[2] + s[3] + s[4];
  if (S1 < 0) {
    for (int p = 0; p < 5; p++) s[p] = -s[p];
    S1 = -S1;
  }
  assert(S1 == 1 || S1 == 3 || S1 == 5);
  BQPCutSpec sp;
  sp.k = 5;
  sp.sub_family = (S1 == 1) ? 1 : (S1 == 3 ? 2 : 3);
  for (int p = 0; p < 5; p++) {
    sp.lin[p] = 0.5 * (s[p] * S1 - 1);
    for (int q = p + 1; q < 5; q++) sp.pair[p][q] = -(double)(s[p] * s[q]);
  }
  sp.h = (double)(S1 * S1 - 1) / 8.0;
  return sp;
}

// Shifted K5 odd-clique: (t - k)(t - k - 1) / 2 >= 0, k in {1, 2, 3}
//   k * sum_p u_p - sum_{p<q} u_p u_q <= k(k+1)/2
// (k=2 coincides with K5_50; k=1 gives h=1; k=3 gives h=6)
static BQPCutSpec make_shifted_k5_spec(int k) {
  assert(k == 1 || k == 2 || k == 3);
  BQPCutSpec sp;
  sp.k = 5;
  sp.sub_family = (k == 1) ? 4 : (k == 2 ? 3 : 5);
  for (int p = 0; p < 5; p++) {
    sp.lin[p] = (double)k;
    for (int q = p + 1; q < 5; q++) sp.pair[p][q] = -1.0;
  }
  sp.h = (double)(k * (k + 1) / 2);
  return sp;
}

// ============================================================================
// 2. Unit Test 1: Exhaustive truth-table verification on ALL binary inputs
// ============================================================================

static void verify_all_inequalities() {
  // (A) All 4 BQP triangles on all 2^3 = 8 binary vectors
  for (int type = 0; type < 4; type++) {
    BQPCutSpec sp = make_tri_spec(type);
    int tight = 0;
    for (int mask = 0; mask < 8; mask++) {
      int u[3] = {(mask >> 0) & 1, (mask >> 1) & 1, (mask >> 2) & 1};
      double lhs = 0;
      for (int p = 0; p < 3; p++) {
        lhs += sp.lin[p] * u[p];
        for (int q = p + 1; q < 3; q++) lhs += sp.pair[p][q] * (u[p] * u[q]);
      }
      double v = lhs - sp.h;
      if (v > 1e-12) {
        fprintf(stderr, "FATAL: triangle type %d violated at mask %d: v=%g\n", type, mask, v);
        abort();
      }
      if (fabs(v) < 1e-12) tight++;
    }
    assert(tight == 6);  // every triangle facet is tight on 6 of 8 binary triples
  }

  // (B) All 16 +/-1 5-point hypermetrics (pentagonal 3+2, 4+1, K5 5+0) on all 2^5 = 32 binary vectors
  int cnt_p32 = 0, cnt_p41 = 0, cnt_k5 = 0;
  for (int smask = 0; smask < 16; smask++) {
    std::array<int, 5> s = {1, (smask & 1) ? 1 : -1, (smask & 2) ? 1 : -1,
                            (smask & 4) ? 1 : -1, (smask & 8) ? 1 : -1};
    BQPCutSpec sp = make_hyper5_spec(s);
    if (sp.sub_family == 1) cnt_p32++;
    else if (sp.sub_family == 2) cnt_p41++;
    else if (sp.sub_family == 3) cnt_k5++;
    int tight = 0;
    for (int mask = 0; mask < 32; mask++) {
      int u[5];
      double x[5];
      for (int p = 0; p < 5; p++) { u[p] = (mask >> p) & 1; x[p] = 2.0 * u[p] - 1.0; }
      double lhs = 0;
      for (int p = 0; p < 5; p++) {
        lhs += sp.lin[p] * u[p];
        for (int q = p + 1; q < 5; q++) lhs += sp.pair[p][q] * (u[p] * u[q]);
      }
      double v = lhs - sp.h;
      // Check against exact algebraic identity: (1 - (sum s_p x_p)^2) / 8
      double sx = 0;
      for (int p = 0; p < 5; p++) sx += s[p] * x[p];
      double v_exact = (1.0 - sx * sx) / 8.0;
      assert(fabs(v - v_exact) < 1e-12);
      // Also check correlation-matrix formula: -0.5 - 0.25 * sum_{p<q} s_p s_q C_pq
      double sc = 0;
      for (int p = 0; p < 5; p++)
        for (int q = p + 1; q < 5; q++) {
          double cpq = 4.0 * (u[p] * u[q]) - 2.0 * u[p] - 2.0 * u[q] + 1.0;
          sc += s[p] * s[q] * cpq;
        }
      double v_corr = -0.5 - 0.25 * sc;
      assert(fabs(v - v_corr) < 1e-12);
      if (v > 1e-12) {
        fprintf(stderr, "FATAL: hyper5 smask %d violated at mask %d: v=%g\n", smask, mask, v);
        abort();
      }
      if (fabs(v) < 1e-12) tight++;
    }
    assert(tight == 20);  // every +/-1 K5 hypermetric is tight on 20 of 32 binary 5-tuples
  }
  assert(cnt_p32 == 10 && cnt_p41 == 5 && cnt_k5 == 1);

  // Also verify correlation formula on random fractional moments (p, M)!
  {
    std::mt19937 rng(12345);
    std::uniform_real_distribution<double> U(0.0, 1.0);
    for (int trial = 0; trial < 50; trial++) {
      double p[5], M[5][5];
      for (int a = 0; a < 5; a++) p[a] = U(rng);
      for (int a = 0; a < 5; a++)
        for (int b = a + 1; b < 5; b++) M[a][b] = M[b][a] = U(rng);
      for (int smask = 0; smask < 16; smask++) {
        std::array<int, 5> s = {1, (smask & 1) ? 1 : -1, (smask & 2) ? 1 : -1,
                                (smask & 4) ? 1 : -1, (smask & 8) ? 1 : -1};
        BQPCutSpec sp = make_hyper5_spec(s);
        double v_spec = -sp.h;
        double sc = 0;
        for (int a = 0; a < 5; a++) {
          v_spec += sp.lin[a] * p[a];
          for (int b = a + 1; b < 5; b++) {
            v_spec += sp.pair[a][b] * M[a][b];
            double cab = 4.0 * M[a][b] - 2.0 * p[a] - 2.0 * p[b] + 1.0;
            sc += s[a] * s[b] * cab;
          }
        }
        double v_corr = -0.5 - 0.25 * sc;
        assert(fabs(v_spec - v_corr) < 1e-12);
      }
    }
  }

  // (C) Shifted K5 cliques (k=1, k=2, k=3) on all 32 binary vectors
  for (int k : {1, 2, 3}) {
    BQPCutSpec sp = make_shifted_k5_spec(k);
    int tight = 0;
    for (int mask = 0; mask < 32; mask++) {
      int u[5], t = 0;
      for (int p = 0; p < 5; p++) { u[p] = (mask >> p) & 1; t += u[p]; }
      double lhs = 0;
      for (int p = 0; p < 5; p++) {
        lhs += sp.lin[p] * u[p];
        for (int q = p + 1; q < 5; q++) lhs += sp.pair[p][q] * (u[p] * u[q]);
      }
      double v = lhs - sp.h;
      double v_exact = -0.5 * (t - k) * (t - k - 1);
      assert(fabs(v - v_exact) < 1e-12);
      if (v > 1e-12) {
        fprintf(stderr, "FATAL: shifted K5 k=%d violated at mask %d: v=%g\n", k, mask, v);
        abort();
      }
      if (fabs(v) < 1e-12) tight++;
    }
    assert(tight > 0);
  }
}

// ============================================================================
// 3. Clustering (UPGMA average-linkage & single-linkage) and region loading
// ============================================================================

struct ClusterPartition {
  int m = 0, K = 0;
  std::vector<int> cl;               // location i -> cluster in [0, K)
  std::vector<std::vector<int>> members;
};

static ClusterPartition cluster_locations(const MAT *A, int K, bool single_linkage = false) {
  const int m = A->m;
  assert(K >= 1 && K <= m);
  // Active clusters: list of member indices
  std::vector<std::vector<int>> cur(m);
  for (int i = 0; i < m; i++) cur[i] = {i};
  // Pairwise symmetric distances on A
  std::vector<std::vector<double>> D(m, std::vector<double>(m, 0.0));
  for (int i = 0; i < m; i++)
    for (int j = 0; j < m; j++)
      D[i][j] = 0.5 * (A->me[i][j] + A->me[j][i]);

  while ((int)cur.size() > K) {
    int bi = -1, bj = -1;
    double best = HUGE_VAL;
    const int nc = (int)cur.size();
    for (int i = 0; i < nc; i++) {
      for (int j = i + 1; j < nc; j++) {
        double d = 0;
        if (single_linkage) {
          d = HUGE_VAL;
          for (int u : cur[i]) for (int v : cur[j]) d = std::min(d, D[u][v]);
        } else {
          double s = 0;
          for (int u : cur[i]) for (int v : cur[j]) s += D[u][v];
          d = s / ((double)cur[i].size() * (double)cur[j].size());
        }
        if (d < best) { best = d; bi = i; bj = j; }
      }
    }
    cur[bi].insert(cur[bi].end(), cur[bj].begin(), cur[bj].end());
    std::sort(cur[bi].begin(), cur[bi].end());
    cur.erase(cur.begin() + bj);
  }
  // Sort clusters by first element for deterministic ordering
  std::sort(cur.begin(), cur.end(), [](const std::vector<int> &a, const std::vector<int> &b) {
    return a[0] < b[0];
  });
  ClusterPartition part;
  part.m = m;
  part.K = (int)cur.size();
  part.members = cur;
  part.cl.assign(m, -1);
  for (int r = 0; r < part.K; r++)
    for (int i : part.members[r]) {
      assert(part.cl[i] == -1);
      part.cl[i] = r;
    }
  for (int i = 0; i < m; i++) assert(part.cl[i] >= 0 && part.cl[i] < part.K);
  return part;
}

static std::vector<std::vector<int>> load_regions_files(const std::vector<std::string> &paths, int m) {
  std::set<std::vector<int>> seen;
  std::vector<std::vector<int>> out;
  for (const std::string &path : paths) {
    std::ifstream in(path);
    if (!in) {
      fprintf(stderr, "ERROR: cannot open region file %s\n", path.c_str());
      exit(2);
    }
    std::string line;
    while (std::getline(in, line)) {
      auto hash = line.find('#');
      if (hash != std::string::npos) line = line.substr(0, hash);
      std::istringstream iss(line);
      std::vector<char> has(m, 0);
      int x;
      while (iss >> x) if (x >= 0 && x < m) has[x] = 1;
      std::vector<int> loc, comp;
      for (int i = 0; i < m; i++) (has[i] ? loc : comp).push_back(i);
      if (loc.empty() || comp.empty() || seen.count(loc) || seen.count(comp)) continue;
      seen.insert(loc);
      out.push_back(loc);
    }
  }
  return out;
}

// ============================================================================
// 4. Unified CompositeCutProjector : public DNNYCuts
//    Supports simultaneously:
//      - Overlapping regional cuts (side 0): triangles, 5-pt pentagonal, K5
//      - Disjoint K-cluster cross-cluster cuts (side 0): triangles, 5-pt pent/K5
// ============================================================================

struct RegTerm { int i, j; double c; };  // j < 0: linear p_s[i]; else i < j: pair W_s[i,j]
struct RegCut {
  int s = 0, t0 = 0, t1 = 0, fam = FAM_REG_TRI;
  double h = 0, g2 = 0, absrow = 0;
};

struct CCTerm { int r, a, s, b; double c; };  // s < 0: linear p_cl[r,a]; else a < b: pair M_cl[r,s,a,b]
struct CCCut {
  int t0 = 0, t1 = 0, fam = FAM_CC_TRI_3D;
  double h = 0, g2 = 0, absrow = 0;
};

struct SepConfig {
  // Regional triangles (comb / line4+top)
  bool enable_reg_tri = false;
  int reg_tri_init_k = 1000;
  int reg_tri_cp_k = 1000;

  // Regional 5-point pentagonal + K5
  bool enable_reg_pent = false;
  int reg_pent_init_k = 500;
  int reg_pent_cp_k = 500;
  bool reg_pent_include_k5 = true;
  bool reg_pent_include_shifted_k5 = true;

  // Cross-cluster triangles
  bool enable_cc_tri = false;
  bool cc_tri_mixed_only = false;  // if true, skip r1==r2==r3
  int cc_tri_init_k = 1000;
  int cc_tri_cp_k = 1000;

  // Cross-cluster 5-point pentagonal + K5 (heuristic local search)
  bool enable_cc_pent = false;
  int cc_pent_init_k = 300;
  int cc_pent_cp_k = 300;

  int sep_every = 100;
  double viol_thresh = 1e-4;
};

struct ViolReport {
  std::array<long long, FAM_COUNT> count = {};
  std::array<double, FAM_COUNT> maxv = {};
  double cpu = 0;
};

class CompositeCutProjector : public DNNYCuts {
public:
  int m = 0, n1 = 0, R = 0, K = 0;
  int sweeps = 1, passes = 1;
  bool has_reg = false, has_cc = false;
  SepConfig cfg;

  // Geometry
  std::vector<std::vector<int>> rloc;
  ClusterPartition part;

  // Unified P-step signatures: each (i, j) maps to usig2[i*m + j]
  // Each unique signature g has (reg_list, r=cl[i], s=cl[j])
  struct USig {
    std::vector<int> regs;
    int r = -1, s = -1;
  };
  std::vector<int> usig2;  // m x m -> [0..nsig) or -1
  std::vector<USig> usigs;

  // Overlaps for exact Hildreth moment updates
  std::vector<std::vector<std::pair<int, int>>> ovl_rr;           // reg s -> (reg s2, |S & S2|)
  std::vector<std::vector<std::pair<int, int>>> ovl_rc;           // reg s -> (cl r, |S & C_r|)
  std::vector<std::vector<std::pair<int, int>>> ovl_cr;           // cl r -> (reg s, |S & C_r|)
  struct CrrOvl { int s, kr, ks; };
  std::vector<std::vector<CrrOvl>> ovl_crr;                       // (r*K + s) -> regs meeting both C_r and C_s

  // Pools
  std::vector<RegCut> rcuts;
  std::vector<RegTerm> rterms;
  std::vector<double> rnu;
  std::set<std::vector<int>> rkeys;

  std::vector<CCCut> ccuts;
  std::vector<CCTerm> cterms;
  std::vector<double> cnu;
  std::set<std::vector<int>> ckeys;

  // Moments and aggregated multiplier arrays
  std::vector<double> Pag, Wag;       // R*m, R*m*m (i < j)
  std::vector<double> CPs, CWs;       // R*m, R*m*m (i < j)
  std::vector<double> Pcl, Mcl;       // K*m, K*K*m*m (a < b)
  std::vector<double> CPcl, CWcl;     // K*m, K*K*m*m (a < b)

  // Per-usig P-step buffers
  std::vector<double> Csig, Dsig, Gsig, Gdsig;

  // Snapshots for lazycert (if ever enabled)
  std::vector<double> snap_rnu[2], snap_cnu[2];
  long double snap_f[2] = {0, 0};
  bool snapped[2] = {false, false};

  // History and profiling
  double beta_last = 0;
  double t_p = 0, t_h = 0, t_sep = 0;
  int n_p = 0, n_h = 0, n_sep = 0;
  std::vector<std::pair<int, double>> best_hist;
  bool record_hist = true;

  CompositeCutProjector(int m_, const std::vector<std::vector<int>> &regions,
                        const ClusterPartition *cluster_part, const SepConfig &cfg_)
      : m(m_), n1(m_ * m_ + 1), cfg(cfg_) {
    rloc = regions;
    R = (int)rloc.size();
    has_reg = R > 0;
    if (cluster_part && cluster_part->K > 0) {
      part = *cluster_part;
      K = part.K;
      has_cc = true;
    } else {
      K = 0;
      has_cc = false;
    }

    // Build regional membership table
    std::vector<std::vector<char>> in(R, std::vector<char>(m, 0));
    for (int s = 0; s < R; s++) for (int a : rloc[s]) in[s][a] = 1;

    // Build unified signatures over (i, j)
    std::map<std::tuple<std::vector<int>, int, int>, int> sid;
    usig2.assign((size_t)m * m, -1);
    for (int i = 0; i < m; i++) {
      for (int j = 0; j < m; j++) {
        std::vector<int> regs;
        for (int s = 0; s < R; s++) if (in[s][i] && in[s][j]) regs.push_back(s);
        int ri = has_cc ? part.cl[i] : -1;
        int rj = has_cc ? part.cl[j] : -1;
        if (regs.empty() && !has_cc) continue;
        auto key = std::make_tuple(regs, ri, rj);
        auto it = sid.find(key);
        if (it == sid.end()) {
          int id = (int)usigs.size();
          sid.insert({key, id});
          usigs.push_back({regs, ri, rj});
          usig2[(size_t)i * m + j] = id;
        } else {
          usig2[(size_t)i * m + j] = it->second;
        }
      }
    }

    // Build overlaps
    ovl_rr.assign(R, {});
    for (int s = 0; s < R; s++)
      for (int s2 = 0; s2 < R; s2++) {
        int k = 0;
        for (int i = 0; i < m; i++) k += in[s][i] && in[s2][i];
        if (k > 0) ovl_rr[s].push_back({s2, k});
      }

    if (has_cc && has_reg) {
      ovl_rc.assign(R, {});
      ovl_cr.assign(K, {});
      std::vector<int> ksr((size_t)R * K, 0);
      for (int s = 0; s < R; s++) {
        for (int r = 0; r < K; r++) {
          int k = 0;
          for (int i : part.members[r]) k += in[s][i];
          ksr[(size_t)s * K + r] = k;
          if (k > 0) {
            ovl_rc[s].push_back({r, k});
            ovl_cr[r].push_back({s, k});
          }
        }
      }
      ovl_crr.assign((size_t)K * K, {});
      for (int r = 0; r < K; r++)
        for (int r2 = 0; r2 < K; r2++)
          for (int s = 0; s < R; s++) {
            int kr = ksr[(size_t)s * K + r];
            int kr2 = ksr[(size_t)s * K + r2];
            if (kr > 0 && kr2 > 0) ovl_crr[(size_t)r * K + r2].push_back({s, kr, kr2});
          }
    }

    const size_t mm = (size_t)m * m, ns = usigs.size();
    Pag.assign((size_t)R * m, 0.0);
    Wag.assign((size_t)R * mm, 0.0);
    CPs.assign((size_t)R * m, 0.0);
    CWs.assign((size_t)R * mm, 0.0);
    Pcl.assign((size_t)K * m, 0.0);
    Mcl.assign((size_t)K * K * mm, 0.0);
    CPcl.assign((size_t)K * m, 0.0);
    CWcl.assign((size_t)K * K * mm, 0.0);
    Csig.assign(ns * mm, 0.0);
    Dsig.assign(ns * m, 0.0);
    Gsig.assign(ns * mm, 0.0);
    Gdsig.assign(ns * m, 0.0);
  }

  // Add a regional cut from a BQPCutSpec on sorted distinct facilities fac[0..k-1] in region s
  bool add_reg_cut(int s, const std::vector<int> &fac, const BQPCutSpec &sp,
                   const std::vector<int> &key) {
    if (s < 0 || s >= R || rkeys.count(key)) return false;
    RegCut c;
    c.s = s;
    c.h = sp.h;
    c.t0 = (int)rterms.size();
    c.fam = sp.sub_family;  // FAM_REG_* matches sub_family 0..5
    const double sz = (double)rloc[s].size();
    double g2 = 0, ab = 0;
    for (int p = 0; p < sp.k; p++) {
      if (sp.lin[p] != 0.0) {
        rterms.push_back({fac[p], -1, sp.lin[p]});
        g2 += sz * sp.lin[p] * sp.lin[p];
        ab += fabs(sp.lin[p]) * sz;
      }
      for (int q = p + 1; q < sp.k; q++) {
        if (sp.pair[p][q] != 0.0) {
          int a = std::min(fac[p], fac[q]), b = std::max(fac[p], fac[q]);
          rterms.push_back({a, b, sp.pair[p][q]});
          g2 += 0.5 * sz * (sz - 1.0) * sp.pair[p][q] * sp.pair[p][q];
          ab += fabs(sp.pair[p][q]) * sz * (sz - 1.0);
        }
      }
    }
    c.t1 = (int)rterms.size();
    c.g2 = g2;
    c.absrow = ab;
    if (!(g2 > 0.0)) { rterms.resize(c.t0); return false; }
    rcuts.push_back(c);
    rnu.push_back(0.0);
    rkeys.insert(key);
    return true;
  }

  // Add a cross-cluster cut from a BQPCutSpec on pairwise-distinct facilities fac[0..k-1]
  // with clusters cls[0..k-1] (0 <= cls[p] < K).
  bool add_cc_cut(const std::vector<int> &cls, const std::vector<int> &fac,
                  const BQPCutSpec &sp, const std::vector<int> &key, int fam) {
    if (!has_cc || ckeys.count(key)) return false;
    CCCut c;
    c.h = sp.h;
    c.t0 = (int)cterms.size();
    c.fam = fam;
    double g2 = 0, ab = 0;
    for (int p = 0; p < sp.k; p++) {
      const int rp = cls[p], ap = fac[p];
      const double szp = (double)part.members[rp].size();
      if (sp.lin[p] != 0.0) {
        cterms.push_back({rp, ap, -1, -1, sp.lin[p]});
        g2 += szp * sp.lin[p] * sp.lin[p];
        ab += fabs(sp.lin[p]) * szp;
      }
      for (int q = p + 1; q < sp.k; q++) {
        if (sp.pair[p][q] != 0.0) {
          int r1 = rp, a1 = ap, r2 = cls[q], a2 = fac[q];
          assert(a1 != a2);
          if (a1 > a2) { std::swap(r1, r2); std::swap(a1, a2); }
          const double sz1 = (double)part.members[r1].size();
          const double sz2 = (double)part.members[r2].size();
          const double Nrs = (r1 == r2) ? sz1 * (sz1 - 1.0) : sz1 * sz2;
          if (Nrs > 0.0) {
            cterms.push_back({r1, a1, r2, a2, sp.pair[p][q]});
            g2 += 0.5 * Nrs * sp.pair[p][q] * sp.pair[p][q];
            ab += fabs(sp.pair[p][q]) * Nrs;
          }
        }
      }
    }
    c.t1 = (int)cterms.size();
    c.g2 = g2;
    c.absrow = ab;
    if (!(g2 > 0.0)) { cterms.resize(c.t0); return false; }
    ccuts.push_back(c);
    cnu.push_back(0.0);
    ckeys.insert(key);
    return true;
  }

  void rebuild_sums() {
    const size_t mm = (size_t)m * m;
    if (has_reg) {
      std::fill(CPs.begin(), CPs.end(), 0.0);
      std::fill(CWs.begin(), CWs.end(), 0.0);
      for (size_t t = 0; t < rcuts.size(); t++) {
        if (!(rnu[t] > 0.0)) continue;
        const RegCut &c = rcuts[t];
        const double nv = rnu[t];
        for (int q = c.t0; q < c.t1; q++) {
          const RegTerm &x = rterms[q];
          if (x.j < 0) CPs[(size_t)c.s * m + x.i] += nv * x.c;
          else CWs[(size_t)c.s * mm + (size_t)x.i * m + x.j] += nv * x.c;
        }
      }
    }
    if (has_cc) {
      std::fill(CPcl.begin(), CPcl.end(), 0.0);
      std::fill(CWcl.begin(), CWcl.end(), 0.0);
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

  void moments_from_groups() {
    const size_t mm = (size_t)m * m, ns = usigs.size();
    if (has_reg) {
      std::fill(Pag.begin(), Pag.end(), 0.0);
      std::fill(Wag.begin(), Wag.end(), 0.0);
    }
    if (has_cc) {
      std::fill(Pcl.begin(), Pcl.end(), 0.0);
      std::fill(Mcl.begin(), Mcl.end(), 0.0);
    }
    // Accumulate cross-cluster directional block sums before symmetrizing
    std::vector<double> Gcl;
    if (has_cc) Gcl.assign((size_t)K * K * mm, 0.0);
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
        double *gc = &Gcl[((size_t)u.r * K + u.s) * mm];
        for (size_t idx = 0; idx < mm; idx++) gc[idx] += gs[idx];
      }
    }
    if (has_cc) {
      for (int r = 0; r < K; r++) {
        for (int s = 0; s < K; s++) {
          const double *grs = &Gcl[((size_t)r * K + s) * mm];
          const double *gsr = &Gcl[((size_t)s * K + r) * mm];
          double *mrs = &Mcl[((size_t)r * K + s) * mm];
          for (int a = 0; a < m; a++)
            for (int b = a + 1; b < m; b++)
              mrs[(size_t)a * m + b] = 0.5 * (grs[(size_t)a * m + b] + gsr[(size_t)b * m + a]);
        }
      }
    }
  }

  // Compute moments directly from an arbitrary lifted Y matrix (used for round-0 separation and diagnostics)
  void aggregate_from_Y(const double *Y) {
    const size_t mm = (size_t)m * m;
    std::fill(Gsig.begin(), Gsig.end(), 0.0);
    std::fill(Gdsig.begin(), Gdsig.end(), 0.0);
    for (int a = 0; a < m; a++) {
      for (int i = 0; i < m; i++) {
        const size_t row = 1 + (size_t)a * m + i;
        const double *yr = Y + row * n1;
        for (int b = 0; b < m; b++) {
          const int g = usig2[(size_t)a * m + b];
          if (g < 0) continue;
          const double *yb = yr + 1 + (size_t)b * m;
          if (b == a) {
            Gdsig[(size_t)g * m + i] += yb[i];
          } else {
            double *gs = &Gsig[(size_t)g * mm + (size_t)i * m];
            for (int j = 0; j < m; j++) if (j != i) gs[j] += yb[j];
          }
        }
      }
    }
    moments_from_groups();
  }

  void pstep(const double *X, double *Y, const unsigned char *elim, bool write_y, bool moments) {
    const size_t mm = (size_t)m * m, ns = usigs.size();
    std::fill(Csig.begin(), Csig.end(), 0.0);
    std::fill(Dsig.begin(), Dsig.end(), 0.0);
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
        for (int i = 0; i < m; i++)
          for (int j = i + 1; j < m; j++) cs[(size_t)j * m + i] = cs[(size_t)i * m + j];
      }
      if (has_cc && u.r >= 0 && u.s >= 0) {
        if (u.r == u.s) {
          const double *cpv = &CPcl[(size_t)u.r * m];
          for (int i = 0; i < m; i++) ds[i] += cpv[i];
        }
        const double *cw_rs = &CWcl[((size_t)u.r * K + u.s) * mm];
        const double *cw_sr = &CWcl[((size_t)u.s * K + u.r) * mm];
        for (int a = 0; a < m; a++) {
          for (int b = a + 1; b < m; b++) {
            cs[(size_t)a * m + b] += 0.5 * cw_rs[(size_t)a * m + b];
            cs[(size_t)b * m + a] += 0.5 * cw_sr[(size_t)a * m + b];
          }
        }
      }
    }
    if (moments) {
      std::fill(Gsig.begin(), Gsig.end(), 0.0);
      std::fill(Gdsig.begin(), Gdsig.end(), 0.0);
    }
    auto clip = [](double v) { return std::min(1.0, std::max(0.0, v)); };
    if (!write_y && !elim) {
      for (int a = 0; a < m; a++) {
        for (int i = 0; i < m; i++) {
          const size_t r = 1 + (size_t)a * m + i;
          const double *xr = X + r * n1 + 1;
          for (int b = 0; b < m; b++) {
            const int g = usig2[(size_t)a * m + b];
            if (g < 0) continue;
            const double *xb = xr + (size_t)b * m;
            if (b == a) {
              const size_t di = (size_t)g * m + i;
              Gdsig[di] += clip(xb[i] - Dsig[di]);
            } else {
              const size_t gi = (size_t)g * mm + (size_t)i * m;
              const double *cs = Csig.data() + gi;
              double *gs = Gsig.data() + gi;
              for (int j = 0; j < m; j++) gs[j] += clip(xb[j] - cs[j]);
              gs[i] = 0.0;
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
    for (int a = 0; a < m; a++) {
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
            for (int j = 0; j < m; j++) yb[j] = 0.0;
            yb[i] = clip(g >= 0 ? xb[i] - Dsig[(size_t)g * m + i] : xb[i]);
          } else {
            if (g >= 0) {
              const double *cs = &Csig[(size_t)g * mm + (size_t)i * m];
              for (int j = 0; j < m; j++) yb[j] = clip(xb[j] - cs[j]);
            } else {
              for (int j = 0; j < m; j++) yb[j] = clip(xb[j]);
            }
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
          else {
            double *gs = &Gsig[(size_t)g * mm + (size_t)i * m];
            for (int j = 0; j < m; j++) gs[j] += yb[j];
          }
        }
      }
    }
    if (moments) moments_from_groups();
  }

  double reg_value(const RegCut &c) const {
    const double *p = &Pag[(size_t)c.s * m], *w = &Wag[(size_t)c.s * m * m];
    double v = -c.h;
    for (int q = c.t0; q < c.t1; q++) {
      const RegTerm &x = rterms[q];
      v += x.c * (x.j < 0 ? p[x.i] : w[(size_t)x.i * m + x.j]);
    }
    return v;
  }

  double cc_value(const CCCut &c) const {
    const size_t mm = (size_t)m * m;
    double v = -c.h;
    for (int q = c.t0; q < c.t1; q++) {
      const CCTerm &x = cterms[q];
      if (x.s < 0) v += x.c * Pcl[(size_t)x.r * m + x.a];
      else v += x.c * Mcl[((size_t)x.r * K + x.s) * mm + (size_t)x.a * m + x.b];
    }
    return v;
  }

  void hpass() {
    const size_t mm = (size_t)m * m;
    // 1. Regional cuts
    for (size_t t = 0; t < rcuts.size(); t++) {
      const RegCut &c = rcuts[t];
      const double v = reg_value(c);
      const double nn = std::max(0.0, rnu[t] + v / c.g2), d = nn - rnu[t];
      if (d == 0.0) continue;
      rnu[t] = nn;
      for (const auto &o : ovl_rr[c.s]) {
        const double fk = o.second, fkk = 0.5 * o.second * (o.second - 1);
        double *p = &Pag[(size_t)o.first * m], *w = &Wag[(size_t)o.first * mm];
        for (int q = c.t0; q < c.t1; q++) {
          const RegTerm &x = rterms[q];
          if (x.j < 0) p[x.i] -= d * x.c * fk;
          else if (fkk > 0) w[(size_t)x.i * m + x.j] -= d * x.c * fkk;
        }
      }
      if (has_cc) {
        const auto &orc = ovl_rc[c.s];
        for (int q = c.t0; q < c.t1; q++) {
          const RegTerm &x = rterms[q];
          if (x.j < 0) {
            for (const auto &rk : orc) Pcl[(size_t)rk.first * m + x.i] -= d * x.c * rk.second;
          } else {
            for (const auto &rk1 : orc) {
              for (const auto &rk2 : orc) {
                const double mult = (rk1.first == rk2.first)
                                        ? 0.5 * rk1.second * (rk1.second - 1)
                                        : 0.5 * rk1.second * rk2.second;
                if (mult > 0.0)
                  Mcl[((size_t)rk1.first * K + rk2.first) * mm + (size_t)x.i * m + x.j] -=
                      d * x.c * mult;
              }
            }
          }
        }
      }
      for (int q = c.t0; q < c.t1; q++) {
        const RegTerm &x = rterms[q];
        if (x.j < 0) CPs[(size_t)c.s * m + x.i] += d * x.c;
        else CWs[(size_t)c.s * mm + (size_t)x.i * m + x.j] += d * x.c;
      }
    }

    // 2. Cross-cluster cuts
    for (size_t t = 0; t < ccuts.size(); t++) {
      const CCCut &c = ccuts[t];
      const double v = cc_value(c);
      const double nn = std::max(0.0, cnu[t] + v / c.g2), d = nn - cnu[t];
      if (d == 0.0) continue;
      cnu[t] = nn;
      for (int q = c.t0; q < c.t1; q++) {
        const CCTerm &x = cterms[q];
        if (x.s < 0) {
          const double sz = (double)part.members[x.r].size();
          Pcl[(size_t)x.r * m + x.a] -= d * x.c * sz;
          CPcl[(size_t)x.r * m + x.a] += d * x.c;
          if (has_reg) {
            for (const auto &sk : ovl_cr[x.r])
              Pag[(size_t)sk.first * m + x.a] -= d * x.c * sk.second;
          }
        } else {
          const double sz1 = (double)part.members[x.r].size();
          const double sz2 = (double)part.members[x.s].size();
          const double mult_self = (x.r == x.s) ? 0.5 * sz1 * (sz1 - 1.0) : 0.5 * sz1 * sz2;
          Mcl[((size_t)x.r * K + x.s) * mm + (size_t)x.a * m + x.b] -= d * x.c * mult_self;
          CWcl[((size_t)x.r * K + x.s) * mm + (size_t)x.a * m + x.b] += d * x.c;
          if (has_reg) {
            for (const auto &o : ovl_crr[(size_t)x.r * K + x.s]) {
              const double mult = (x.r == x.s) ? 0.5 * o.kr * (o.kr - 1.0) : 0.5 * o.kr * o.ks;
              if (mult > 0.0) Wag[(size_t)o.s * mm + (size_t)x.a * m + x.b] -= d * x.c * mult;
            }
          }
        }
      }
    }
  }

  // ---- Separators ----

  // Regional triangles (exact)
  int separate_reg_tri(int kmax, ViolReport *rep = nullptr) {
    if (!has_reg) return 0;
    const size_t mm = (size_t)m * m;
    struct Cand { double v; int s, type, a, b, c; };
    std::vector<Cand> found;
    for (int s = 0; s < R; s++) {
      const double *p = &Pag[(size_t)s * m];
      const double *W = &Wag[(size_t)s * mm];
      for (int i = 0; i < m; i++) {
        for (int j = i + 1; j < m; j++) {
          const double wij = W[(size_t)i * m + j];
          for (int k = j + 1; k < m; k++) {
            const double wik = W[(size_t)i * m + k];
            const double wjk = W[(size_t)j * m + k];
            double vv[4] = {
                wij + wik - wjk - p[i],
                wij + wjk - wik - p[j],
                wik + wjk - wij - p[k],
                p[i] + p[j] + p[k] - wij - wik - wjk - 1.0};
            for (int type = 0; type < 4; type++) {
              if (rep) {
                rep->maxv[FAM_REG_TRI] = std::max(rep->maxv[FAM_REG_TRI], vv[type]);
                if (vv[type] > cfg.viol_thresh) rep->count[FAM_REG_TRI]++;
              }
              if (kmax > 0 && vv[type] > cfg.viol_thresh)
                found.push_back({vv[type], s, type, i, j, k});
            }
          }
        }
      }
    }
    if (kmax <= 0 || found.empty()) return 0;
    const size_t want = std::min(found.size(), (size_t)kmax + rcuts.size());
    std::partial_sort(found.begin(), found.begin() + want, found.end(),
                      [](const Cand &x, const Cand &y) { return x.v > y.v; });
    int added = 0;
    for (size_t q = 0; q < want && added < kmax; q++) {
      const Cand &f = found[q];
      std::vector<int> key = {0, f.s, f.type, f.a, f.b, f.c};
      if (add_reg_cut(f.s, {f.a, f.b, f.c}, make_tri_spec(f.type), key)) added++;
    }
    return added;
  }

  // Regional 5-point Pentagonal (3+2, 4+1) + K5 Odd-Clique (5+0, shifted 1-2, shifted 3-4)
  // EXACT exhaustive scan over all C(m, 5) 5-tuples in all R regions!
  int separate_reg_pent(int kmax, ViolReport *rep = nullptr) {
    if (!has_reg || m < 5) return 0;
    const size_t mm = (size_t)m * m;
    struct Cand5 { double v; int s, kind; std::array<int, 5> fac; std::array<int, 5> sgn; };
    // kind: 0=hyper5 (uses sgn), 1=shifted_k5(1), 2=shifted_k5(3)
    std::vector<Cand5> found;
    std::vector<double> C(mm, 0.0);
    std::vector<double> d0(m), d1(m), d2(m), d3(m), dw(m);
    const double c_thresh = -2.0 - 4.0 * cfg.viol_thresh;  // -0.5 - 0.25*val > thresh <=> val < -2 - 4*thresh
    const bool do_k5 = cfg.reg_pent_include_k5;
    const bool do_sk5 = cfg.reg_pent_include_shifted_k5;

    for (int s = 0; s < R; s++) {
      const double *p = &Pag[(size_t)s * m];
      const double *W = &Wag[(size_t)s * mm];
      for (int i = 0; i < m; i++) {
        C[(size_t)i * m + i] = 1.0;
        for (int j = i + 1; j < m; j++) {
          double v = 4.0 * W[(size_t)i * m + j] - 2.0 * p[i] - 2.0 * p[j] + 1.0;
          C[(size_t)i * m + j] = C[(size_t)j * m + i] = v;
        }
      }
      for (int i = 0; i < m - 4; i++) {
        const double *Ci = &C[(size_t)i * m];
        const double *Wi = &W[(size_t)i * m];
        for (int j = i + 1; j < m - 3; j++) {
          const double *Cj = &C[(size_t)j * m];
          const double *Wj = &W[(size_t)j * m];
          const double Cij = Ci[j], Wij = Wi[j];
          for (int k = j + 1; k < m - 2; k++) {
            const double *Ck = &C[(size_t)k * m];
            const double *Wk = &W[(size_t)k * m];
            const double Cik = Ci[k], Cjk = Cj[k];
            const double b0 =  Cij + Cik + Cjk;  // (1, +1, +1)
            const double b1 =  Cij - Cik - Cjk;  // (1, +1, -1)
            const double b2 = -Cij + Cik - Cjk;  // (1, -1, +1)
            const double b3 = -Cij - Cik + Cjk;  // (1, -1, -1)
            const double w3 = Wij + Wi[k] + Wj[k];
            const double p3 = p[i] + p[j] + p[k];
            for (int l = k + 1; l < m; l++) {
              const double cil = Ci[l], cjl = Cj[l], ckl = Ck[l];
              d0[l] = cil + cjl + ckl;
              d1[l] = cil + cjl - ckl;
              d2[l] = cil - cjl + ckl;
              d3[l] = cil - cjl - ckl;
              dw[l] = Wi[l] + Wj[l] + Wk[l];
            }
            for (int l = k + 1; l < m - 1; l++) {
              const double *Cl = &C[(size_t)l * m];
              const double *Wl = &W[(size_t)l * m];
              const double d0l = d0[l], d1l = d1[l], d2l = d2[l], d3l = d3[l];
              const double w4 = w3 + dw[l], p4 = p3 + p[l];
              for (int r = l + 1; r < m; r++) {
                const double clr = Cl[r];
                // Fast check across all 16 +/-1 patterns
                double m0 = b0 + std::min(clr - fabs(d0l + d0[r]), -clr - fabs(d0l - d0[r]));
                double m1 = b1 + std::min(clr - fabs(d1l + d1[r]), -clr - fabs(d1l - d1[r]));
                double m2 = b2 + std::min(clr - fabs(d2l + d2[r]), -clr - fabs(d2l - d2[r]));
                double m3 = b3 + std::min(clr - fabs(d3l + d3[r]), -clr - fabs(d3l - d3[r]));
                double mn = std::min(std::min(m0, m1), std::min(m2, m3));
                if (mn < c_thresh) {
                  // Inspect exact violated sign pattern(s)
                  const double bs[4] = {b0, b1, b2, b3};
                  const double dlv[4] = {d0l, d1l, d2l, d3l};
                  const double drv[4] = {d0[r], d1[r], d2[r], d3[r]};
                  const int sj_tab[4] = {1, 1, -1, -1};
                  const int sk_tab[4] = {1, -1, 1, -1};
                  for (int cidx = 0; cidx < 4; cidx++) {
                    for (int sl = -1; sl <= 1; sl += 2) {
                      for (int sr = -1; sr <= 1; sr += 2) {
                        double sc = bs[cidx] + sl * dlv[cidx] + sr * drv[cidx] + sl * sr * clr;
                        double viol = -0.5 - 0.25 * sc;
                        if (viol > cfg.viol_thresh) {
                          std::array<int, 5> sg = {1, sj_tab[cidx], sk_tab[cidx], sl, sr};
                          int S1 = abs(sg[0] + sg[1] + sg[2] + sg[3] + sg[4]);
                          int fam = (S1 == 1) ? FAM_REG_PENT32
                                              : (S1 == 3 ? FAM_REG_PENT41 : FAM_REG_K5_50);
                          if (rep) {
                            rep->count[fam]++;
                            rep->maxv[fam] = std::max(rep->maxv[fam], viol);
                          }
                          if (kmax > 0 && (fam != FAM_REG_K5_50 || do_k5)) {
                            found.push_back({viol, s, 0, {i, j, k, l, r}, sg});
                          }
                        }
                      }
                    }
                  }
                }
                if (do_sk5 || rep) {
                  const double sumM = w4 + dw[r] + Wl[r];
                  const double sumP = p4 + p[r];
                  const double v12 = sumP - sumM - 1.0;
                  const double v34 = 3.0 * sumP - sumM - 6.0;
                  if (v12 > cfg.viol_thresh) {
                    if (rep) {
                      rep->count[FAM_REG_K5_12]++;
                      rep->maxv[FAM_REG_K5_12] = std::max(rep->maxv[FAM_REG_K5_12], v12);
                    }
                    if (kmax > 0 && do_sk5)
                      found.push_back({v12, s, 1, {i, j, k, l, r}, {1, 1, 1, 1, 1}});
                  }
                  if (v34 > cfg.viol_thresh) {
                    if (rep) {
                      rep->count[FAM_REG_K5_34]++;
                      rep->maxv[FAM_REG_K5_34] = std::max(rep->maxv[FAM_REG_K5_34], v34);
                    }
                    if (kmax > 0 && do_sk5)
                      found.push_back({v34, s, 2, {i, j, k, l, r}, {1, 1, 1, 1, 1}});
                  }
                }
              }
            }
          }
        }
      }
    }

    if (kmax <= 0 || found.empty()) return 0;
    const size_t want = std::min(found.size(), (size_t)kmax + rcuts.size());
    std::partial_sort(found.begin(), found.begin() + want, found.end(),
                      [](const Cand5 &x, const Cand5 &y) { return x.v > y.v; });
    int added = 0;
    for (size_t q = 0; q < want && added < kmax; q++) {
      const Cand5 &f = found[q];
      BQPCutSpec sp;
      std::vector<int> key;
      if (f.kind == 0) {
        auto sg = f.sgn;
        int S1 = sg[0] + sg[1] + sg[2] + sg[3] + sg[4];
        if (S1 < 0) for (int &x : sg) x = -x;
        sp = make_hyper5_spec(sg);
        key = {1, f.s, f.fac[0], f.fac[1], f.fac[2], f.fac[3], f.fac[4],
               sg[0], sg[1], sg[2], sg[3], sg[4]};
      } else if (f.kind == 1) {
        sp = make_shifted_k5_spec(1);
        key = {2, f.s, f.fac[0], f.fac[1], f.fac[2], f.fac[3], f.fac[4]};
      } else {
        sp = make_shifted_k5_spec(3);
        key = {3, f.s, f.fac[0], f.fac[1], f.fac[2], f.fac[3], f.fac[4]};
      }
      if (add_reg_cut(f.s, {f.fac[0], f.fac[1], f.fac[2], f.fac[3], f.fac[4]}, sp, key)) added++;
    }
    return added;
  }

  // Cross-Cluster Triangles (exact over all a1 < a2 < a3 and (r1, r2, r3) in [0, K)^3)
  int separate_cc_tri(int kmax, ViolReport *rep = nullptr) {
    if (!has_cc) return 0;
    const size_t mm = (size_t)m * m;
    struct CCCand { double v; int type, r1, r2, r3, a1, a2, a3, fam; };
    std::vector<CCCand> found;
    const bool mixed_only = cfg.cc_tri_mixed_only;
    for (int a1 = 0; a1 < m; a1++) {
      for (int a2 = a1 + 1; a2 < m; a2++) {
        for (int a3 = a2 + 1; a3 < m; a3++) {
          for (int r1 = 0; r1 < K; r1++) {
            const double p1 = Pcl[(size_t)r1 * m + a1];
            for (int r2 = 0; r2 < K; r2++) {
              const double p2 = Pcl[(size_t)r2 * m + a2];
              const double m12 = Mcl[((size_t)r1 * K + r2) * mm + (size_t)a1 * m + a2];
              for (int r3 = 0; r3 < K; r3++) {
                const bool all_same = (r1 == r2 && r2 == r3);
                if (mixed_only && all_same && !rep) continue;
                const int fam = all_same
                                    ? FAM_CC_TRI_SAME
                                    : ((r1 != r2 && r1 != r3 && r2 != r3) ? FAM_CC_TRI_3D
                                                                          : FAM_CC_TRI_21);
                const double p3 = Pcl[(size_t)r3 * m + a3];
                const double m13 = Mcl[((size_t)r1 * K + r3) * mm + (size_t)a1 * m + a3];
                const double m23 = Mcl[((size_t)r2 * K + r3) * mm + (size_t)a2 * m + a3];
                double vv[4] = {
                    m12 + m13 - m23 - p1,
                    m12 + m23 - m13 - p2,
                    m13 + m23 - m12 - p3,
                    p1 + p2 + p3 - m12 - m13 - m23 - 1.0};
                for (int type = 0; type < 4; type++) {
                  if (rep) {
                    rep->maxv[fam] = std::max(rep->maxv[fam], vv[type]);
                    if (vv[type] > cfg.viol_thresh) rep->count[fam]++;
                  }
                  if (kmax > 0 && !(mixed_only && all_same) && vv[type] > cfg.viol_thresh)
                    found.push_back({vv[type], type, r1, r2, r3, a1, a2, a3, fam});
                }
              }
            }
          }
        }
      }
    }
    if (kmax <= 0 || found.empty()) return 0;
    const size_t want = std::min(found.size(), (size_t)kmax + ccuts.size());
    std::partial_sort(found.begin(), found.begin() + want, found.end(),
                      [](const CCCand &x, const CCCand &y) { return x.v > y.v; });
    int added = 0;
    for (size_t q = 0; q < want && added < kmax; q++) {
      const CCCand &f = found[q];
      std::vector<int> key = {0, f.type, f.r1, f.r2, f.r3, f.a1, f.a2, f.a3};
      if (add_cc_cut({f.r1, f.r2, f.r3}, {f.a1, f.a2, f.a3}, make_tri_spec(f.type), key, f.fam))
        added++;
    }
    return added;
  }

  // Cross-Cluster 5-Point Pentagonal & K5 (fast greedy + 1-opt local search seeded from top pairs)
  int separate_cc_pent(int kmax, ViolReport *rep = nullptr) {
    if (!has_cc || m < 5) return 0;
    const int N = K * m;
    const size_t mm = (size_t)m * m;
    // Build correlation matrix C_cc[u, v] for u=(r,a), v=(s,b) with a != b
    auto getM = [&](int r, int a, int s, int b) -> double {
      if (a < b) return Mcl[((size_t)r * K + s) * mm + (size_t)a * m + b];
      return Mcl[((size_t)s * K + r) * mm + (size_t)b * m + a];
    };
    auto getC = [&](int u, int v) -> double {
      int r = u / m, a = u % m, s = v / m, b = v % m;
      if (a == b) return 0.0;
      double pr = Pcl[(size_t)r * m + a], ps = Pcl[(size_t)s * m + b];
      return 4.0 * getM(r, a, s, b) - 2.0 * pr - 2.0 * ps + 1.0;
    };
    std::vector<double> Cmat((size_t)N * N, 0.0);
    for (int u = 0; u < N; u++) {
      for (int v = u + 1; v < N; v++) {
        double val = getC(u, v);
        Cmat[(size_t)u * N + v] = Cmat[(size_t)v * N + u] = val;
      }
    }
    // Find top active variables (0.02 < p < 0.98)
    std::vector<int> active_vars;
    for (int r = 0; r < K; r++)
      for (int a = 0; a < m; a++) {
        double p = Pcl[(size_t)r * m + a];
        if (p > 0.01 && p < 0.99) active_vars.push_back(r * m + a);
      }
    if ((int)active_vars.size() < 5) return 0;

    struct CC5Cand { double v; std::array<int, 5> vars; std::array<int, 5> sgn; int fam; };
    std::vector<CC5Cand> found;
    std::set<std::vector<int>> seen_local;
    std::mt19937 rng(98765 + n_sep * 131);
    const int ntrials = 2500;
    for (int tr = 0; tr < ntrials; tr++) {
      // Pick 5 distinct-facility variables
      std::array<int, 5> vs;
      std::array<int, 5> sg = {1, 1, 1, -1, -1};
      int used_fac[5];
      bool ok = true;
      for (int p = 0; p < 5; p++) {
        int tries = 0;
        while (tries++ < 30) {
          int u = active_vars[rng() % active_vars.size()];
          int f = u % m;
          bool dup = false;
          for (int q = 0; q < p; q++) if (used_fac[q] == f) { dup = true; break; }
          if (!dup) { vs[p] = u; used_fac[p] = f; break; }
        }
        if (tries > 30) { ok = false; break; }
      }
      if (!ok) continue;
      // Random initial signs
      for (int p = 0; p < 5; p++) sg[p] = (rng() & 1) ? 1 : -1;
      auto eval = [&]() {
        double sc = 0;
        for (int p = 0; p < 5; p++)
          for (int q = p + 1; q < 5; q++)
            sc += sg[p] * sg[q] * Cmat[(size_t)vs[p] * N + vs[q]];
        return sc;
      };
      double cur = eval();
      // Coordinate descent over both signs and variable swaps
      for (int pass = 0; pass < 4; pass++) {
        bool improved = false;
        // 1. Optimize signs
        for (int p = 0; p < 5; p++) {
          double contrib = 0;
          for (int q = 0; q < 5; q++) if (q != p) contrib += sg[p] * sg[q] * Cmat[(size_t)vs[p] * N + vs[q]];
          if (contrib > 1e-12) { sg[p] = -sg[p]; cur -= 2.0 * contrib; improved = true; }
        }
        // 2. Optimize each vertex u_p among active_vars (respecting distinct facilities)
        for (int p = 0; p < 5; p++) {
          int best_u = vs[p], best_s = sg[p];
          double old_contrib = 0;
          for (int q = 0; q < 5; q++) if (q != p) old_contrib += sg[p] * sg[q] * Cmat[(size_t)vs[p] * N + vs[q]];
          double best_contrib = old_contrib;
          for (int u : active_vars) {
            int f = u % m;
            bool dup = false;
            for (int q = 0; q < 5; q++) if (q != p && (vs[q] % m) == f) { dup = true; break; }
            if (dup) continue;
            double d = 0;
            for (int q = 0; q < 5; q++) if (q != p) d += sg[q] * Cmat[(size_t)u * N + vs[q]];
            if (d < best_contrib - 1e-12) { best_contrib = d; best_u = u; best_s = 1; }
            if (-d < best_contrib - 1e-12) { best_contrib = -d; best_u = u; best_s = -1; }
          }
          if (best_u != vs[p] || best_s != sg[p]) {
            cur += (best_contrib - old_contrib);
            vs[p] = best_u;
            sg[p] = best_s;
            improved = true;
          }
        }
        if (!improved) break;
      }
      double viol = -0.5 - 0.25 * cur;
      if (viol > cfg.viol_thresh) {
        // Canonicalize by sorting facilities ascending and normalizing sum(sg) > 0
        std::array<std::pair<int, int>, 5> ord;
        for (int p = 0; p < 5; p++) ord[p] = {vs[p], sg[p]};
        std::sort(ord.begin(), ord.end(), [&](auto a, auto b) { return (a.first % m) < (b.first % m); });
        int S1 = 0;
        for (int p = 0; p < 5; p++) { vs[p] = ord[p].first; sg[p] = ord[p].second; S1 += sg[p]; }
        if (S1 < 0) { for (int &x : sg) x = -x; S1 = -S1; }
        std::vector<int> lk = {vs[0], vs[1], vs[2], vs[3], vs[4], sg[0], sg[1], sg[2], sg[3], sg[4]};
        if (seen_local.insert(lk).second) {
          int fam = (S1 == 1) ? FAM_CC_PENT32 : (S1 == 3 ? FAM_CC_PENT41 : FAM_CC_K5_50);
          if (rep) {
            rep->count[fam]++;
            rep->maxv[fam] = std::max(rep->maxv[fam], viol);
          }
          if (kmax > 0) found.push_back({viol, vs, sg, fam});
        }
      }
    }
    if (kmax <= 0 || found.empty()) return 0;
    std::sort(found.begin(), found.end(), [](const CC5Cand &a, const CC5Cand &b) { return a.v > b.v; });
    int added = 0;
    for (const auto &f : found) {
      if (added >= kmax) break;
      std::vector<int> cls(5), fac(5), key = {1};
      for (int p = 0; p < 5; p++) { cls[p] = f.vars[p] / m; fac[p] = f.vars[p] % m; }
      for (int p = 0; p < 5; p++) key.push_back(cls[p]);
      for (int p = 0; p < 5; p++) key.push_back(fac[p]);
      for (int p = 0; p < 5; p++) key.push_back(f.sgn[p]);
      if (add_cc_cut(cls, fac, make_hyper5_spec(f.sgn), key, f.fam)) added++;
    }
    return added;
  }

  void separate_all(bool initial) {
    const double t0 = tcpu();
    if (cfg.enable_reg_tri)
      separate_reg_tri(initial ? cfg.reg_tri_init_k : cfg.reg_tri_cp_k);
    if (cfg.enable_reg_pent)
      separate_reg_pent(initial ? cfg.reg_pent_init_k : cfg.reg_pent_cp_k);
    if (cfg.enable_cc_tri)
      separate_cc_tri(initial ? cfg.cc_tri_init_k : cfg.cc_tri_cp_k);
    if (cfg.enable_cc_pent)
      separate_cc_pent(initial ? cfg.cc_pent_init_k : cfg.cc_pent_cp_k);
    n_sep++;
    t_sep += tcpu() - t0;
  }

  // DNNYCuts overrides
  void project(const double *X, double *Y, double beta, const unsigned char *elim, int it) override {
    if (beta_last > 0 && beta != beta_last) {
      const double ratio = beta_last / beta;
      for (double &v : rnu) v *= ratio;
      for (double &v : cnu) v *= ratio;
    }
    beta_last = beta;
    const bool separating = cfg.sep_every > 0 && it % cfg.sep_every == 0;
    double t0 = tcpu(), t1;
    rebuild_sums();
    pstep(X, Y, elim, sweeps <= 0, sweeps > 0 || separating);
    t1 = tcpu(); t_p += t1 - t0; t0 = t1; n_p++;
    for (int k = 0; k < sweeps; k++) {
      for (int p = 0; p < passes; p++) hpass();
      t1 = tcpu(); t_h += t1 - t0; t0 = t1; n_h += passes;
      const bool last = (k == sweeps - 1);
      pstep(X, Y, elim, last, !last || separating);
      t1 = tcpu(); t_p += t1 - t0; t0 = t1; n_p++;
    }
    if (separating) separate_all(false);
  }

  bool dense_term(long double f, const std::vector<double> &rnuv, const std::vector<double> &cnuv,
                  double *L, double &abs_add, double &hsum) const {
    const size_t mm = (size_t)m * m;
    std::vector<long double> cp_r((size_t)R * m, 0.0L), cw_r((size_t)R * mm, 0.0L);
    std::vector<long double> cp_c((size_t)K * m, 0.0L), cw_c((size_t)K * K * mm, 0.0L);
    long double hs = 0, hab = 0, ab = 0;
    bool any = false;
    for (size_t t = 0; t < rcuts.size(); t++) {
      if (!(rnuv[t] > 0.0)) continue;
      any = true;
      const RegCut &c = rcuts[t];
      const long double mu = f * (long double)rnuv[t];
      for (int q = c.t0; q < c.t1; q++) {
        const RegTerm &x = rterms[q];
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
        if (x.s < 0) cp_c[(size_t)x.r * m + x.a] += mu * x.c;
        else cw_c[((size_t)x.r * K + x.s) * mm + (size_t)x.a * m + x.b] += mu * x.c;
      }
      hs += mu * c.h; hab += fabsl(mu * c.h); ab += fabsl(mu) * c.absrow;
    }
    abs_add = (double)ab * (1.0 + 1e-12);
    hsum = (double)hs;
    hsum = nextafter(hsum + 4.0 * (DBL_EPSILON / 2) * (double)hab + DBL_TRUE_MIN, HUGE_VAL);
    if (!any) { hsum = 0; abs_add = 0; return false; }

    const size_t ns = usigs.size();
    std::vector<std::vector<double>> Cg(ns, std::vector<double>(mm, 0.0));
    std::vector<std::vector<double>> Dg(ns, std::vector<double>(m, 0.0));
    std::vector<long double> cs(mm), ds(m);
    for (size_t g = 0; g < ns; g++) {
      std::fill(cs.begin(), cs.end(), 0.0L);
      std::fill(ds.begin(), ds.end(), 0.0L);
      const USig &u = usigs[g];
      if (has_reg) {
        for (int s : u.regs) {
          for (int i = 0; i < m; i++) {
            ds[i] += cp_r[(size_t)s * m + i];
            for (int j = i + 1; j < m; j++) {
              const long double v = 0.5L * cw_r[(size_t)s * mm + (size_t)i * m + j];
              cs[(size_t)i * m + j] += v;
              cs[(size_t)j * m + i] += v;
            }
          }
        }
      }
      if (has_cc && u.r >= 0 && u.s >= 0) {
        if (u.r == u.s) {
          for (int i = 0; i < m; i++) ds[i] += cp_c[(size_t)u.r * m + i];
        }
        const long double *cw_rs = &cw_c[((size_t)u.r * K + u.s) * mm];
        const long double *cw_sr = &cw_c[((size_t)u.s * K + u.r) * mm];
        for (int a = 0; a < m; a++) {
          for (int b = a + 1; b < m; b++) {
            cs[(size_t)a * m + b] += 0.5L * cw_rs[(size_t)a * m + b];
            cs[(size_t)b * m + a] += 0.5L * cw_sr[(size_t)a * m + b];
          }
        }
      }
      for (int i = 0; i < m; i++) Dg[g][i] = (double)ds[i];
      for (size_t idx = 0; idx < mm; idx++) Cg[g][idx] = (double)cs[idx];
    }

    for (int a = 0; a < m; a++) {
      for (int i = 0; i < m; i++) {
        double *lr = L + (1 + (size_t)a * m + i) * n1;
        for (int b = 0; b < m; b++) {
          const int g = usig2[(size_t)a * m + b];
          if (g < 0) continue;
          double *lb = lr + 1 + (size_t)b * m;
          if (b == a) {
            lb[i] += Dg[g][i];
          } else {
            const double *cg = &Cg[g][(size_t)i * m];
            for (int j = 0; j < m; j++) if (j != i) lb[j] += cg[j];
          }
        }
      }
    }
    return true;
  }

  bool cert_term(double scale, double beta, double *Ladd, double &abs_add, double &hsum) override {
    return dense_term((long double)scale * (long double)beta, rnu, cnu, Ladd, abs_add, hsum);
  }

  void snapshot(int slot, double scale, double beta) override {
    if (slot < 0 || slot > 1) return;
    snap_rnu[slot] = rnu;
    snap_cnu[slot] = cnu;
    snap_f[slot] = (long double)scale * (long double)beta;
    snapped[slot] = true;
  }

  int cert_term_at(int slot, double *Ladd, double &abs_add, double &hsum) override {
    if (slot < 0 || slot > 1 || !snapped[slot]) return -1;
    std::vector<double> vr = snap_rnu[slot]; vr.resize(rcuts.size(), 0.0);
    std::vector<double> vc = snap_cnu[slot]; vc.resize(ccuts.size(), 0.0);
    return dense_term(snap_f[slot], vr, vc, Ladd, abs_add, hsum) ? 1 : 0;
  }

  bool stop(int it, double best) override {
    if (record_hist) best_hist.push_back({it, best});
    return false;
  }

  int active_total() const {
    int a = 0;
    for (double v : rnu) a += (v > 0.0);
    for (double v : cnu) a += (v > 0.0);
    return a;
  }

  std::array<int, FAM_COUNT> active_by_family() const {
    std::array<int, FAM_COUNT> a = {};
    for (size_t t = 0; t < rcuts.size(); t++) if (rnu[t] > 0.0) a[rcuts[t].fam]++;
    for (size_t t = 0; t < ccuts.size(); t++) if (cnu[t] > 0.0) a[ccuts[t].fam]++;
    return a;
  }

  std::array<int, FAM_COUNT> pool_by_family() const {
    std::array<int, FAM_COUNT> a = {};
    for (const auto &c : rcuts) a[c.fam]++;
    for (const auto &c : ccuts) a[c.fam]++;
    return a;
  }
};

// ============================================================================
// 5. Unit Tests 2 & 3: Lifted Assembly Validity + Exact Dykstra Moment Checks
// ============================================================================

static void verify_lifted_and_dykstra() {
  const int m = 10, n1 = m * m + 1;
  const size_t nn = (size_t)n1 * n1;
  std::mt19937 rng(424242);

  // Build random overlapping regions + disjoint K=4 cluster partition
  std::vector<std::vector<int>> regs;
  for (int r = 0; r < 6; r++) {
    std::vector<int> loc;
    for (int i = 0; i < m; i++) if (rng() & 1) loc.push_back(i);
    if (loc.size() >= 2 && loc.size() <= (size_t)(m - 2)) regs.push_back(loc);
  }
  ClusterPartition part;
  part.m = m; part.K = 4;
  part.members = {{0, 1, 2}, {3, 4}, {5, 6, 7}, {8, 9}};
  part.cl.resize(m);
  for (int r = 0; r < 4; r++) for (int i : part.members[r]) part.cl[i] = r;

  SepConfig cfg;
  CompositeCutProjector pj(m, regs, &part, cfg);

  // Add cuts from EVERY family!
  for (int s = 0; s < (int)regs.size(); s++) {
    for (int type = 0; type < 4; type++)
      pj.add_reg_cut(s, {0, 2, 5}, make_tri_spec(type), {0, s, type, 0, 2, 5});
    pj.add_reg_cut(s, {0, 1, 3, 6, 8}, make_hyper5_spec({1, 1, 1, -1, -1}), {1, s, 0});
    pj.add_reg_cut(s, {1, 2, 4, 7, 9}, make_hyper5_spec({1, 1, 1, 1, -1}), {1, s, 1});
    pj.add_reg_cut(s, {0, 2, 4, 6, 8}, make_hyper5_spec({1, 1, 1, 1, 1}), {1, s, 2});
    pj.add_reg_cut(s, {0, 1, 2, 3, 4}, make_shifted_k5_spec(1), {2, s, 0});
    pj.add_reg_cut(s, {5, 6, 7, 8, 9}, make_shifted_k5_spec(3), {3, s, 0});
  }
  // Cross-cluster triangles (same, 2+1, 3-distinct) & 5-point cuts
  for (int type = 0; type < 4; type++) {
    pj.add_cc_cut({0, 0, 0}, {1, 4, 7}, make_tri_spec(type), {0, type, 0, 0, 0, 1, 4, 7}, FAM_CC_TRI_SAME);
    pj.add_cc_cut({0, 0, 2}, {0, 3, 8}, make_tri_spec(type), {0, type, 0, 0, 2, 0, 3, 8}, FAM_CC_TRI_21);
    pj.add_cc_cut({0, 2, 3}, {2, 5, 9}, make_tri_spec(type), {0, type, 0, 2, 3, 2, 5, 9}, FAM_CC_TRI_3D);
    pj.add_cc_cut({3, 1, 0}, {0, 4, 6}, make_tri_spec(type), {0, type, 3, 1, 0, 0, 4, 6}, FAM_CC_TRI_3D);
  }
  pj.add_cc_cut({0, 1, 2, 3, 0}, {0, 2, 4, 6, 8}, make_hyper5_spec({1, 1, 1, -1, -1}), {1, 0}, FAM_CC_PENT32);
  pj.add_cc_cut({3, 2, 1, 0, 2}, {1, 3, 5, 7, 9}, make_hyper5_spec({1, 1, 1, 1, -1}), {1, 1}, FAM_CC_PENT41);
  pj.add_cc_cut({0, 1, 2, 3, 1}, {0, 1, 5, 7, 8}, make_hyper5_spec({1, 1, 1, 1, 1}), {1, 2}, FAM_CC_K5_50);
  pj.add_cc_cut({2, 2, 3, 0, 1}, {2, 3, 4, 8, 9}, make_shifted_k5_spec(1), {2, 0}, FAM_CC_K5_12);
  pj.add_cc_cut({1, 0, 3, 2, 0}, {0, 3, 5, 6, 9}, make_shifted_k5_spec(3), {3, 0}, FAM_CC_K5_34);

  // Assign random positive multipliers and check lifted matrix L_add validity on 2,000 permutations!
  std::uniform_real_distribution<double> U(0.1, 3.0);
  for (double &v : pj.rnu) v = U(rng);
  for (double &v : pj.cnu) v = U(rng);
  std::vector<double> Ladd(nn, 0.0);
  double abs_add = 0, hsum = 0;
  bool ok = pj.cert_term(1.0, 1.0, Ladd.data(), abs_add, hsum);
  assert(ok);

  // Symmetry & abs_add check
  double sum_abs = 0;
  for (int r = 0; r < n1; r++)
    for (int c = 0; c < n1; c++) {
      assert(fabs(Ladd[(size_t)r * n1 + c] - Ladd[(size_t)c * n1 + r]) < 1e-14);
      sum_abs += fabs(Ladd[(size_t)r * n1 + c]);
    }
  assert(sum_abs <= abs_add + 1e-9);

  // Check <Ladd, v v^T> - hsum <= 0 on 2,000 random permutations!
  std::vector<int> pi(m), idx(m + 1);
  std::iota(pi.begin(), pi.end(), 0);
  double worst = -HUGE_VAL;
  for (int trial = 0; trial < 2000; trial++) {
    std::shuffle(pi.begin(), pi.end(), rng);
    idx[0] = 0;
    for (int a = 0; a < m; a++) idx[a + 1] = 1 + a * m + pi[a];
    double v = 0;
    for (int r : idx) for (int c : idx) v += Ladd[(size_t)r * n1 + c];
    worst = std::max(worst, v - hsum);
  }
  if (worst > 1e-10) {
    fprintf(stderr, "FATAL: permutation validity failed! worst = %g\n", worst);
    abort();
  }

  // Unit Test 3: Exactness of g2, value(), pstep, and Hildreth incremental moment updates!
  // Build a random symmetric X in [0, 1]
  std::vector<double> X(nn, 0.0), Y(nn, 0.0);
  std::uniform_real_distribution<double> U01(0.0, 1.0);
  for (int r = 0; r < n1; r++)
    for (int c = r; c < n1; c++) X[(size_t)r * n1 + c] = X[(size_t)c * n1 + r] = U01(rng);

  pj.rebuild_sums();
  pj.pstep(X.data(), Y.data(), nullptr, true, true);

  // Verify Y == P(X - G^T nu) directly against Ladd!
  for (int a = 0; a < m; a++)
    for (int i = 0; i < m; i++) {
      size_t r = 1 + (size_t)a * m + i;
      for (int b = 0; b < m; b++)
        for (int j = 0; j < m; j++) {
          size_t c = 1 + (size_t)b * m + j;
          double expected = 0.0;
          if ((a == b && i == j) || (a != b && i != j))
            expected = std::min(1.0, std::max(0.0, X[r * n1 + c] - Ladd[r * n1 + c]));
          if (fabs(Y[r * n1 + c] - expected) > 1e-12) {
            fprintf(stderr, "FATAL: pstep mismatch at (%d,%d),(%d,%d): %g vs %g\n",
                    a, i, b, j, Y[r * n1 + c], expected);
            abort();
          }
        }
    }

  // Check EVERY cut's value(c) == <G_t, Y> - h_t, c.g2 == ||G_t||_F^2,
  // and exactness of incremental Hildreth moment update!
  std::vector<double> Ywork = Y;
  std::vector<double> rnu_save = pj.rnu, cnu_save = pj.cnu;
  const size_t nreg = pj.rcuts.size(), ncc = pj.ccuts.size();
  // Test a subset covering every family
  for (size_t t = 0; t < nreg; t++) {
    std::vector<double> unit_r(nreg, 0.0), unit_c(ncc, 0.0);
    unit_r[t] = 1.0;
    std::vector<double> Gt(nn, 0.0);
    double ab = 0, hs = 0;
    pj.dense_term(1.0L, unit_r, unit_c, Gt.data(), ab, hs);
    double dot = 0, fn2 = 0;
    for (size_t idx2 = 0; idx2 < nn; idx2++) {
      dot += Gt[idx2] * Ywork[idx2];
      fn2 += Gt[idx2] * Gt[idx2];
    }
    assert(fabs(fn2 - pj.rcuts[t].g2) < 1e-11);
    assert(fabs((dot - pj.rcuts[t].h) - pj.reg_value(pj.rcuts[t])) < 1e-11);
  }
  for (size_t t = 0; t < ncc; t++) {
    std::vector<double> unit_r(nreg, 0.0), unit_c(ncc, 0.0);
    unit_c[t] = 1.0;
    std::vector<double> Gt(nn, 0.0);
    double ab = 0, hs = 0;
    pj.dense_term(1.0L, unit_r, unit_c, Gt.data(), ab, hs);
    double dot = 0, fn2 = 0;
    for (size_t idx2 = 0; idx2 < nn; idx2++) {
      dot += Gt[idx2] * Ywork[idx2];
      fn2 += Gt[idx2] * Gt[idx2];
    }
    assert(fabs(fn2 - pj.ccuts[t].g2) < 1e-11);
    assert(fabs((dot - pj.ccuts[t].h) - pj.cc_value(pj.ccuts[t])) < 1e-11);
  }

  // Run one full hpass() and compare updated moments against explicit Y -= sum (d_t G_t)!
  std::vector<double> rnu_before = pj.rnu, cnu_before = pj.cnu;
  pj.hpass();
  std::vector<double> dr(nreg), dc(ncc);
  for (size_t t = 0; t < nreg; t++) dr[t] = pj.rnu[t] - rnu_before[t];
  for (size_t t = 0; t < ncc; t++) dc[t] = pj.cnu[t] - cnu_before[t];
  // Apply exact dense delta: Y_after = Y - sum d_t G_t (handle positive & negative deltas separately)
  std::vector<double> dr_pos(nreg, 0.0), dr_neg(nreg, 0.0), dc_pos(ncc, 0.0), dc_neg(ncc, 0.0);
  for (size_t t = 0; t < nreg; t++) { if (dr[t] > 0) dr_pos[t] = dr[t]; else dr_neg[t] = -dr[t]; }
  for (size_t t = 0; t < ncc; t++) { if (dc[t] > 0) dc_pos[t] = dc[t]; else dc_neg[t] = -dc[t]; }
  std::vector<double> Gpos(nn, 0.0), Gneg(nn, 0.0);
  double ab1 = 0, hs1 = 0, ab2 = 0, hs2 = 0;
  pj.dense_term(1.0L, dr_pos, dc_pos, Gpos.data(), ab1, hs1);
  pj.dense_term(1.0L, dr_neg, dc_neg, Gneg.data(), ab2, hs2);
  for (size_t idx2 = 0; idx2 < nn; idx2++) Ywork[idx2] -= (Gpos[idx2] - Gneg[idx2]);

  // Save hpass-updated moments, then recompute directly from Ywork and compare!
  auto Pag_h = pj.Pag, Wag_h = pj.Wag, Pcl_h = pj.Pcl, Mcl_h = pj.Mcl;
  pj.aggregate_from_Y(Ywork.data());
  double maxerr = 0;
  for (size_t k = 0; k < Pag_h.size(); k++) maxerr = std::max(maxerr, fabs(Pag_h[k] - pj.Pag[k]));
  for (size_t k = 0; k < Wag_h.size(); k++) maxerr = std::max(maxerr, fabs(Wag_h[k] - pj.Wag[k]));
  for (size_t k = 0; k < Pcl_h.size(); k++) maxerr = std::max(maxerr, fabs(Pcl_h[k] - pj.Pcl[k]));
  for (size_t k = 0; k < Mcl_h.size(); k++) maxerr = std::max(maxerr, fabs(Mcl_h[k] - pj.Mcl[k]));
  if (maxerr > 1e-11) {
    fprintf(stderr, "FATAL: Hildreth incremental moment update mismatch! maxerr = %g\n", maxerr);
    abort();
  }
  printf("[SELFTEST] ALL PASSED: truth tables (8 + 32x18), lifted symmetry & 2000 perms (worst=%.3e), "
         "exact pstep/g2/value/Hildreth (maxerr=%.3e)\n", worst, maxerr);
}

// ============================================================================
// 6. Experiment Runner Helpers
// ============================================================================

struct RunMetrics {
  std::string label;
  double lb100 = -HUGE_VAL, lb250 = -HUGE_VAL, lb500 = -HUGE_VAL, lb1000 = -HUGE_VAL;
  double best_lb = -HUGE_VAL;
  double cpu = 0, t_p = 0, t_h = 0, t_sep = 0;
  int iters = 0, pool_reg = 0, pool_cc = 0, active = 0;
  std::array<int, FAM_COUNT> active_fam = {};
  std::array<int, FAM_COUNT> pool_fam = {};
  DNNWarm exit_warm;
};

static double hist_at(const std::vector<std::pair<int, double>> &h, int target) {
  double val = -HUGE_VAL;
  for (const auto &kv : h) {
    if (kv.first <= target) val = std::max(val, kv.second);
  }
  return val;
}

static DNNParams make_base_params(const std::string &preset, int max_iter) {
  DNNParams par;
  par.max_iter = max_iter;
  par.check_every = 10;
  par.hopeless_after = 0;
  par.hopeless_gap_ratio = 0;
  par.lazycert = 0;
  par.cp_lazycert = 0;
  par.cross = 0;
  par.verbose = 0;
  if (preset == "tai80") {
    par.gamma1 = 1.0;
    par.gamma = 1.0;
    par.cheb_degree = 3;
    par.tight_lam = 2;
    par.beta = 0.21;
    par.refresh = 120;
    par.beta_sched = "w=0.36,wc=2.88";
  } else {
    // Stock bound_lab/regions default (matches r25b/r30b/r35b/r40b_comb.log)
    par.gamma1 = 0.0;
    par.gamma = 1.618;
    par.cheb_degree = 2;
    par.tight_lam = 0;
    par.beta = 0.3;
    par.refresh = 20;
    par.beta_sched = NULL;
  }
  return par;
}

static RunMetrics run_cp_experiment(const std::string &label, QAP *qap, double cutoff,
                                    const DNNWarm &start_warm, double first_lb,
                                    const std::string &preset, int cp_iters,
                                    const std::vector<std::vector<int>> &regions,
                                    const ClusterPartition *part, const SepConfig &cfg,
                                    bool save_exit_warm = false) {
  const int m = qap->A->m;
  RunMetrics rm;
  rm.label = label;
  const double t0 = tcpu();
  CompositeCutProjector pj(m, regions, part, cfg);
  pj.aggregate_from_Y(start_warm.Y.data());
  pj.separate_all(true);

  DNNParams par = make_base_params(preset, cp_iters);
  par.ycuts = &pj;
  par.warm_primal = 1;
  par.cut_round = 1;

  DNNWarm out_warm;
  DNNResult res = dnn_bound(qap->A, qap->B, qap->C, qap->shift, cutoff, par, &start_warm,
                            save_exit_warm ? &out_warm : nullptr);
  rm.cpu = tcpu() - t0;
  rm.iters = res.iterations;
  rm.best_lb = std::max(first_lb, res.lb);
  rm.lb100 = std::max(first_lb, hist_at(pj.best_hist, 100));
  rm.lb250 = std::max(first_lb, hist_at(pj.best_hist, 250));
  rm.lb500 = std::max(first_lb, hist_at(pj.best_hist, 500));
  rm.lb1000 = std::max(first_lb, hist_at(pj.best_hist, 1000));
  rm.pool_reg = (int)pj.rcuts.size();
  rm.pool_cc = (int)pj.ccuts.size();
  rm.active = pj.active_total();
  rm.active_fam = pj.active_by_family();
  rm.pool_fam = pj.pool_by_family();
  rm.t_p = pj.t_p; rm.t_h = pj.t_h; rm.t_sep = pj.t_sep;
  if (save_exit_warm) rm.exit_warm = std::move(out_warm);
  return rm;
}

static void print_metrics(const RunMetrics &rm, double opt, double plain_lb, int cp_iters) {
  auto pct = [&](double lb) {
    return (opt > plain_lb) ? 100.0 * (lb - plain_lb) / (opt - plain_lb) : 0.0;
  };
  printf("RUN %-32s | @100 %11.0f | @250 %11.0f | @500 %11.0f",
         rm.label.c_str(), rm.lb100, rm.lb250, rm.lb500);
  if (cp_iters >= 1000) printf(" | @1000 %11.0f", rm.lb1000);
  printf(" | gap %9.0f (%.2f%%, closed %.1f%%) | pool %d+%d act %d | cpu %.1fs (p=%.1f h=%.1f sep=%.1f)\n",
         opt - rm.best_lb, 100.0 * (opt - rm.best_lb) / opt, pct(rm.best_lb),
         rm.pool_reg, rm.pool_cc, rm.active, rm.cpu, rm.t_p, rm.t_h, rm.t_sep);
  // Print active breakdown if multiple families present
  int nf = 0;
  for (int f = 0; f < FAM_COUNT; f++) if (rm.pool_fam[f] > 0) nf++;
  if (nf > 1) {
    printf("    families (pool/act):");
    for (int f = 0; f < FAM_COUNT; f++)
      if (rm.pool_fam[f] > 0) printf(" %s=%d/%d", family_name(f), rm.pool_fam[f], rm.active_fam[f]);
    printf("\n");
  }
  fflush(stdout);
}

static void run_violation_oracle(const std::string &tag, const QAP *qap, const DNNWarm &warm,
                                 const std::vector<std::vector<int>> &comb_regs,
                                 const std::vector<int> &Ks) {
  const int m = qap->A->m;
  printf("\n--- VIOLATION ORACLE @ %s (m=%d) ---\n", tag.c_str(), m);
  // 1. Regional triangles + exact 5-pt pentagonal + K5 on comb regions
  {
    SepConfig cfg;
    cfg.reg_pent_include_k5 = true;
    cfg.reg_pent_include_shifted_k5 = true;
    CompositeCutProjector pj(m, comb_regs, nullptr, cfg);
    pj.aggregate_from_Y(warm.Y.data());
    ViolReport rep;
    double t0 = tcpu();
    pj.separate_reg_tri(0, &rep);
    double t1 = tcpu();
    pj.separate_reg_pent(0, &rep);
    double t2 = tcpu();
    printf("  [comb %zu regions] tri: cnt=%lld max=%.5f (%.2fs) | "
           "pent32: cnt=%lld max=%.5f | pent41: cnt=%lld max=%.5f | "
           "k5_50: cnt=%lld max=%.5f | k5_12: cnt=%lld max=%.5f | k5_34: cnt=%lld max=%.5f (%.2fs)\n",
           comb_regs.size(),
           rep.count[FAM_REG_TRI], rep.maxv[FAM_REG_TRI], t1 - t0,
           rep.count[FAM_REG_PENT32], rep.maxv[FAM_REG_PENT32],
           rep.count[FAM_REG_PENT41], rep.maxv[FAM_REG_PENT41],
           rep.count[FAM_REG_K5_50], rep.maxv[FAM_REG_K5_50],
           rep.count[FAM_REG_K5_12], rep.maxv[FAM_REG_K5_12],
           rep.count[FAM_REG_K5_34], rep.maxv[FAM_REG_K5_34], t2 - t1);
  }
  // 2. Cross-cluster triangles & 5-pt pentagonal/K5 for each K (UPGMA)
  for (int K : Ks) {
    ClusterPartition part = cluster_locations(qap->A, K, false);
    SepConfig cfg;
    CompositeCutProjector pj(m, {}, &part, cfg);
    pj.aggregate_from_Y(warm.Y.data());
    ViolReport rep;
    double t0 = tcpu();
    pj.separate_cc_tri(0, &rep);
    double t1 = tcpu();
    pj.separate_cc_pent(0, &rep);
    double t2 = tcpu();
    printf("  [CC UPGMA K=%d sizes=", K);
    for (int r = 0; r < K; r++) printf("%s%zu", r ? "," : "", part.members[r].size());
    printf("] same: cnt=%lld max=%.5f | 2+1: cnt=%lld max=%.5f | 3-dist: cnt=%lld max=%.5f (%.2fs) | "
           "cc_pent32: cnt=%lld max=%.5f | cc_pent41: cnt=%lld max=%.5f | cc_k5: cnt=%lld max=%.5f (%.2fs)\n",
           rep.count[FAM_CC_TRI_SAME], rep.maxv[FAM_CC_TRI_SAME],
           rep.count[FAM_CC_TRI_21], rep.maxv[FAM_CC_TRI_21],
           rep.count[FAM_CC_TRI_3D], rep.maxv[FAM_CC_TRI_3D], t1 - t0,
           rep.count[FAM_CC_PENT32], rep.maxv[FAM_CC_PENT32],
           rep.count[FAM_CC_PENT41], rep.maxv[FAM_CC_PENT41],
           rep.count[FAM_CC_K5_50], rep.maxv[FAM_CC_K5_50], t2 - t1);
  }
  fflush(stdout);
}

}  // namespace

int main(int argc, char **argv) {
  dnn_set_blas_threads(1);
  verify_all_inequalities();
  verify_lifted_and_dykstra();

  std::string inst = "";
  double opt = 0;
  std::string preset = "default";
  int warm_iters = 300;
  int cp_iters = 500;
  int K_cc = 5;
  bool run_line4_cap = false;
  bool run_stock_check = false;
  bool only_selftest = false;
  bool run_k_sweep = false;
  bool single_link = false;
  std::string only_mode = "all";
  std::string warm_file = "";
  std::string configs_str = "";

  for (int i = 1; i < argc; i++) {
    std::string a = argv[i];
    if (a == "--selftest") only_selftest = true;
    else if (a == "--inst" && i + 1 < argc) inst = argv[++i];
    else if (a == "--opt" && i + 1 < argc) opt = atof(argv[++i]);
    else if (a == "--preset" && i + 1 < argc) preset = argv[++i];
    else if (a == "--warm" && i + 1 < argc) warm_iters = atoi(argv[++i]);
    else if (a == "--cp" && i + 1 < argc) cp_iters = atoi(argv[++i]);
    else if (a == "--K" && i + 1 < argc) K_cc = atoi(argv[++i]);
    else if (a == "--line4") run_line4_cap = true;
    else if (a == "--stock-check") run_stock_check = true;
    else if (a == "--k-sweep") run_k_sweep = true;
    else if (a == "--single") single_link = true;
    else if (a == "--mode" && i + 1 < argc) only_mode = argv[++i];
    else if (a == "--warm-file" && i + 1 < argc) warm_file = argv[++i];
    else if (a == "--configs" && i + 1 < argc) configs_str = argv[++i];
  }

  auto want_cfg = [&](const std::string &name) -> bool {
    if (configs_str.empty()) return false;
    std::istringstream iss(configs_str);
    std::string tok;
    while (std::getline(iss, tok, ',')) if (tok == name) return true;
    return false;
  };
  const bool use_configs = !configs_str.empty();

  if (only_selftest || inst.empty()) return 0;

  // Known optima for convenience if --opt omitted
  if (opt <= 0) {
    if (inst == "tai25b") opt = 344355646.0;
    else if (inst == "tai30b") opt = 637117113.0;
    else if (inst == "tai35b") opt = 283315445.0;
    else if (inst == "tai40b") opt = 637250948.0;
    else { fprintf(stderr, "Specify --opt for %s\n", inst.c_str()); return 2; }
  }

  std::string qap_path = "../../../qaplib/" + inst + ".dat";
  std::string reg_dir = "../../bound_lab/regions/regions/";
  std::string comb_path = reg_dir + inst + ".comb.txt";
  std::string line4_path = reg_dir + inst + ".line4.txt";
  std::string top_path = reg_dir + inst + ".top.txt";

  std::vector<char> pbuf(qap_path.begin(), qap_path.end());
  pbuf.push_back(0);
  QAP *qap = readQAPLIB(pbuf.data());
  if (!qap) { fprintf(stderr, "Cannot read %s\n", qap_path.c_str()); return 2; }
  symmetrize_QAP(qap);
  const int m = qap->A->m;
  const double cutoff = 2.0 * opt;  // never fathom prematurely so full trajectory is measured

  auto comb_regs = load_regions_files({comb_path}, m);
  auto line4top_regs = load_regions_files({line4_path, top_path}, m);

  printf("\n================================================================================\n");
  printf("INSTANCE %s (m=%d, opt=%.0f) | preset=%s | warm=%d | cp=%d | K=%d (%s) | comb=%zu regs | line4+top=%zu regs\n",
         inst.c_str(), m, opt, preset.c_str(), warm_iters, cp_iters, K_cc,
         single_link ? "single" : "UPGMA", comb_regs.size(), line4top_regs.size());
  printf("================================================================================\n");
  fflush(stdout);

  // Shared uncut first solve (cached to warm_file if provided)
  DNNWarm warm0;
  double first_lb = -HUGE_VAL, first_primal = HUGE_VAL;
  bool loaded_warm = false;
  if (!warm_file.empty()) {
    std::ifstream tf(warm_file + ".meta");
    if (tf && dnn_warm_read_bin(warm_file.c_str(), warm0) && warm0.m == m) {
      tf >> first_lb >> first_primal;
      loaded_warm = true;
      printf("FIRST_SOLVE (loaded %s): lb=%.2f primal=%.2f\n", warm_file.c_str(), first_lb, first_primal);
      fflush(stdout);
    }
  }
  if (!loaded_warm) {
    DNNParams p0 = make_base_params(preset, warm_iters);
    const double t0 = tcpu();
    DNNResult r0 = dnn_bound(qap->A, qap->B, qap->C, qap->shift, cutoff, p0, nullptr, &warm0);
    first_lb = r0.lb;
    first_primal = r0.primal;
    printf("FIRST_SOLVE (%d iters): lb=%.2f primal=%.2f status=%s cpu=%.1fs\n",
           r0.iterations, r0.lb, r0.primal, dnn_status_name(r0.status), tcpu() - t0);
    fflush(stdout);
    if (!warm_file.empty()) {
      dnn_warm_write_bin(warm_file.c_str(), warm0, 64);
      std::ofstream tf(warm_file + ".meta");
      tf.precision(17);
      tf << first_lb << " " << first_primal << "\n";
    }
  }

  // Optional exact cross-check against Cognac's stock dnn_cut_cp()
  if (run_stock_check) {
    DNNCutParams cp;
    cp.regions = comb_regs;
    cp.side = 0;
    cp.warm_primal = 1;
    cp.kcuts = 1000;
    cp.cp_every = 100;
    cp.cp_k = 1000;
    cp.cp_iters = cp_iters;
    cp.trace_hist = true;
    DNNWarm w_stock = warm0;
    std::vector<int> free_orig(m);
    std::iota(free_orig.begin(), free_orig.end(), 0);
    DNNParams pb = make_base_params(preset, cp_iters);
    DNNCutResult cr = dnn_cut_cp(qap->A, qap->B, qap->C, qap->shift, cutoff, pb, free_orig, m, cp, &w_stock, first_lb, first_primal);
    printf("STOCK_DNN_CUT_CP (%s comb): @100=%.0f @250=%.0f @500=%.0f best=%.2f active=%d cpu=%.1fs\n",
           inst.c_str(), hist_at(cr.hist, 100), hist_at(cr.hist, 250), hist_at(cr.hist, 500),
           cr.best_lb, cr.active, cr.cpu);
    fflush(stdout);
  }

  // 0. Stock comb baseline (save exit warm for violation oracle if needed!)
  const bool need_comb = (!use_configs) || want_cfg("comb") || want_cfg("oracle");
  RunMetrics m_comb;
  if (need_comb) {
    SepConfig cfg_comb;
    cfg_comb.enable_reg_tri = true;
    cfg_comb.reg_tri_init_k = 1000;
    cfg_comb.reg_tri_cp_k = 1000;
    cfg_comb.sep_every = 100;
    m_comb = run_cp_experiment("0_comb_baseline (100:1000)", qap, cutoff, warm0, first_lb,
                               preset, cp_iters, comb_regs, nullptr, cfg_comb, true);
    print_metrics(m_comb, opt, first_lb, cp_iters);
    assert(m_comb.best_lb <= opt + 1.0);
  }

  // Violation oracle at BOTH initial uncut iterate and converged comb exit iterate!
  if ((!use_configs && (only_mode == "all" || only_mode == "oracle")) || want_cfg("oracle")) {
    std::vector<int> ks = {3, 5, 6};
    if (m >= 35) ks.push_back(7);
    run_violation_oracle(inst + " FIRST_SOLVE (uncut)", qap, warm0, comb_regs, ks);
    run_violation_oracle(inst + " COMB_EXIT (after " + std::to_string(cp_iters) + " CP)",
                         qap, m_comb.exit_warm, comb_regs, ks);
  }

  // IDEA 1: Cross-Cluster (Mixed-Region) Triangles
  const bool run_i1_any = (!use_configs && (only_mode == "all" || only_mode == "idea1")) ||
                          want_cfg("cc_only") || want_cfg("comb_cc") || want_cfg("comb_ccmix");
  if (run_i1_any) {
    std::vector<int> ks_to_run = run_k_sweep ? std::vector<int>{3, 5, 6, 7} : std::vector<int>{K_cc};
    for (int K : ks_to_run) {
      if (K >= m) continue;
      ClusterPartition part = cluster_locations(qap->A, K, single_link);
      printf("\n[Cluster Partition %s K=%d] sizes:", single_link ? "single" : "UPGMA", K);
      for (int r = 0; r < K; r++) printf(" %zu", part.members[r].size());
      printf("\n");

      // (1a) Cross-Cluster Triangles ALONE (100:1000)
      if (!use_configs || want_cfg("cc_only")) {
        SepConfig cfg;
        cfg.enable_cc_tri = true;
        cfg.cc_tri_mixed_only = false;
        cfg.cc_tri_init_k = 1000;
        cfg.cc_tri_cp_k = 1000;
        cfg.sep_every = 100;
        RunMetrics rm = run_cp_experiment("1a_CC_only_K" + std::to_string(K) + " (100:1000)",
                                          qap, cutoff, warm0, first_lb, preset, cp_iters, {}, &part, cfg);
        print_metrics(rm, opt, first_lb, cp_iters);
        assert(rm.best_lb <= opt + 1.0);
      }

      // (1b) comb + Cross-Cluster Triangles COMBINED (dedicated quotas: 1000 comb + 1000 CC)
      if (!use_configs || want_cfg("comb_cc")) {
        SepConfig cfg;
        cfg.enable_reg_tri = true;
        cfg.reg_tri_init_k = 1000;
        cfg.reg_tri_cp_k = 1000;
        cfg.enable_cc_tri = true;
        cfg.cc_tri_mixed_only = false;
        cfg.cc_tri_init_k = 1000;
        cfg.cc_tri_cp_k = 1000;
        cfg.sep_every = 100;
        RunMetrics rm = run_cp_experiment("1b_comb+CC_K" + std::to_string(K) + " (1000+1000)",
                                          qap, cutoff, warm0, first_lb, preset, cp_iters, comb_regs, &part, cfg);
        print_metrics(rm, opt, first_lb, cp_iters);
        assert(rm.best_lb <= opt + 1.0);
      }

      // (1b-mixed) comb + Mixed-Only Cross-Cluster Triangles (dedicated quotas: 1000 comb + 1000 mixed CC)
      if ((!use_configs && !run_k_sweep) || want_cfg("comb_ccmix")) {
        SepConfig cfg;
        cfg.enable_reg_tri = true;
        cfg.reg_tri_init_k = 1000;
        cfg.reg_tri_cp_k = 1000;
        cfg.enable_cc_tri = true;
        cfg.cc_tri_mixed_only = true;
        cfg.cc_tri_init_k = 1000;
        cfg.cc_tri_cp_k = 1000;
        cfg.sep_every = 100;
        RunMetrics rm = run_cp_experiment("1b_comb+CCmix_K" + std::to_string(K) + " (1000+1000)",
                                          qap, cutoff, warm0, first_lb, preset, cp_iters, comb_regs, &part, cfg);
        print_metrics(rm, opt, first_lb, cp_iters);
        assert(rm.best_lb <= opt + 1.0);
      }
    }
  }

  // IDEA 2: 5-Point Pentagonal Hypermetric & K5 Odd-Clique Cuts
  if ((!use_configs && (only_mode == "all" || only_mode == "idea2")) ||
      want_cfg("comb_pent") || want_cfg("all_cuts")) {
    // (2a) comb + Regional Pentagonal & K5 (dedicated quotas: 1000 tri + 500 pent/K5)
    if (!use_configs || want_cfg("comb_pent")) {
      SepConfig cfg;
      cfg.enable_reg_tri = true;
      cfg.reg_tri_init_k = 1000;
      cfg.reg_tri_cp_k = 1000;
      cfg.enable_reg_pent = true;
      cfg.reg_pent_init_k = 500;
      cfg.reg_pent_cp_k = 500;
      cfg.reg_pent_include_k5 = true;
      cfg.reg_pent_include_shifted_k5 = true;
      cfg.sep_every = 100;
      RunMetrics rm = run_cp_experiment("2a_comb+PentK5 (1000+500)",
                                        qap, cutoff, warm0, first_lb, preset, cp_iters, comb_regs, nullptr, cfg);
      print_metrics(rm, opt, first_lb, cp_iters);
      assert(rm.best_lb <= opt + 1.0);
    }

    // (2b) comb + Cross-Cluster Triangles + Regional Pentagonal/K5 + CC Pentagonal/K5
    if (!use_configs || want_cfg("all_cuts")) {
      ClusterPartition part = cluster_locations(qap->A, K_cc, single_link);
      SepConfig cfg;
      cfg.enable_reg_tri = true;
      cfg.reg_tri_init_k = 1000;
      cfg.reg_tri_cp_k = 1000;
      cfg.enable_cc_tri = true;
      cfg.cc_tri_mixed_only = true;
      cfg.cc_tri_init_k = 1000;
      cfg.cc_tri_cp_k = 1000;
      cfg.enable_reg_pent = true;
      cfg.reg_pent_init_k = 500;
      cfg.reg_pent_cp_k = 500;
      cfg.enable_cc_pent = true;
      cfg.cc_pent_init_k = 300;
      cfg.cc_pent_cp_k = 300;
      cfg.sep_every = 100;
      RunMetrics rm = run_cp_experiment("2b_ALL_comb+CC+PentK5_K" + std::to_string(K_cc),
                                        qap, cutoff, warm0, first_lb, preset, cp_iters, comb_regs, &part, cfg);
      print_metrics(rm, opt, first_lb, cp_iters);
      assert(rm.best_lb <= opt + 1.0);
    }
  }

  // IDEA 3: 2-D Regions + Higher Cut Cap (line4 + top at 100:1000 vs 100:2500)
  if ((!use_configs && (run_line4_cap || only_mode == "idea3")) ||
      want_cfg("comb_hi") || want_cfg("line4_1000") || want_cfg("line4_2500")) {
    if (!use_configs || want_cfg("comb_hi")) {
      SepConfig cfg;
      cfg.enable_reg_tri = true;
      cfg.reg_tri_init_k = 2500;
      cfg.reg_tri_cp_k = 2500;
      cfg.sep_every = 100;
      RunMetrics rm = run_cp_experiment("3a_comb_hiCap (100:2500)",
                                        qap, cutoff, warm0, first_lb, preset, cp_iters, comb_regs, nullptr, cfg);
      print_metrics(rm, opt, first_lb, cp_iters);
      assert(rm.best_lb <= opt + 1.0);
    }
    if (!use_configs || want_cfg("line4_1000")) {
      SepConfig cfg;
      cfg.enable_reg_tri = true;
      cfg.reg_tri_init_k = 1000;
      cfg.reg_tri_cp_k = 1000;
      cfg.sep_every = 100;
      RunMetrics rm = run_cp_experiment("3b_line4+top (100:1000)",
                                        qap, cutoff, warm0, first_lb, preset, cp_iters, line4top_regs, nullptr, cfg);
      print_metrics(rm, opt, first_lb, cp_iters);
      assert(rm.best_lb <= opt + 1.0);
    }
    if (!use_configs || want_cfg("line4_2500")) {
      SepConfig cfg;
      cfg.enable_reg_tri = true;
      cfg.reg_tri_init_k = 2500;
      cfg.reg_tri_cp_k = 2500;
      cfg.sep_every = 100;
      RunMetrics rm = run_cp_experiment("3c_line4+top (100:2500)",
                                        qap, cutoff, warm0, first_lb, preset, cp_iters, line4top_regs, nullptr, cfg);
      print_metrics(rm, opt, first_lb, cp_iters);
      assert(rm.best_lb <= opt + 1.0);
    }
  }

  delete qap;
  return 0;
}
