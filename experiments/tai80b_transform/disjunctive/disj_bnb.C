#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <fstream>
#include <iostream>
#include <limits>
#include <memory>
#include <numeric>
#include <queue>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

#include "assign.h"
#include "branch.h"
#include "dnn.h"
#include "dnncut.h"
#include "mat.h"
#include "qap.h"
#include "qpbnd.h"
#include "util.h"

namespace {

static double cpu_now() {
  struct timespec ts;
  clock_gettime(CLOCK_THREAD_CPUTIME_ID, &ts);
  return ts.tv_sec + 1e-9 * ts.tv_nsec;
}

static std::vector<std::vector<int>> load_regions(const std::string &path) {
  std::vector<std::vector<int>> out;
  FILE *f = fopen(path.c_str(), "r");
  if (!f) {
    fprintf(stderr, "ERROR: cannot open regions file %s\n", path.c_str());
    exit(2);
  }
  char line[1 << 14];
  while (fgets(line, sizeof line, f)) {
    if (char *h = strchr(line, '#')) *h = 0;
    std::vector<int> r;
    char *q = line;
    for (;;) {
      char *end;
      long x = strtol(q, &end, 10);
      if (end == q) break;
      r.push_back((int)x);
      q = end;
    }
    if (!r.empty()) out.push_back(r);
  }
  fclose(f);
  return out;
}

struct SolInfo {
  bool loaded = false;
  double opt = 0.0;
  std::vector<int> perm;  // 0-based: perm[loc] = fac
};

static SolInfo load_sln(const std::string &path, int n) {
  SolInfo s;
  std::ifstream in(path);
  if (!in) {
    fprintf(stderr, "ERROR: cannot open sln file %s\n", path.c_str());
    exit(2);
  }
  int sn = 0;
  in >> sn >> s.opt;
  if (sn != n) {
    fprintf(stderr, "ERROR: sln n=%d != instance n=%d\n", sn, n);
    exit(2);
  }
  s.perm.resize(n);
  for (int i = 0; i < n; ++i) {
    int v = 0;
    in >> v;
    s.perm[i] = v - 1;
  }
  s.loaded = true;
  return s;
}

// Compute UPGMA clusters of locations from symmetric distance matrix A.
// If k_req > 0, stop when exactly k_req clusters remain.
// If k_req == 0, stop when min average inter-cluster distance > auto_frac * diam (min 2 clusters).
static std::vector<std::vector<int>> compute_upgma_clusters(const MAT *A, int k_req, double auto_frac = 0.15) {
  const int n = A->m;
  double diam = 0.0;
  for (int i = 0; i < n; ++i)
    for (int j = 0; j < n; ++j) diam = std::max(diam, A->me[i][j]);

  std::vector<std::vector<int>> cl(n);
  for (int i = 0; i < n; ++i) cl[i] = {i};

  while ((int)cl.size() > 1) {
    if (k_req > 0 && (int)cl.size() <= k_req) break;
    double best_d = 1e300;
    int bi = -1, bj = -1;
    for (int i = 0; i < (int)cl.size(); ++i) {
      for (int j = i + 1; j < (int)cl.size(); ++j) {
        double sum = 0.0;
        for (int u : cl[i])
          for (int v : cl[j]) sum += A->me[u][v];
        double d = sum / (double)(cl[i].size() * cl[j].size());
        if (d < best_d) {
          best_d = d;
          bi = i;
          bj = j;
        }
      }
    }
    if (k_req == 0 && (int)cl.size() <= 8 && best_d > auto_frac * diam) break;
    cl[bi].insert(cl[bi].end(), cl[bj].begin(), cl[bj].end());
    std::sort(cl[bi].begin(), cl[bi].end());
    cl.erase(cl.begin() + bj);
  }
  // Sort clusters by size descending, then first element ascending for determinism.
  std::sort(cl.begin(), cl.end(), [](const std::vector<int> &a, const std::vector<int> &b) {
    if (a.size() != b.size()) return a.size() > b.size();
    return a[0] < b[0];
  });
  return cl;
}

// Classical 2-D MDS of distance matrix A using Jacobi eigendecomposition.
static void compute_mds2d(const MAT *A, std::vector<double> &mx, std::vector<double> &my) {
  const int n = A->m;
  std::vector<double> D2((size_t)n * n, 0.0);
  std::vector<double> row_mean(n, 0.0);
  double grand_mean = 0.0;
  for (int i = 0; i < n; ++i) {
    for (int j = 0; j < n; ++j) {
      double d = A->me[i][j];
      D2[(size_t)i * n + j] = d * d;
      row_mean[i] += d * d;
    }
    row_mean[i] /= n;
    grand_mean += row_mean[i];
  }
  grand_mean /= n;

  // Gram matrix G = -0.5 * J D^2 J
  std::vector<double> G((size_t)n * n, 0.0);
  for (int i = 0; i < n; ++i)
    for (int j = 0; j < n; ++j)
      G[(size_t)i * n + j] = -0.5 * (D2[(size_t)i * n + j] - row_mean[i] - row_mean[j] + grand_mean);

  // Jacobi symmetric eigensolver
  std::vector<double> V((size_t)n * n, 0.0);
  for (int i = 0; i < n; ++i) V[(size_t)i * n + i] = 1.0;

  for (int sweep = 0; sweep < 100; ++sweep) {
    double off = 0.0;
    for (int p = 0; p < n; ++p)
      for (int q = p + 1; q < n; ++q) off += G[(size_t)p * n + q] * G[(size_t)p * n + q];
    if (off < 1e-20) break;
    for (int p = 0; p < n; ++p) {
      for (int q = p + 1; q < n; ++q) {
        double apq = G[(size_t)p * n + q];
        if (fabs(apq) < 1e-15) continue;
        double app = G[(size_t)p * n + p], aqq = G[(size_t)q * n + q];
        double tau = (aqq - app) / (2.0 * apq);
        double t = (tau >= 0.0 ? 1.0 : -1.0) / (fabs(tau) + sqrt(1.0 + tau * tau));
        double c = 1.0 / sqrt(1.0 + t * t);
        double s = t * c;
        G[(size_t)p * n + p] = app - t * apq;
        G[(size_t)q * n + q] = aqq + t * apq;
        G[(size_t)p * n + q] = G[(size_t)q * n + p] = 0.0;
        for (int r = 0; r < n; ++r) {
          if (r == p || r == q) continue;
          double arp = G[(size_t)r * n + p], arq = G[(size_t)r * n + q];
          G[(size_t)r * n + p] = G[(size_t)p * n + r] = c * arp - s * arq;
          G[(size_t)r * n + q] = G[(size_t)q * n + r] = s * arp + c * arq;
        }
        for (int r = 0; r < n; ++r) {
          double vrp = V[(size_t)r * n + p], vrq = V[(size_t)r * n + q];
          V[(size_t)r * n + p] = c * vrp - s * vrq;
          V[(size_t)r * n + q] = s * vrp + c * vrq;
        }
      }
    }
  }
  std::vector<int> ord(n);
  std::iota(ord.begin(), ord.end(), 0);
  std::sort(ord.begin(), ord.end(), [&](int a, int b) { return G[(size_t)a * n + a] > G[(size_t)b * n + b]; });
  mx.assign(n, 0.0);
  my.assign(n, 0.0);
  double l0 = std::max(0.0, G[(size_t)ord[0] * n + ord[0]]);
  double l1 = n > 1 ? std::max(0.0, G[(size_t)ord[1] * n + ord[1]]) : 0.0;
  for (int i = 0; i < n; ++i) {
    mx[i] = V[(size_t)i * n + ord[0]] * sqrt(l0);
    if (n > 1) my[i] = V[(size_t)i * n + ord[1]] * sqrt(l1);
  }
}

enum class BranchMode { Cell, BinCluster, KWayCluster, HalfSpace, All };

struct Config {
  std::string qap_file;
  std::string regions_file;
  std::string sln_file;
  std::string save_root;
  std::string load_root;
  BranchMode mode = BranchMode::Cell;
  std::string beta_sched = "w=0.36";
  double cutoff_override = -1.0;
  bool fixed_cutoff = false;  // if false: inc starts at opt+1 (cutoff=opt+0.05) and updates on finding opt
  int root_cp_iters = 1000;
  int child_cp_iters = 600;
  int stall_rounds = 3;
  int stall_iters = 100;
  double stall_factor = 3.0;
  int k_clusters = 0;         // 0 = auto (UPGMA at 0.15*diam)
  double auto_frac = 0.15;
  int cell_rule = 9;          // 9 = Rule 9 (QPB lookahead on top xbar lines), 8 = pure xbar max sum-sq
  int warm_elim_mode = 1;     // 0 = raw parent Y, 1 = zero newly eliminated rows/cols in Y, 2 = condition Y on branch
  bool use_gac = true;        // Regin alldiff GAC propagation
  bool flow_weighted = true;  // flow(a) * min(z, 1-z) vs min(z, 1-z)
  double frac_lo = 0.10;
  double frac_hi = 0.90;
  int leaf_m = 3;
  int max_depth = 1000;
  int max_nodes = 10000000;
  bool bfs = false;
  bool verbose = false;
};

struct Node {
  QAPAssignment assign;
  std::vector<unsigned char> elim_orig;  // n x n: 1 = forbidden
  int depth = 0;
  double lb = -HUGE_VAL;
  double priority = 0.0;  // higher = explore sooner in DFS (e.g., primal mass)
  std::shared_ptr<DNNWarm> parent_warm;
  std::shared_ptr<DNNPool> parent_pool;
  // Original-index mapping of parent_warm's free rows/cols, and fixes applied since parent_warm
  std::vector<int> parent_free_rows;
  std::vector<int> parent_free_cols;
  std::vector<std::pair<int, int>> fixes_since_parent;
  // Optional conditioning info for warm_elim_mode == 2: branched col and its allowed orig rows
  int branch_col = -1;
  std::vector<int> branch_allowed_rows;
  std::string tag;

  Node(int n) : assign(n), elim_orig((size_t)n * n, 0) {}
};

struct DepthStat {
  long long nodes = 0;
  long long fathomed = 0;
  long long branched = 0;
  long long disj_branched = 0;
  long long cell_branched = 0;
  long long infeas_prop = 0;
  double min_lb = HUGE_VAL;
  double max_lb = -HUGE_VAL;
  double sum_lb = 0.0;
  long long lb_cnt = 0;
  long long admm_iters = 0;
  long long cp_iters = 0;
  double cpu = 0.0;
};

struct Stats {
  long long nodes_visited = 0;
  long long nodes_fathomed_dnn = 0;
  long long nodes_fathomed_cp = 0;
  long long nodes_fathomed_infeas = 0;
  long long nodes_leaf = 0;
  long long nodes_depth_cap = 0;
  long long nodes_branched = 0;
  long long disj_branches = 0;
  long long cell_branches = 0;
  long long total_children_created = 0;
  long long forced_fixings = 0;
  long long gac_elims = 0;
  long long dnn_iters = 0;
  long long cp_iters = 0;
  double dnn_cpu = 0.0;
  double cp_cpu = 0.0;
  double branch_cpu = 0.0;
  int max_depth_seen = 0;
  int min_m_seen = 10000;
  std::vector<DepthStat> by_depth;

  void ensure_depth(int d) {
    if ((int)by_depth.size() <= d) by_depth.resize(d + 1);
  }
};

static bool node_contains_perm(const Node &nd, const std::vector<int> &perm) {
  const int n = nd.assign.n;
  for (int i = 0; i < n; ++i) {
    int a = perm[i];
    if (nd.assign.p[i] != NONE) {
      if (nd.assign.p[i] != a) return false;
    } else {
      if (nd.assign.pinv[a] != NONE) return false;
      if (nd.elim_orig[(size_t)i * n + a]) return false;
    }
  }
  return true;
}

// Bipartite maximum matching + Regin GAC + forced-fixing propagation.
// Returns false if infeasible (no perfect matching).
static bool propagate(Node &nd, bool use_gac, long long &forced_cnt, long long &gac_cnt) {
  const int n = nd.assign.n;
  for (;;) {
    std::vector<int> fr, fc;
    for (int i = 0; i < n; ++i) {
      if (nd.assign.p[i] == NONE) fr.push_back(i);
      if (nd.assign.pinv[i] == NONE) fc.push_back(i);
    }
    const int m = (int)fr.size();
    if (m == 0) return true;

    // 1. Unit propagation first (fast & clean)
    bool fixed_any = false;
    for (int lr = 0; lr < m; ++lr) {
      int r = fr[lr], cnt = 0, last_c = -1;
      for (int lc = 0; lc < m; ++lc) {
        if (!nd.elim_orig[(size_t)r * n + fc[lc]]) {
          cnt++;
          last_c = fc[lc];
        }
      }
      if (cnt == 0) return false;
      if (cnt == 1 && nd.assign.p[r] == NONE && nd.assign.pinv[last_c] == NONE) {
        nd.assign.fix(r, last_c);
        nd.fixes_since_parent.push_back({r, last_c});
        forced_cnt++;
        fixed_any = true;
      }
    }
    if (fixed_any) continue;
    for (int lc = 0; lc < m; ++lc) {
      int c = fc[lc], cnt = 0, last_r = -1;
      for (int lr = 0; lr < m; ++lr) {
        if (!nd.elim_orig[(size_t)fr[lr] * n + c]) {
          cnt++;
          last_r = fr[lr];
        }
      }
      if (cnt == 0) return false;
      if (cnt == 1 && nd.assign.p[last_r] == NONE && nd.assign.pinv[c] == NONE) {
        nd.assign.fix(last_r, c);
        nd.fixes_since_parent.push_back({last_r, c});
        forced_cnt++;
        fixed_any = true;
      }
    }
    if (fixed_any) continue;

    // 2. Maximum bipartite matching (DFS augmenting paths)
    std::vector<int> match_r(m, -1), match_c(m, -1);
    std::vector<unsigned char> vis(m, 0);
    auto dfs_aug = [&](auto &&self, int u) -> bool {
      int ru = fr[u];
      for (int v = 0; v < m; ++v) {
        if (vis[v] || nd.elim_orig[(size_t)ru * n + fc[v]]) continue;
        vis[v] = 1;
        if (match_c[v] < 0 || self(self, match_c[v])) {
          match_c[v] = u;
          match_r[u] = v;
          return true;
        }
      }
      return false;
    };
    int matched = 0;
    for (int u = 0; u < m; ++u) {
      std::fill(vis.begin(), vis.end(), 0);
      if (dfs_aug(dfs_aug, u)) matched++;
      else return false;  // no perfect matching!
    }
    if (!use_gac) return true;

    // 3. Regin's alldiff GAC via Tarjan SCC on residual directed graph:
    //    Vertices 0..m-1 = rows, m..2m-1 = cols.
    //    Matching edge (u, v): directed edge (m+v) -> u
    //    Non-matching allowed edge (u, v): directed edge u -> (m+v)
    const int V = 2 * m;
    std::vector<std::vector<int>> adj(V);
    for (int u = 0; u < m; ++u) {
      int ru = fr[u];
      for (int v = 0; v < m; ++v) {
        if (nd.elim_orig[(size_t)ru * n + fc[v]]) continue;
        if (match_r[u] == v) adj[m + v].push_back(u);
        else adj[u].push_back(m + v);
      }
    }
    std::vector<int> disc(V, -1), low(V, 0), scc(V, -1), st;
    std::vector<unsigned char> onst(V, 0);
    int timer = 0, nscc = 0;
    auto tarjan = [&](auto &&self, int u) -> void {
      disc[u] = low[u] = timer++;
      st.push_back(u);
      onst[u] = 1;
      for (int w : adj[u]) {
        if (disc[w] < 0) {
          self(self, w);
          low[u] = std::min(low[u], low[w]);
        } else if (onst[w]) {
          low[u] = std::min(low[u], disc[w]);
        }
      }
      if (low[u] == disc[u]) {
        for (;;) {
          int w = st.back();
          st.pop_back();
          onst[w] = 0;
          scc[w] = nscc;
          if (w == u) break;
        }
        nscc++;
      }
    };
    for (int v = 0; v < V; ++v)
      if (disc[v] < 0) tarjan(tarjan, v);

    bool pruned_any = false;
    for (int u = 0; u < m; ++u) {
      int ru = fr[u];
      for (int v = 0; v < m; ++v) {
        if (v == match_r[u]) continue;
        if (nd.elim_orig[(size_t)ru * n + fc[v]]) continue;
        if (scc[u] != scc[m + v]) {
          nd.elim_orig[(size_t)ru * n + fc[v]] = 1;
          gac_cnt++;
          pruned_any = true;
        }
      }
    }
    if (!pruned_any) return true;
    // Loop again to pick up any unit-forced fixings created by GAC!
  }
}

// Build warm start for child from parent_warm, accounting for fixes_since_parent and elim_local.
static bool build_child_warm(const Node &nd, const std::vector<int> &free_rows,
                             const std::vector<int> &free_cols,
                             const std::vector<unsigned char> &elim_local, bool has_elim,
                             int warm_elim_mode, DNNWarm &out, int &warm_primal) {
  warm_primal = 0;
  if (!nd.parent_warm || nd.parent_warm->m <= 0) return false;
  const int m = (int)free_rows.size();
  if (nd.fixes_since_parent.empty()) {
    if (nd.parent_warm->m != m) return false;
    out = *nd.parent_warm;
    const int n1 = m * m + 1;
    if (has_elim && !out.Y.empty() && out.Y.size() == (size_t)n1 * n1) {
      if (warm_elim_mode == 2 && nd.branch_col >= 0) {
        // Condition Y on the event: facility branch_col assigned to branch_allowed_rows
        int lc = -1;
        for (int j = 0; j < m; ++j)
          if (free_cols[j] == nd.branch_col) { lc = j; break; }
        if (lc >= 0) {
          std::vector<int> S_idx;
          double p_event = 0.0;
          for (int i = 0; i < m; ++i) {
            if (!elim_local[(size_t)i * m + lc]) {
              int idx = 1 + i * m + lc;
              S_idx.push_back(idx);
              p_event += std::max(0.0, out.Y[(size_t)idx * n1 + idx]);
            }
          }
          if (p_event >= 0.05 && !S_idx.empty()) {
            const std::vector<double> Yp = out.Y;
            auto clip = [](double v) { return v < 0.0 ? 0.0 : (v > 1.0 ? 1.0 : v); };
            std::vector<double> q(n1, 0.0);
            q[0] = 1.0;
            for (int a = 1; a < n1; ++a) {
              if (elim_local[a - 1]) { q[a] = 0.0; continue; }
              double s = 0.0;
              for (int si : S_idx) s += Yp[(size_t)si * n1 + a];
              q[a] = clip(s / p_event);
            }
            out.Y.assign((size_t)n1 * n1, 0.0);
            out.Y[0] = 1.0;
            for (int a = 1; a < n1; ++a) {
              out.Y[a] = out.Y[(size_t)a * n1] = out.Y[(size_t)a * n1 + a] = q[a];
            }
            for (int a = 1; a < n1; ++a) {
              if (elim_local[a - 1]) continue;
              double da = Yp[(size_t)a * n1 + a];
              for (int b = a + 1; b < n1; ++b) {
                if (elim_local[b - 1]) continue;
                double db = Yp[(size_t)b * n1 + b];
                double den = da * db;
                double v = den > 1e-12 ? clip(Yp[(size_t)a * n1 + b] * (q[a] * q[b] / den)) : clip(q[a] * q[b]);
                out.Y[(size_t)a * n1 + b] = out.Y[(size_t)b * n1 + a] = v;
              }
            }
          } else {
            // Fall back to zeroing eliminated rows/cols
            for (int a = 1; a < n1; ++a) {
              if (elim_local[a - 1]) {
                out.Y[a] = 0.0;
                for (int c = 0; c < n1; ++c) out.Y[(size_t)a * n1 + c] = 0.0;
              } else {
                for (int c = 1; c < n1; ++c)
                  if (elim_local[c - 1]) out.Y[(size_t)a * n1 + c] = 0.0;
              }
            }
          }
        }
      } else if (warm_elim_mode == 1) {
        for (int a = 1; a < n1; ++a) {
          if (elim_local[a - 1]) {
            out.Y[a] = 0.0;
            for (int c = 0; c < n1; ++c) out.Y[(size_t)a * n1 + c] = 0.0;
          } else {
            for (int c = 1; c < n1; ++c)
              if (elim_local[c - 1]) out.Y[(size_t)a * n1 + c] = 0.0;
          }
        }
      }
    }
    warm_primal = (!out.Y.empty() && out.Y.size() == (size_t)n1 * n1) ? 1 : 0;
    return true;
  }

  // Sequentially reduce parent_warm by each fixing in fixes_since_parent
  DNNWarm cur = *nd.parent_warm;
  std::vector<int> cur_r = nd.parent_free_rows;
  std::vector<int> cur_c = nd.parent_free_cols;
  if ((int)cur_r.size() != cur.m || (int)cur_c.size() != cur.m) return false;
  for (auto [orig_r, orig_c] : nd.fixes_since_parent) {
    if (cur.m < 3) return false;
    auto itr = std::find(cur_r.begin(), cur_r.end(), orig_r);
    auto itc = std::find(cur_c.begin(), cur_c.end(), orig_c);
    if (itr == cur_r.end() || itc == cur_c.end()) return false;
    int di = (int)(itr - cur_r.begin());
    int dj = (int)(itc - cur_c.begin());
    DNNWarm nxt;
    int ym = cur.Y.empty() ? 0 : 2;
    if (!dnn_warm_child(cur, di, dj, nxt, ym)) return false;
    cur = std::move(nxt);
    cur_r.erase(itr);
    cur_c.erase(itc);
  }
  if (cur.m != m) return false;
  out = std::move(cur);
  const int n1 = m * m + 1;
  if (has_elim && warm_elim_mode >= 1 && !out.Y.empty() && out.Y.size() == (size_t)n1 * n1) {
    for (int a = 1; a < n1; ++a) {
      if (elim_local[a - 1]) {
        out.Y[a] = 0.0;
        for (int c = 0; c < n1; ++c) out.Y[(size_t)a * n1 + c] = 0.0;
      } else {
        for (int c = 1; c < n1; ++c)
          if (elim_local[c - 1]) out.Y[(size_t)a * n1 + c] = 0.0;
      }
    }
  }
  warm_primal = (!out.Y.empty() && out.Y.size() == (size_t)n1 * n1) ? 1 : 0;
  return true;
}

// Exhaustive exact evaluation for small leaf m <= leaf_m respecting elim_orig
static void solve_leaf_exact(QAP *q, const Node &nd, double &cur_inc, std::vector<int> &best_perm,
                             bool fixed_cutoff, double &cur_cutoff) {
  const int n = nd.assign.n;
  std::vector<int> fr, fc;
  for (int i = 0; i < n; ++i) {
    if (nd.assign.p[i] == NONE) fr.push_back(i);
    if (nd.assign.pinv[i] == NONE) fc.push_back(i);
  }
  const int m = (int)fr.size();
  std::vector<int> perm(n, NONE);
  for (int i = 0; i < n; ++i) perm[i] = nd.assign.p[i];
  if (m == 0) {
    double val = QAPobjective(q, perm.data(), n);
    if (val < cur_inc) {
      cur_inc = val;
      best_perm = perm;
      if (!fixed_cutoff) cur_cutoff = cur_inc - DELTA;
    }
    return;
  }
  std::vector<int> idx(m);
  std::iota(idx.begin(), idx.end(), 0);
  do {
    bool ok = true;
    for (int k = 0; k < m; ++k) {
      int r = fr[k], c = fc[idx[k]];
      if (nd.elim_orig[(size_t)r * n + c]) { ok = false; break; }
      perm[r] = c;
    }
    if (!ok) continue;
    double val = QAPobjective(q, perm.data(), n);
    if (val < cur_inc) {
      cur_inc = val;
      best_perm = perm;
      if (!fixed_cutoff) cur_cutoff = cur_inc - DELTA;
    }
  } while (std::next_permutation(idx.begin(), idx.end()));
}

// Choose a line (row or col) for standard cell branching using Rule 9 (QPB lookahead on top xbar lines)
// or Rule 8 (pure xbar max sum-of-squares).
static void choose_cell_line(QAP *q, QAP &qr, const Node &nd, const std::vector<double> &xbar,
                             const std::vector<int> &free_rows, const std::vector<int> &free_cols,
                             int cell_rule, bool &chose_row, int &orig_line) {
  const int m = (int)free_rows.size();
  if (cell_rule == 9 && m >= 3) {
    MAT *X = m_get(m, m);
    MAT *U = m_get(m, m);
    for (int i = 0; i < m; ++i)
      for (int j = 0; j < m; ++j) X->me[i][j] = 1.0 / m;
    QPBParameters qp;
    qp.maxier = 100;
    qp.maxier_nofathom = 50;
    qp.step = 30;
    qp.shift = qr.shift;
    qp.inc = 1.0e100;  // never fathom via QPB; purely for Rule 9 line selection
    qp.cutoff_slack = 0.0;
    double qpb_lb = qpbnd_parametric(qr.A, qr.B, qr.C, X, U, &qp);

    QPBParameters qpla;
    qpla.maxier = 25;
    qpla.maxier_nofathom = 25;
    qpla.step = 30;
    qpla.inc = 1.0e100;
    qpla.cutoff_slack = 0.0;

    BranchParameters bp;
    bp.how = BRANCH_XBAR_LOOKAHEAD;
    bp.use_best = 5;
    bp.which_bound = 2;

    std::vector<QAPAssignment> tmp_kids(m, QAPAssignment(nd.assign.n));
    int kids = 0, loc_in_row = 0, loc_kept = 0;
    QAPAssignment assign_copy = nd.assign;
    branch_set_dnn_marginals(xbar.data(), m);
    const BranchLine line = branch(q, assign_copy, X, U, tmp_kids.data(), kids,
                                   qpb_lb, &qpla, &bp, loc_in_row, loc_kept);
    branch_set_dnn_marginals(NULL, 0);
    chose_row = line.row;
    orig_line = line.index;
    M_FREE(X);
    M_FREE(U);
    return;
  }

  // Rule 8: pick row or col with largest sum of squared xbar marginals (excluding eliminated cells)
  int best_r = 0, best_c = 0;
  double sr_max = -1.0, sc_max = -1.0;
  for (int i = 0; i < m; ++i) {
    double s = 0.0;
    for (int j = 0; j < m; ++j) s += xbar[(size_t)i * m + j] * xbar[(size_t)i * m + j];
    if (s > sr_max) { sr_max = s; best_r = i; }
  }
  for (int j = 0; j < m; ++j) {
    double s = 0.0;
    for (int i = 0; i < m; ++i) s += xbar[(size_t)i * m + j] * xbar[(size_t)i * m + j];
    if (s > sc_max) { sc_max = s; best_c = j; }
  }
  if (sr_max >= sc_max) {
    chose_row = true;
    orig_line = free_rows[best_r];
  } else {
    chose_row = false;
    orig_line = free_cols[best_c];
  }
}

static void print_usage(const char *prog) {
  fprintf(stderr,
          "Usage: %s --qap FILE --regions FILE --sln FILE [options]\n"
          "  --mode cell|bin_cluster|kway_cluster|halfspace|all\n"
          "  --beta-sched STR      dnn.beta_sched (default w=0.36)\n"
          "  --cutoff VAL          override initial cutoff\n"
          "  --fixed-cutoff        do not update cutoff when opt is found (pure proof tree)\n"
          "  --root-cp N           root CP-ADMM iters (default 1000)\n"
          "  --child-cp N          child CP-ADMM iters (default 600)\n"
          "  --stall-rounds N      CP stall rounds (default 3; 0=off)\n"
          "  --stall-iters N       CP stall iters per round (default 100)\n"
          "  --k-clusters K        number of UPGMA clusters (0=auto at 0.15*diam)\n"
          "  --auto-frac F         auto UPGMA threshold fraction of diam (default 0.15)\n"
          "  --cell-rule 8|9       cell branching rule (default 9)\n"
          "  --warm-elim 0|1|2     warm start Y on elim child (0=raw,1=zero,2=cond; default 1)\n"
          "  --no-gac              disable Regin GAC (unit prop + matching only)\n"
          "  --unweighted          use unweighted min(z,1-z) instead of flow-weighted\n"
          "  --frac-lo F           min fractionality threshold (default 0.10)\n"
          "  --leaf-m M            exact leaf enumeration threshold (default 3)\n"
          "  --max-depth D         stop expanding nodes at depth >= D\n"
          "  --max-nodes N         stop after bounding N nodes\n"
          "  --bfs                 breadth-first / best-bound order instead of DFS\n"
          "  --verbose             print per-node trace\n",
          prog);
  exit(1);
}

struct RootCache {
  bool valid = false;
  double lb = -HUGE_VAL;
  double dnn_lb = -HUGE_VAL;
  int dnn_it = 0;
  int cp_it = 0;
  double dnn_cpu = 0.0;
  double cp_cpu = 0.0;
  bool fathomed_dnn = false;
  bool fathomed_cp = false;
  std::shared_ptr<DNNWarm> warm;
  std::shared_ptr<DNNPool> pool;
  std::vector<double> xbar;
};

static void save_root_cache(const std::string &prefix, const RootCache &rc) {
  std::string warm_path = prefix + ".warm";
  std::string meta_path = prefix + ".meta";
  if (rc.warm) {
    if (!dnn_warm_write_bin(warm_path.c_str(), *rc.warm, 64)) {
      fprintf(stderr, "ERROR: failed to write %s\n", warm_path.c_str());
      exit(2);
    }
  }
  std::ofstream out(meta_path);
  out.precision(17);
  out << rc.lb << " " << rc.dnn_lb << " " << rc.dnn_it << " " << rc.cp_it << " "
      << rc.dnn_cpu << " " << rc.cp_cpu << " " << (rc.fathomed_dnn ? 1 : 0) << " "
      << (rc.fathomed_cp ? 1 : 0) << "\n";
  out << (rc.pool ? dnn_pool_encode(*rc.pool) : std::string("-")) << "\n";
  out.close();
}

static bool load_root_cache(const std::string &prefix, int n, RootCache &rc) {
  std::string warm_path = prefix + ".warm";
  std::string meta_path = prefix + ".meta";
  std::ifstream in(meta_path);
  if (!in) return false;
  int fd = 0, fc = 0;
  in >> rc.lb >> rc.dnn_lb >> rc.dnn_it >> rc.cp_it >> rc.dnn_cpu >> rc.cp_cpu >> fd >> fc;
  rc.fathomed_dnn = (fd != 0);
  rc.fathomed_cp = (fc != 0);
  std::string pstr;
  in >> pstr;
  in.close();
  auto w = std::make_shared<DNNWarm>();
  if (!dnn_warm_read_bin(warm_path.c_str(), *w) || w->m != n) return false;
  rc.warm = w;
  auto p = std::make_shared<DNNPool>();
  if (pstr != "-" && !pstr.empty() && dnn_pool_decode(pstr, *p) && !p->cuts.empty()) rc.pool = p;
  const int n1 = n * n + 1;
  rc.xbar.assign((size_t)n * n, 0.0);
  if (w->Y.size() == (size_t)n1 * n1) {
    for (int lr = 0; lr < n; ++lr)
      for (int lc = 0; lc < n; ++lc) {
        int idx = 1 + lr * n + lc;
        rc.xbar[(size_t)lr * n + lc] = std::max(0.0, w->Y[(size_t)idx * n1 + idx]);
      }
  }
  rc.valid = true;
  return true;
}

}  // namespace

int main(int argc, char **argv) {
  setvbuf(stdout, NULL, _IOLBF, 0);
  Config cfg;
  for (int i = 1; i < argc; ++i) {
    std::string a = argv[i];
    auto need = [&](const char *name) {
      if (i + 1 >= argc) { fprintf(stderr, "missing arg for %s\n", name); exit(1); }
      return argv[++i];
    };
    if (a == "--qap") cfg.qap_file = need("--qap");
    else if (a == "--regions") cfg.regions_file = need("--regions");
    else if (a == "--sln") cfg.sln_file = need("--sln");
    else if (a == "--save-root") cfg.save_root = need("--save-root");
    else if (a == "--load-root") cfg.load_root = need("--load-root");
    else if (a == "--mode") {
      std::string m = need("--mode");
      if (m == "cell") cfg.mode = BranchMode::Cell;
      else if (m == "bin_cluster") cfg.mode = BranchMode::BinCluster;
      else if (m == "kway_cluster") cfg.mode = BranchMode::KWayCluster;
      else if (m == "halfspace") cfg.mode = BranchMode::HalfSpace;
      else if (m == "all") cfg.mode = BranchMode::All;
      else { fprintf(stderr, "unknown mode: %s\n", m.c_str()); exit(1); }
    }
    else if (a == "--beta-sched") cfg.beta_sched = need("--beta-sched");
    else if (a == "--cutoff") cfg.cutoff_override = atof(need("--cutoff"));
    else if (a == "--fixed-cutoff") cfg.fixed_cutoff = true;
    else if (a == "--root-cp") cfg.root_cp_iters = atoi(need("--root-cp"));
    else if (a == "--child-cp") cfg.child_cp_iters = atoi(need("--child-cp"));
    else if (a == "--stall-rounds") cfg.stall_rounds = atoi(need("--stall-rounds"));
    else if (a == "--stall-iters") cfg.stall_iters = atoi(need("--stall-iters"));
    else if (a == "--k-clusters") cfg.k_clusters = atoi(need("--k-clusters"));
    else if (a == "--auto-frac") cfg.auto_frac = atof(need("--auto-frac"));
    else if (a == "--cell-rule") cfg.cell_rule = atoi(need("--cell-rule"));
    else if (a == "--warm-elim") cfg.warm_elim_mode = atoi(need("--warm-elim"));
    else if (a == "--no-gac") cfg.use_gac = false;
    else if (a == "--unweighted") cfg.flow_weighted = false;
    else if (a == "--frac-lo") { cfg.frac_lo = atof(need("--frac-lo")); cfg.frac_hi = 1.0 - cfg.frac_lo; }
    else if (a == "--leaf-m") cfg.leaf_m = atoi(need("--leaf-m"));
    else if (a == "--max-depth") cfg.max_depth = atoi(need("--max-depth"));
    else if (a == "--max-nodes") cfg.max_nodes = atoi(need("--max-nodes"));
    else if (a == "--bfs") cfg.bfs = true;
    else if (a == "--verbose") cfg.verbose = true;
    else print_usage(argv[0]);
  }
  if (cfg.qap_file.empty() || cfg.regions_file.empty() || cfg.sln_file.empty())
    print_usage(argv[0]);

  dnn_set_blas_threads(1);

  std::vector<char> qpath(cfg.qap_file.begin(), cfg.qap_file.end());
  qpath.push_back('\0');
  QAP *q = readQAPLIB(qpath.data());
  if (!q || !q->A) {
    fprintf(stderr, "ERROR: failed to read %s\n", cfg.qap_file.c_str());
    return 2;
  }
  const int n = q->A->m;
  set_fathom_tolerance(q);
  symmetrize_QAP(q);

  SolInfo sol = load_sln(cfg.sln_file, n);
  double check_opt = QAPobjective(q, sol.perm.data(), n);
  if (fabs(check_opt - sol.opt) > 1e-3) {
    fprintf(stderr, "FATAL: sln perm objective %.1f != sln opt %.1f\n", check_opt, sol.opt);
    return 2;
  }

  auto regions = load_regions(cfg.regions_file);
  auto clusters = compute_upgma_clusters(q->A, cfg.k_clusters, cfg.auto_frac);
  std::vector<int> loc_cluster(n, -1);
  for (int k = 0; k < (int)clusters.size(); ++k)
    for (int loc : clusters[k]) loc_cluster[loc] = k;

  std::vector<double> mds_x, mds_y;
  compute_mds2d(q->A, mds_x, mds_y);

  double diam = 0.0;
  for (int i = 0; i < n; ++i)
    for (int j = 0; j < n; ++j) diam = std::max(diam, q->A->me[i][j]);

  // Facility flow weights (from symmetrized B)
  std::vector<double> fac_flow(n, 0.0);
  for (int a = 0; a < n; ++a) {
    double s = 0.0;
    for (int b = 0; b < n; ++b) s += fabs(q->B->me[a][b]);
    fac_flow[a] = s;
  }

  branch_init(n);

  // Base DNNParams
  DNNParams base_dp;
  base_dp.gamma1 = 1.0;
  base_dp.gamma = 1.0;
  base_dp.cheb_degree = 3;
  base_dp.tight_lam = 2;
  base_dp.beta = 0.21;
  base_dp.refresh = 120;
  base_dp.cross = 2;
  base_dp.lazycert = 1;
  base_dp.cp_lazycert = 1;
  base_dp.beta_sched = cfg.beta_sched.c_str();
  base_dp.hopeless_after = 100;
  base_dp.hopeless_after_warm = 100;
  base_dp.hopeless_zone = 0.0;
  base_dp.max_iter = 4000;
  base_dp.check_every = 10;

  std::vector<BranchMode> modes_to_run;
  if (cfg.mode == BranchMode::All) {
    modes_to_run = {BranchMode::Cell, BranchMode::BinCluster, BranchMode::KWayCluster, BranchMode::HalfSpace};
  } else {
    modes_to_run = {cfg.mode};
  }

  RootCache root_cache;
  bool loaded_from_disk = false;
  if (!cfg.load_root.empty()) {
    if (!load_root_cache(cfg.load_root, n, root_cache)) {
      fprintf(stderr, "ERROR: failed to load root cache %s\n", cfg.load_root.c_str());
      return 2;
    }
    loaded_from_disk = true;
    printf("LOADED_ROOT prefix=%s lb=%.1f it=%d+%d cpu=%.2f+%.2f pool=%zu\n",
           cfg.load_root.c_str(), root_cache.lb, root_cache.dnn_it, root_cache.cp_it,
           root_cache.dnn_cpu, root_cache.cp_cpu,
           root_cache.pool ? root_cache.pool->cuts.size() : size_t(0));
  }

  for (BranchMode cur_mode : modes_to_run) {
    cfg.mode = cur_mode;
    double cur_inc = sol.opt + 1.0;
    double cur_cutoff = cfg.cutoff_override > 0.0 ? cfg.cutoff_override : (cur_inc - DELTA);
    std::vector<int> best_perm;
    if (cfg.fixed_cutoff && cfg.cutoff_override <= 0.0) {
      cur_inc = sol.opt;
      cur_cutoff = sol.opt - DELTA;
    }

    const char *mode_name = cfg.mode == BranchMode::Cell ? "cell" :
                            cfg.mode == BranchMode::BinCluster ? "bin_cluster" :
                            cfg.mode == BranchMode::KWayCluster ? "kway_cluster" : "halfspace";

    printf("\nCONFIG inst=%s n=%d opt=%.0f init_cutoff=%.2f fixed_cutoff=%d mode=%s beta_sched=%s "
           "K=%zu regions=%zu root_cp=%d child_cp=%d stall=%dx%d gac=%d warm_elim=%d cell_rule=%d\n",
           cfg.qap_file.c_str(), n, sol.opt, cur_cutoff, cfg.fixed_cutoff ? 1 : 0, mode_name,
           cfg.beta_sched.c_str(), clusters.size(), regions.size(), cfg.root_cp_iters, cfg.child_cp_iters,
           cfg.stall_rounds, cfg.stall_iters, cfg.use_gac ? 1 : 0, cfg.warm_elim_mode, cfg.cell_rule);
    printf("CLUSTERS:");
    for (size_t k = 0; k < clusters.size(); ++k) printf(" C%zu(%zu)", k, clusters[k].size());
    printf("\n");

    Stats st;
    const double t_total_start = cpu_now();

    std::vector<Node> stack;
    std::deque<Node> bfs_q;
    Node root(n);
    root.depth = 0;
    root.tag = "root";
    if (cfg.bfs) bfs_q.push_back(std::move(root));
    else stack.push_back(std::move(root));

  while ((cfg.bfs ? !bfs_q.empty() : !stack.empty()) && st.nodes_visited < cfg.max_nodes) {
    Node nd = cfg.bfs ? std::move(bfs_q.front()) : std::move(stack.back());
    if (cfg.bfs) bfs_q.pop_front();
    else stack.pop_back();

    st.nodes_visited++;
    st.max_depth_seen = std::max(st.max_depth_seen, nd.depth);
    st.ensure_depth(nd.depth);
    st.by_depth[nd.depth].nodes++;

    const bool has_opt = node_contains_perm(nd, sol.perm);

    // Check inherited bound against possibly updated cutoff
    if (nd.lb > cur_cutoff) {
      if (has_opt && nd.lb > sol.opt + 1e-3) {
        fprintf(stderr, "FATAL SOUNDNESS: inherited lb=%.4f > opt=%.0f on opt node %s\n",
                nd.lb, sol.opt, nd.tag.c_str());
        abort();
      }
      st.nodes_fathomed_dnn++;
      st.by_depth[nd.depth].fathomed++;
      continue;
    }

    // Collect free rows and cols
    std::vector<int> free_rows, free_cols;
    for (int i = 0; i < n; ++i) {
      if (nd.assign.p[i] == NONE) free_rows.push_back(i);
      if (nd.assign.pinv[i] == NONE) free_cols.push_back(i);
    }
    const int m = (int)free_rows.size();
    st.min_m_seen = std::min(st.min_m_seen, m);

    if (m <= cfg.leaf_m) {
      solve_leaf_exact(q, nd, cur_inc, best_perm, cfg.fixed_cutoff, cur_cutoff);
      st.nodes_leaf++;
      st.by_depth[nd.depth].fathomed++;
      if (cfg.verbose) {
        printf("  [d=%d m=%d opt=%d] LEAF %s -> cur_inc=%.0f cur_cutoff=%.2f\n",
               nd.depth, m, has_opt ? 1 : 0, nd.tag.c_str(), cur_inc, cur_cutoff);
      }
      continue;
    }

    // Build reduced QAP and local elim mask
    QAP qr;
    reduceQAP(q, &qr, nd.assign);
    std::vector<unsigned char> elim_local((size_t)m * m, 0);
    int nelim = 0;
    for (int lr = 0; lr < m; ++lr)
      for (int lc = 0; lc < m; ++lc) {
        unsigned char e = nd.elim_orig[(size_t)free_rows[lr] * n + free_cols[lc]];
        elim_local[(size_t)lr * m + lc] = e;
        nelim += e;
      }
    const bool has_elim = nelim > 0;

    std::shared_ptr<DNNWarm> child_warm_ptr;
    std::shared_ptr<DNNPool> child_pool_ptr;
    std::vector<double> xbar((size_t)m * m, 0.0);

    if (nd.depth == 0 && root_cache.valid) {
      st.dnn_iters += root_cache.dnn_it;
      st.dnn_cpu += root_cache.dnn_cpu;
      st.cp_iters += root_cache.cp_it;
      st.cp_cpu += root_cache.cp_cpu;
      st.by_depth[0].admm_iters += root_cache.dnn_it;
      st.by_depth[0].cp_iters += root_cache.cp_it;
      st.by_depth[0].cpu += root_cache.dnn_cpu + root_cache.cp_cpu;
      nd.lb = std::max(nd.lb, root_cache.lb);
      if (std::isfinite(nd.lb)) {
        st.by_depth[0].min_lb = std::min(st.by_depth[0].min_lb, nd.lb);
        st.by_depth[0].max_lb = std::max(st.by_depth[0].max_lb, nd.lb);
        st.by_depth[0].sum_lb += nd.lb;
        st.by_depth[0].lb_cnt++;
      }
      if (root_cache.fathomed_dnn) {
        st.nodes_fathomed_dnn++;
        st.by_depth[0].fathomed++;
        continue;
      }
      if (root_cache.fathomed_cp || nd.lb > cur_cutoff) {
        st.nodes_fathomed_cp++;
        st.by_depth[0].fathomed++;
        continue;
      }
      if (nd.depth >= cfg.max_depth) {
        st.nodes_depth_cap++;
        continue;
      }
      child_warm_ptr = root_cache.warm;
      child_pool_ptr = root_cache.pool;
      xbar = root_cache.xbar;
    } else {
      DNNParams dp = base_dp;
      dp.elim = has_elim ? elim_local.data() : NULL;

      DNNWarm warm_in;
      int warm_primal = 0;
      const DNNWarm *sp = NULL;
      if (build_child_warm(nd, free_rows, free_cols, elim_local, has_elim, cfg.warm_elim_mode, warm_in, warm_primal)) {
        sp = &warm_in;
        dp.warm_primal = warm_primal;
      }

      bool have_pool = nd.parent_pool && !nd.parent_pool->cuts.empty();
      DNNPool pool_mid;
      int pool_kept = 0, pool_dropped = 0;
      DNNWarm save;
      DNNResult r;

      if (have_pool) {
        DNNCutParams pc;
        pc.side = 0;
        pc.pool_in = nd.parent_pool.get();
        pc.pool_out = &pool_mid;
        pc.other_orig = &free_cols;
        r = dnn_pool_bound(qr.A, qr.B, qr.C, qr.shift, cur_cutoff, dp, free_rows, n, pc, sp, &save,
                           &pool_kept, &pool_dropped);
        if (pool_kept == 0) have_pool = false;
      } else {
        r = dnn_bound(qr.A, qr.B, qr.C, qr.shift, cur_cutoff, dp, sp, &save);
      }

      // Exact dnn.retry=1 logic from latest/bnb.C
      if (have_pool && r.status != DNN_FATHOMED &&
          !(r.lb >= nd.lb - 0.01 * std::max(1.0, fabs(cur_cutoff)))) {
        DNNResult failed = r;
        r = dnn_bound(qr.A, qr.B, qr.C, qr.shift, cur_cutoff, dp, sp, &save);
        r.iterations += failed.iterations;
        r.cpu += failed.cpu;
        have_pool = false;
        pool_kept = 0;
      }
      if (sp && r.status != DNN_FATHOMED &&
          !(r.lb >= nd.lb - 0.01 * std::max(1.0, fabs(cur_cutoff)))) {
        DNNResult failed = r;
        dp.warm_primal = 0;
        r = dnn_bound(qr.A, qr.B, qr.C, qr.shift, cur_cutoff, dp, NULL, &save);
        r.iterations += failed.iterations;
        r.cpu += failed.cpu;
        have_pool = false;
        pool_kept = 0;
      }

      st.dnn_iters += r.iterations;
      st.dnn_cpu += r.cpu;
      st.by_depth[nd.depth].admm_iters += r.iterations;
      st.by_depth[nd.depth].cpu += r.cpu;

      if (has_opt && std::isfinite(r.lb) && r.lb > sol.opt + 1e-3) {
        fprintf(stderr, "FATAL SOUNDNESS: DNN lb=%.4f > opt=%.0f on opt node %s (m=%d nelim=%d)\n",
                r.lb, sol.opt, nd.tag.c_str(), m, nelim);
        abort();
      }
      nd.lb = std::max(nd.lb, r.lb);

      bool fathomed = (r.status == DNN_FATHOMED || nd.lb > cur_cutoff);
      if (fathomed) {
        st.nodes_fathomed_dnn++;
        st.by_depth[nd.depth].fathomed++;
        if (std::isfinite(nd.lb)) {
          st.by_depth[nd.depth].min_lb = std::min(st.by_depth[nd.depth].min_lb, nd.lb);
          st.by_depth[nd.depth].max_lb = std::max(st.by_depth[nd.depth].max_lb, nd.lb);
          st.by_depth[nd.depth].sum_lb += nd.lb;
          st.by_depth[nd.depth].lb_cnt++;
        }
        if (nd.depth == 0) {
          root_cache.valid = true;
          root_cache.lb = nd.lb;
          root_cache.dnn_lb = r.lb;
          root_cache.dnn_it = r.iterations;
          root_cache.dnn_cpu = r.cpu;
          root_cache.fathomed_dnn = true;
        }
        if (cfg.verbose) {
          printf("  [d=%d m=%d nelim=%d opt=%d] DNN FATHOM lb=%.1f it=%d cpu=%.2f %s\n",
                 nd.depth, m, nelim, has_opt ? 1 : 0, nd.lb, r.iterations, r.cpu, nd.tag.c_str());
        }
        continue;
      }

      // Step 2: CP-ADMM cut phase (skip if bound is already within 0.5 of cutoff, e.g. optimal path with inc=opt+1)
      DNNWarm wc = save;
      DNNPool pool_out;
      DNNCutResult cr;
      cr.best_lb = nd.lb;
      cr.status = -1;
      if (cur_cutoff - nd.lb >= 0.5) {
        DNNCutParams cp;
        cp.side = 0;
        cp.regions = regions;
        cp.warm_primal = 1;
        cp.kcuts = 1000;
        cp.cp_every = 100;
        cp.cp_k = 1000;
        cp.cp_iters = (nd.depth == 0 ? cfg.root_cp_iters : cfg.child_cp_iters);
        cp.stall_rounds = cfg.stall_rounds;
        cp.iters = cfg.stall_iters;
        cp.stall_factor = cfg.stall_factor;
        cp.pool_in = have_pool ? nd.parent_pool.get() : NULL;
        cp.pool_out = &pool_out;
        cp.other_orig = &free_cols;
        cp.trace_hist = (nd.depth == 0);

        dp.warm_primal = 0;
        cr = dnn_cut_cp(qr.A, qr.B, qr.C, qr.shift, cur_cutoff, dp, free_rows, n, cp, &wc, r.lb, r.primal);
        if (nd.depth == 0 && !cr.hist.empty()) {
          printf("ROOT_HIST:");
          for (const auto &[it, b] : cr.hist) {
            if (it % 200 == 0 || it == cr.iterations) printf(" %d:%.1f(gap=%.1f)", it, b, sol.opt - b);
          }
          printf("\n");
        }
        st.cp_iters += cr.iterations;
        st.cp_cpu += cr.cpu;
        st.by_depth[nd.depth].cp_iters += cr.iterations;
        st.by_depth[nd.depth].cpu += cr.cpu;

        if (has_opt && std::isfinite(cr.best_lb) && cr.best_lb > sol.opt + 1e-3) {
          fprintf(stderr, "FATAL SOUNDNESS: CP lb=%.4f > opt=%.0f on opt node %s (m=%d nelim=%d)\n",
                  cr.best_lb, sol.opt, nd.tag.c_str(), m, nelim);
          abort();
        }
        nd.lb = std::max(nd.lb, cr.best_lb);
      }

      if (std::isfinite(nd.lb)) {
        st.by_depth[nd.depth].min_lb = std::min(st.by_depth[nd.depth].min_lb, nd.lb);
        st.by_depth[nd.depth].max_lb = std::max(st.by_depth[nd.depth].max_lb, nd.lb);
        st.by_depth[nd.depth].sum_lb += nd.lb;
        st.by_depth[nd.depth].lb_cnt++;
      }

      if (cr.status == DNN_FATHOMED || nd.lb > cur_cutoff) {
        st.nodes_fathomed_cp++;
        st.by_depth[nd.depth].fathomed++;
        if (nd.depth == 0) {
          root_cache.valid = true;
          root_cache.lb = nd.lb;
          root_cache.dnn_lb = r.lb;
          root_cache.dnn_it = r.iterations;
          root_cache.cp_it = cr.iterations;
          root_cache.dnn_cpu = r.cpu;
          root_cache.cp_cpu = cr.cpu;
          root_cache.fathomed_cp = true;
        }
        if (cfg.verbose) {
          printf("  [d=%d m=%d nelim=%d opt=%d] CP FATHOM lb=%.1f (dnn=%.1f) it=%d+%d cpu=%.2f+%.2f %s\n",
                 nd.depth, m, nelim, has_opt ? 1 : 0, nd.lb, r.lb, r.iterations, cr.iterations, r.cpu, cr.cpu, nd.tag.c_str());
        }
        continue;
      }

      if (cfg.verbose || nd.depth == 0) {
        printf("  [d=%d m=%d nelim=%d opt=%d] OPEN lb=%.1f gap=%.1f (dnn=%.1f) it=%d+%d cpu=%.2f+%.2f act=%d %s\n",
               nd.depth, m, nelim, has_opt ? 1 : 0, nd.lb, cur_cutoff - nd.lb, r.lb,
               r.iterations, cr.iterations, r.cpu, cr.cpu, cr.active, nd.tag.c_str());
      }

      // Prepare state & pool to pass to children
      const bool use_wc = (!pool_out.cuts.empty() && wc.m == m && wc.Y.size() == (size_t)(m * m + 1) * (m * m + 1));
      child_warm_ptr = std::make_shared<DNNWarm>(use_wc ? std::move(wc) : std::move(save));
      if (!pool_out.cuts.empty()) child_pool_ptr = std::make_shared<DNNPool>(std::move(pool_out));
      else if (have_pool) child_pool_ptr = nd.parent_pool;

      // Extract xbar marginals (m x m, row-major) from final Y diagonal
      const int n1 = m * m + 1;
      if (child_warm_ptr->Y.size() == (size_t)n1 * n1) {
        for (int lr = 0; lr < m; ++lr)
          for (int lc = 0; lc < m; ++lc) {
            int idx = 1 + lr * m + lc;
            double v = std::max(0.0, child_warm_ptr->Y[(size_t)idx * n1 + idx]);
            if (elim_local[(size_t)lr * m + lc]) v = 0.0;
            xbar[(size_t)lr * m + lc] = v;
          }
      }

      if (nd.depth == 0) {
        // Print root cluster-membership fractionality summary
        const int K = (int)clusters.size();
        int n_frac_pairs = 0, n_frac_facs = 0;
        std::vector<std::tuple<double, int, int, double>> top_frac;
        for (int lc = 0; lc < m; ++lc) {
          int a = free_cols[lc];
          std::vector<double> z(K, 0.0);
          double tm = 0.0;
          for (int lr = 0; lr < m; ++lr) {
            int ck = loc_cluster[free_rows[lr]];
            z[ck] += xbar[(size_t)lr * m + lc];
            tm += xbar[(size_t)lr * m + lc];
          }
          if (tm <= 1e-9) continue;
          bool ffrac = false;
          for (int k = 0; k < K; ++k) {
            double zn = z[k] / tm;
            if (zn > cfg.frac_lo && zn < cfg.frac_hi) {
              n_frac_pairs++;
              ffrac = true;
              top_frac.push_back({fac_flow[a] * std::min(zn, 1.0 - zn), a, k, zn});
            }
          }
          if (ffrac) n_frac_facs++;
        }
        std::sort(top_frac.begin(), top_frac.end(), [](const auto &u, const auto &v) {
          return std::get<0>(u) > std::get<0>(v);
        });
        printf("ROOT_FRAC K=%d frac_facs=%d/%d frac_pairs=%d", K, n_frac_facs, m, n_frac_pairs);
        for (size_t t = 0; t < std::min<size_t>(6, top_frac.size()); ++t) {
          printf(" [f%d,C%d:z=%.2f]", std::get<1>(top_frac[t]), std::get<2>(top_frac[t]), std::get<3>(top_frac[t]));
        }
        printf("\n");

        root_cache.valid = true;
        root_cache.lb = nd.lb;
        root_cache.dnn_lb = r.lb;
        root_cache.dnn_it = r.iterations;
        root_cache.cp_it = cr.iterations;
        root_cache.dnn_cpu = r.cpu;
        root_cache.cp_cpu = cr.cpu;
        root_cache.warm = child_warm_ptr;
        root_cache.pool = child_pool_ptr;
        root_cache.xbar = xbar;
        if (!cfg.save_root.empty()) {
          save_root_cache(cfg.save_root, root_cache);
          printf("SAVED_ROOT prefix=%s\n", cfg.save_root.c_str());
        }
      }

      if (nd.depth >= cfg.max_depth) {
        st.nodes_depth_cap++;
        continue;
      }
    }

    // Branch!
    const double t_br0 = cpu_now();
    st.nodes_branched++;
    st.by_depth[nd.depth].branched++;

    std::vector<Node> children;
    bool did_disj = false;

    auto make_base_child = [&]() {
      Node c(n);
      c.assign = nd.assign;
      c.elim_orig = nd.elim_orig;
      c.depth = nd.depth + 1;
      c.lb = nd.lb;
      c.parent_warm = child_warm_ptr;
      c.parent_pool = child_pool_ptr;
      c.parent_free_rows = free_rows;
      c.parent_free_cols = free_cols;
      return c;
    };

    if (cfg.mode == BranchMode::BinCluster) {
      // Score all (cluster k, free facility a) with frac_lo < z_{k,a} < frac_hi
      // where both a in C_k and a not in C_k have >= 1 allowed free location.
      const int K = (int)clusters.size();
      double best_score = -1.0;
      int best_k = -1, best_lc = -1;
      double best_z = 0.0;
      for (int lc = 0; lc < m; ++lc) {
        int a = free_cols[lc];
        std::vector<double> z(K, 0.0);
        std::vector<int> cnt(K, 0);
        int tot_allowed = 0;
        double tot_mass = 0.0;
        for (int lr = 0; lr < m; ++lr) {
          if (elim_local[(size_t)lr * m + lc]) continue;
          int ck = loc_cluster[free_rows[lr]];
          cnt[ck]++;
          tot_allowed++;
          double w = xbar[(size_t)lr * m + lc];
          z[ck] += w;
          tot_mass += w;
        }
        if (tot_mass <= 1e-9) continue;
        for (int k = 0; k < K; ++k) {
          if (cnt[k] == 0 || cnt[k] == tot_allowed) continue;
          double zn = z[k] / tot_mass;
          if (zn > cfg.frac_lo && zn < cfg.frac_hi) {
            double frac = std::min(zn, 1.0 - zn);
            double sc = cfg.flow_weighted ? (fac_flow[a] * frac) : frac;
            if (sc > best_score) {
              best_score = sc;
              best_k = k;
              best_lc = lc;
              best_z = zn;
            }
          }
        }
      }
      if (best_k >= 0) {
        did_disj = true;
        int a = free_cols[best_lc];
        // Child 0: a in C_{best_k} -> forbid all i not in C_{best_k}
        Node c_in = make_base_child();
        c_in.priority = best_z;
        c_in.branch_col = a;
        c_in.tag = "f" + std::to_string(a) + "inC" + std::to_string(best_k);
        for (int lr = 0; lr < m; ++lr) {
          int r = free_rows[lr];
          if (loc_cluster[r] != best_k) c_in.elim_orig[(size_t)r * n + a] = 1;
          else if (!c_in.elim_orig[(size_t)r * n + a]) c_in.branch_allowed_rows.push_back(r);
        }
        // Child 1: a not in C_{best_k} -> forbid all i in C_{best_k}
        Node c_out = make_base_child();
        c_out.priority = 1.0 - best_z;
        c_out.branch_col = a;
        c_out.tag = "f" + std::to_string(a) + "!C" + std::to_string(best_k);
        for (int lr = 0; lr < m; ++lr) {
          int r = free_rows[lr];
          if (loc_cluster[r] == best_k) c_out.elim_orig[(size_t)r * n + a] = 1;
          else if (!c_out.elim_orig[(size_t)r * n + a]) c_out.branch_allowed_rows.push_back(r);
        }
        children.push_back(std::move(c_in));
        children.push_back(std::move(c_out));
      }
    } else if (cfg.mode == BranchMode::KWayCluster) {
      const int K = (int)clusters.size();
      double best_score = -1.0;
      int best_lc = -1;
      std::vector<double> best_z;
      std::vector<int> best_cnt;
      for (int lc = 0; lc < m; ++lc) {
        int a = free_cols[lc];
        std::vector<double> z(K, 0.0);
        std::vector<int> cnt(K, 0);
        double tot_mass = 0.0;
        int n_avail = 0;
        for (int lr = 0; lr < m; ++lr) {
          if (elim_local[(size_t)lr * m + lc]) continue;
          int ck = loc_cluster[free_rows[lr]];
          if (cnt[ck] == 0) n_avail++;
          cnt[ck]++;
          double w = xbar[(size_t)lr * m + lc];
          z[ck] += w;
          tot_mass += w;
        }
        if (n_avail < 2 || tot_mass <= 1e-9) continue;
        double zmax = 0.0;
        for (int k = 0; k < K; ++k) zmax = std::max(zmax, z[k] / tot_mass);
        if (zmax < cfg.frac_hi) {
          double frac = 1.0 - zmax;
          double sc = cfg.flow_weighted ? (fac_flow[a] * frac) : frac;
          if (sc > best_score) {
            best_score = sc;
            best_lc = lc;
            best_z = z;
            for (double &v : best_z) v /= tot_mass;
            best_cnt = cnt;
          }
        }
      }
      if (best_lc >= 0) {
        did_disj = true;
        int a = free_cols[best_lc];
        for (int k = 0; k < K; ++k) {
          if (best_cnt[k] == 0) continue;
          Node ck = make_base_child();
          ck.priority = best_z[k];
          ck.branch_col = a;
          ck.tag = "f" + std::to_string(a) + "inC" + std::to_string(k);
          for (int lr = 0; lr < m; ++lr) {
            int r = free_rows[lr];
            if (loc_cluster[r] != k) ck.elim_orig[(size_t)r * n + a] = 1;
            else if (!ck.elim_orig[(size_t)r * n + a]) ck.branch_allowed_rows.push_back(r);
          }
          children.push_back(std::move(ck));
        }
      }
    } else if (cfg.mode == BranchMode::HalfSpace) {
      // Weighted 2-D PCA split on allowed locations of a free facility a
      double best_score = -1.0;
      int best_lc = -1;
      std::vector<int> best_S, best_Sc;
      double best_mass_S = 0.5;
      for (int lc = 0; lc < m; ++lc) {
        int a = free_cols[lc];
        std::vector<int> allowed;
        std::vector<double> wts;
        double M = 0.0;
        for (int lr = 0; lr < m; ++lr) {
          if (elim_local[(size_t)lr * m + lc]) continue;
          allowed.push_back(free_rows[lr]);
          double w = xbar[(size_t)lr * m + lc];
          wts.push_back(w);
          M += w;
        }
        if ((int)allowed.size() < 2 || M <= 1e-9) continue;
        // Weighted mean & 2x2 covariance in MDS space
        double mux = 0.0, muy = 0.0;
        for (size_t t = 0; t < allowed.size(); ++t) {
          mux += wts[t] * mds_x[allowed[t]];
          muy += wts[t] * mds_y[allowed[t]];
        }
        mux /= M;
        muy /= M;
        double cxx = 0.0, cxy = 0.0, cyy = 0.0;
        for (size_t t = 0; t < allowed.size(); ++t) {
          double dx = mds_x[allowed[t]] - mux;
          double dy = mds_y[allowed[t]] - muy;
          cxx += wts[t] * dx * dx;
          cxy += wts[t] * dx * dy;
          cyy += wts[t] * dy * dy;
        }
        cxx /= M; cxy /= M; cyy /= M;
        double tr = cxx + cyy;
        double disc = sqrt(std::max(0.0, (cxx - cyy) * (cxx - cyy) + 4.0 * cxy * cxy));
        double lam_max = 0.5 * (tr + disc);
        if (lam_max < 1e-6 * diam * diam) continue;  // nearly localized
        double vx = 1.0, vy = 0.0;
        if (fabs(cxy) > 1e-12) {
          vx = lam_max - cyy;
          vy = cxy;
        } else if (cyy > cxx) {
          vx = 0.0;
          vy = 1.0;
        }
        double vn = sqrt(vx * vx + vy * vy);
        vx /= vn; vy /= vn;

        // Sort allowed locations by projection along (vx, vy)
        std::vector<int> ord(allowed.size());
        std::iota(ord.begin(), ord.end(), 0);
        std::sort(ord.begin(), ord.end(), [&](int u, int v) {
          double pu = vx * mds_x[allowed[u]] + vy * mds_y[allowed[u]];
          double pv = vx * mds_x[allowed[v]] + vy * mds_y[allowed[v]];
          return pu != pv ? pu < pv : allowed[u] < allowed[v];
        });

        // Pick best split index p (0 <= p < sz-1) with balanced mass [0.10, 0.90]
        double cum = 0.0;
        double best_split_val = -1.0;
        int best_p = -1;
        double best_p_mass = 0.5;
        for (int p = 0; p + 1 < (int)ord.size(); ++p) {
          cum += wts[ord[p]];
          double frac_s = cum / M;
          if (frac_s <= cfg.frac_lo || frac_s >= cfg.frac_hi) continue;
          double p0 = vx * mds_x[allowed[ord[p]]] + vy * mds_y[allowed[ord[p]]];
          double p1 = vx * mds_x[allowed[ord[p + 1]]] + vy * mds_y[allowed[ord[p + 1]]];
          double gap = std::max(0.0, p1 - p0);
          double val = std::min(frac_s, 1.0 - frac_s) * (gap + 0.05 * diam);
          if (val > best_split_val) {
            best_split_val = val;
            best_p = p;
            best_p_mass = frac_s;
          }
        }
        if (best_p < 0) continue;
        double sc = (cfg.flow_weighted ? fac_flow[a] : 1.0) * best_split_val;
        if (sc > best_score) {
          best_score = sc;
          best_lc = lc;
          best_mass_S = best_p_mass;
          best_S.clear();
          best_Sc.clear();
          for (int p = 0; p < (int)ord.size(); ++p) {
            if (p <= best_p) best_S.push_back(allowed[ord[p]]);
            else best_Sc.push_back(allowed[ord[p]]);
          }
        }
      }
      if (best_lc >= 0) {
        did_disj = true;
        int a = free_cols[best_lc];
        std::vector<unsigned char> inS(n, 0);
        for (int r : best_S) inS[r] = 1;
        Node c0 = make_base_child();
        c0.priority = best_mass_S;
        c0.branch_col = a;
        c0.tag = "f" + std::to_string(a) + "HS0(" + std::to_string(best_S.size()) + ")";
        for (int lr = 0; lr < m; ++lr) {
          int r = free_rows[lr];
          if (!inS[r]) c0.elim_orig[(size_t)r * n + a] = 1;
          else if (!c0.elim_orig[(size_t)r * n + a]) c0.branch_allowed_rows.push_back(r);
        }
        Node c1 = make_base_child();
        c1.priority = 1.0 - best_mass_S;
        c1.branch_col = a;
        c1.tag = "f" + std::to_string(a) + "HS1(" + std::to_string(best_Sc.size()) + ")";
        for (int lr = 0; lr < m; ++lr) {
          int r = free_rows[lr];
          if (inS[r]) c1.elim_orig[(size_t)r * n + a] = 1;
          else if (!c1.elim_orig[(size_t)r * n + a]) c1.branch_allowed_rows.push_back(r);
        }
        children.push_back(std::move(c0));
        children.push_back(std::move(c1));
      }
    }

    if (!did_disj) {
      // Standard cell branching (Baseline or fallback when cluster/spatial splits exhausted)
      bool chose_row = true;
      int orig_line = -1;
      choose_cell_line(q, qr, nd, xbar, free_rows, free_cols, cfg.cell_rule, chose_row, orig_line);
      int lpos = -1;
      if (chose_row) {
        for (int lr = 0; lr < m; ++lr) if (free_rows[lr] == orig_line) { lpos = lr; break; }
        for (int lc = 0; lc < m; ++lc) {
          int c = free_cols[lc];
          if (nd.elim_orig[(size_t)orig_line * n + c]) continue;
          Node ch = make_base_child();
          ch.assign.fix(orig_line, c);
          ch.fixes_since_parent.push_back({orig_line, c});
          ch.priority = xbar[(size_t)lpos * m + lc];
          ch.tag = "r" + std::to_string(orig_line) + ":" + std::to_string(c);
          children.push_back(std::move(ch));
        }
      } else {
        for (int lc = 0; lc < m; ++lc) if (free_cols[lc] == orig_line) { lpos = lc; break; }
        for (int lr = 0; lr < m; ++lr) {
          int r = free_rows[lr];
          if (nd.elim_orig[(size_t)r * n + orig_line]) continue;
          Node ch = make_base_child();
          ch.assign.fix(r, orig_line);
          ch.fixes_since_parent.push_back({r, orig_line});
          ch.priority = xbar[(size_t)lr * m + lpos];
          ch.tag = "c" + std::to_string(r) + ":" + std::to_string(orig_line);
          children.push_back(std::move(ch));
        }
      }
      st.cell_branches++;
      st.by_depth[nd.depth].cell_branched++;
    } else {
      st.disj_branches++;
      st.by_depth[nd.depth].disj_branched++;
    }

    // SOUNDNESS CHECK 1: Exact partition check BEFORE propagation
    if (has_opt) {
      int opt_children = 0;
      for (const auto &ch : children)
        if (node_contains_perm(ch, sol.perm)) opt_children++;
      if (opt_children != 1) {
        fprintf(stderr, "FATAL PARTITION ERROR: opt perm in %d children (expected 1) at %s!\n",
                opt_children, nd.tag.c_str());
        abort();
      }
    }

    // Propagate each child & drop infeasible children
    std::vector<Node> live;
    live.reserve(children.size());
    for (auto &ch : children) {
      const bool ch_opt_pre = has_opt && node_contains_perm(ch, sol.perm);
      bool feas = propagate(ch, cfg.use_gac, st.forced_fixings, st.gac_elims);
      if (!feas) {
        if (ch_opt_pre) {
          fprintf(stderr, "FATAL PROPAGATION ERROR: opt child %s declared infeasible!\n", ch.tag.c_str());
          abort();
        }
        st.nodes_fathomed_infeas++;
        st.ensure_depth(ch.depth);
        st.by_depth[ch.depth].infeas_prop++;
        continue;
      }
      if (ch_opt_pre && !node_contains_perm(ch, sol.perm)) {
        fprintf(stderr, "FATAL PROPAGATION ERROR: opt perm lost during propagation of %s!\n", ch.tag.c_str());
        abort();
      }
      live.push_back(std::move(ch));
    }
    st.total_children_created += (long long)live.size();

    // Order children: highest priority explored FIRST
    if (cfg.bfs) {
      std::sort(live.begin(), live.end(), [](const Node &a, const Node &b) {
        return a.priority > b.priority;
      });
      for (auto &ch : live) bfs_q.push_back(std::move(ch));
    } else {
      // Push lowest priority first so highest priority is on top of stack!
      std::sort(live.begin(), live.end(), [](const Node &a, const Node &b) {
        return a.priority < b.priority;
      });
      for (auto &ch : live) stack.push_back(std::move(ch));
    }
    st.branch_cpu += cpu_now() - t_br0;
  }

    double total_cpu = cpu_now() - t_total_start;
    if ((loaded_from_disk || (modes_to_run.size() > 1 && cur_mode != modes_to_run.front())) && root_cache.valid) {
      total_cpu += root_cache.dnn_cpu + root_cache.cp_cpu;
    }
    const bool complete = (cfg.bfs ? bfs_q.empty() : stack.empty()) && st.nodes_depth_cap == 0;

    if (complete && !cfg.fixed_cutoff) {
      if (best_perm.empty() || fabs(cur_inc - sol.opt) > 1e-3) {
        fprintf(stderr, "FATAL OPTIMALITY ERROR: complete solve ended with cur_inc=%.1f != opt=%.0f!\n",
                cur_inc, sol.opt);
        return 3;
      }
    }

    printf("SUMMARY mode=%s complete=%d best_inc=%.0f opt=%.0f nodes=%lld branched=%lld "
           "(disj=%lld cell=%lld) children=%lld fath_dnn=%lld fath_cp=%lld fath_infeas=%lld "
           "leaves=%lld depth_cap=%lld forced_fix=%lld gac_elims=%lld max_d=%d min_m=%d "
           "dnn_it=%lld cp_it=%lld tot_it=%lld dnn_cpu=%.2f cp_cpu=%.2f br_cpu=%.2f tot_cpu=%.2f\n",
           mode_name, complete ? 1 : 0, cur_inc, sol.opt, st.nodes_visited, st.nodes_branched,
           st.disj_branches, st.cell_branches, st.total_children_created,
           st.nodes_fathomed_dnn, st.nodes_fathomed_cp, st.nodes_fathomed_infeas,
           st.nodes_leaf, st.nodes_depth_cap, st.forced_fixings, st.gac_elims,
           st.max_depth_seen, st.min_m_seen,
           st.dnn_iters, st.cp_iters, st.dnn_iters + st.cp_iters,
           st.dnn_cpu, st.cp_cpu, st.branch_cpu, total_cpu);

    printf("DEPTH_TABLE:\n");
    for (size_t d = 0; d < st.by_depth.size(); ++d) {
      const auto &ds = st.by_depth[d];
      if (ds.nodes == 0 && ds.infeas_prop == 0) continue;
      double mean_lb = ds.lb_cnt > 0 ? ds.sum_lb / ds.lb_cnt : -HUGE_VAL;
      printf("  d=%zu nodes=%lld fath=%lld br=%lld (disj=%lld cell=%lld) infeas=%lld "
             "min_lb=%.1f mean_lb=%.1f max_lb=%.1f gap_min=%.1f it=%lld+%lld cpu=%.2f\n",
             d, ds.nodes, ds.fathomed, ds.branched, ds.disj_branched, ds.cell_branched,
             ds.infeas_prop,
             ds.lb_cnt > 0 ? ds.min_lb : 0.0,
             ds.lb_cnt > 0 ? mean_lb : 0.0,
             ds.lb_cnt > 0 ? ds.max_lb : 0.0,
             ds.lb_cnt > 0 ? (sol.opt - ds.min_lb) : 0.0,
             ds.admm_iters, ds.cp_iters, ds.cpu);
    }
    fflush(stdout);
  }  // end modes_to_run

  branch_shutdown();
  delete q;
  return 0;
}
