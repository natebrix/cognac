// Paired grid-QAP frontier lab on identical certified CP iterates (sko42t & sko49t).
// Compares on the exact same CP exit state:
//   - M0_20k:      production Mode 0 (20,000 visits/child)
//   - M1_20k:      Mode 1 (retain forced-LAP duals, 20,000 visits/child)
//   - M2_20k:      Mode 2 (both-sides duals & smallest-domain branching, 20,000 visits/child)
//   - M2_retry:    Mode 2 (20,000 + selective 500,000 retry when <=10 and <=25% limited)
//   - M2_100k:     Mode 2 (100,000 visits/child across the line)
//   - M6_20k:      Mode 6 (flow tie-break + incremental true QAP, 20,000 visits/child)
//   - ChildGL2:    Child-conditioned 2-level GL re-reduction on pair_cost + Mode 2 (20,000)
//   - ChildGL2+T1: Child-conditioned 2-level GL re-reduction + exact 1-fixed triangle-slack
//                  pair collapse from active grid cuts + Mode 2 (20,000)
#include "rcbound.C"
#include "qap.h"
#include "assign.h"
#include "dnn.h"
#include "dnncut.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <iostream>
#include <numeric>
#include <random>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
using Status = RCBound::ChildStatus;

void require(bool ok, const char *msg) {
  if (!ok) throw std::runtime_error(msg);
}

struct DenseMat {
  MAT m{};
  std::vector<double> data;
  std::vector<double *> rows;
  explicit DenseMat(int n) : data(n * n, 0.0), rows(n) {
    m.m = m.n = n;
    for (int i = 0; i < n; ++i) rows[i] = data.data() + i * n;
    m.me = rows.data();
  }
  double *operator[](int i) { return rows[i]; }
};

std::vector<std::pair<int, int>> parse_fixes(const std::string &s) {
  std::vector<std::pair<int, int>> out;
  if (s.empty() || s == "-") return out;
  std::istringstream is(s);
  std::string tok;
  while (std::getline(is, tok, ',')) {
    auto pos = tok.find(':');
    require(pos != std::string::npos, "bad fix");
    out.push_back({std::stoi(tok.substr(0, pos)), std::stoi(tok.substr(pos + 1))});
  }
  return out;
}

// Compute exact integer slack sigma_t(z0, z1, z2) in {0, 1} for dnncut.C's 4 types.
int tri_slack(int type, int z0, int z1, int z2) {
  if (type == 0) return z0 - z0 * z1 - z0 * z2 + z1 * z2;
  if (type == 1) return z1 - z0 * z1 - z1 * z2 + z0 * z2;
  if (type == 2) return z2 - z0 * z2 - z1 * z2 + z0 * z1;
  return 1 - z0 - z1 - z2 + z0 * z1 + z0 * z2 + z1 * z2;
}

Status child_gl2_screen(const RCBound &parent_rc, const QAP &qr, const DNNPool &pool,
                        const std::vector<int> &rows_orig, const std::vector<int> &cols_orig,
                        int n_orig, int row0, int col0, bool use_tri1, int max_nodes,
                        I &visits_out, I &gain_ticks_out) {
  const auto &p = *parent_rc.impl;
  const int m = p.m;
  const int mp = m - 1;
  visits_out = 0;
  gain_ticks_out = 0;
  require(mp >= 2, "m too small for child GL2");

  const I rem0 = p.budget(p.goal) - p.outer[col0][row0];
  if (rem0 < 0) return Status::Excluded;

  std::vector<int> b_list, a_list;
  b_list.reserve(mp);
  a_list.reserve(mp);
  std::vector<int> b_to_u(m, -1), a_to_v(m, -1);
  for (int b = 0; b < m; ++b) if (b != col0) { b_to_u[b] = (int)b_list.size(); b_list.push_back(b); }
  for (int a = 0; a < m; ++a) if (a != row0) { a_to_v[a] = (int)a_list.size(); a_list.push_back(a); }

  auto get_pair = [&](int b1, int a1, int b2, int a2) -> I {
    const size_t x = static_cast<size_t>(b1 * m + a1) * (m * m) + (b2 * m + a2);
    return p.pair_cost_wide.empty() ? static_cast<I>(p.pair_cost[x]) : p.pair_cost_wide[x];
  };

  // Baseline 1-LAP value (same as standard screen's forced LAP)
  Matrix sub1{};
  for (int u = 0; u < mp; ++u)
    for (int v = 0; v < mp; ++v)
      sub1[u][v] = p.outer[b_list[u]][a_list[v]] + get_pair(col0, row0, b_list[u], a_list[v]);
  I lap1 = 0;
  if (!reduce_lap(mp, sub1, lap1)) return Status::Invalid;
  if (lap1 > rem0) return Status::Excluded;

  const int cp_count = mp * mp;
  const I cap = rem0 + 1;
  std::vector<I> pchild(static_cast<size_t>(cp_count) * cp_count, 0);
  for (int u1 = 0; u1 < mp; ++u1) {
    for (int v1 = 0; v1 < mp; ++v1) {
      const int e1 = u1 * mp + v1;
      for (int u2 = u1 + 1; u2 < mp; ++u2) {
        for (int v2 = 0; v2 < mp; ++v2) {
          if (v2 == v1) continue;
          const int e2 = u2 * mp + v2;
          const I pv = std::min(cap, get_pair(b_list[u1], a_list[v1], b_list[u2], a_list[v2]));
          pchild[static_cast<size_t>(e1) * cp_count + e2] = pv;
          pchild[static_cast<size_t>(e2) * cp_count + e1] = pv;
        }
      }
    }
  }

  // Optional exact 1-fixed triangle-slack pair collapse (supports both side=1 and side=0)
  if (use_tri1 && !pool.cuts.empty()) {
    std::vector<int> orig_to_a(n_orig, -1), orig_to_b(n_orig, -1);
    for (int a = 0; a < m; ++a) orig_to_a[rows_orig[a]] = a;
    for (int b = 0; b < m; ++b) orig_to_b[cols_orig[b]] = b;

    // Region membership masks on `pool.side` (0: A-rows, 1: B-cols)
    const int nreg = static_cast<int>(pool.regions.size());
    std::vector<std::vector<char>> reg_in(nreg, std::vector<char>(m, 0));
    for (int r = 0; r < nreg; ++r) {
      for (int orig : pool.regions[r]) {
        int loc = (pool.side == 0) ? orig_to_a[orig] : orig_to_b[orig];
        if (loc >= 0) reg_in[r][loc] = 1;
      }
    }

    for (const DNNPoolCut &c : pool.cuts) {
      if (!(c.mu > 0) || c.region < 0 || c.region >= nreg || c.mem.size() != 3) continue;
      const double mu_down = std::nextafter(c.mu, 0.0);
      const double scaled = std::floor(mu_down * static_cast<double>(p.scale));
      if (!(scaled >= 1.0)) continue;
      const I wt = std::min(cap, static_cast<I>(scaled));

      int loc[3];
      for (int q = 0; q < 3; ++q)
        loc[q] = (pool.side == 0) ? orig_to_b[c.mem[q]] : orig_to_a[c.mem[q]];
      if (loc[0] < 0 || loc[1] < 0 || loc[2] < 0) continue;

      const int fixed_other = (pool.side == 0) ? col0 : row0;
      const int fixed_reg = (pool.side == 0) ? row0 : col0;
      int pos_fixed = -1;
      for (int q = 0; q < 3; ++q) if (loc[q] == fixed_other) pos_fixed = q;
      if (pos_fixed < 0) continue;

      const int z_fix = reg_in[c.region][fixed_reg] ? 1 : 0;
      const int q1 = (pos_fixed == 0) ? 1 : 0;
      const int q2 = (pos_fixed == 2) ? 1 : 2;
      // Find unique (beta1, beta2) in {0,1}^2 where tri_slack == 1
      int pay_b1 = -1, pay_b2 = -1, hits = 0;
      for (int b1 = 0; b1 <= 1; ++b1) {
        for (int b2 = 0; b2 <= 1; ++b2) {
          int z[3] = {};
          z[pos_fixed] = z_fix;
          z[q1] = b1;
          z[q2] = b2;
          const int sl = tri_slack(c.type, z[0], z[1], z[2]);
          require(sl == 0 || sl == 1, "triangle slack outside {0,1}");
          if (sl == 1) { pay_b1 = b1; pay_b2 = b2; ++hits; }
        }
      }
      require(hits == 1, "expected unique paying bit-pair for 1-fixed triangle");

      if (pool.side == 1) {
        // Triple is on A-rows; regions are on B-cols
        const int v1 = a_to_v[loc[q1]], v2 = a_to_v[loc[q2]];
        if (v1 < 0 || v2 < 0 || v1 == v2) continue;
        for (int u1 = 0; u1 < mp; ++u1) {
          if ((reg_in[c.region][b_list[u1]] ? 1 : 0) != pay_b1) continue;
          const int e1 = u1 * mp + v1;
          for (int u2 = 0; u2 < mp; ++u2) {
            if (u2 == u1 || (reg_in[c.region][b_list[u2]] ? 1 : 0) != pay_b2) continue;
            const int e2 = u2 * mp + v2;
            I &xy = pchild[static_cast<size_t>(e1) * cp_count + e2];
            I &yx = pchild[static_cast<size_t>(e2) * cp_count + e1];
            xy = std::min(cap, xy + wt);
            yx = std::min(cap, yx + wt);
          }
        }
      } else {
        // Triple is on B-cols; regions are on A-rows
        const int u1 = b_to_u[loc[q1]], u2 = b_to_u[loc[q2]];
        if (u1 < 0 || u2 < 0 || u1 == u2) continue;
        for (int v1 = 0; v1 < mp; ++v1) {
          if ((reg_in[c.region][a_list[v1]] ? 1 : 0) != pay_b1) continue;
          const int e1 = u1 * mp + v1;
          for (int v2 = 0; v2 < mp; ++v2) {
            if (v2 == v1 || (reg_in[c.region][a_list[v2]] ? 1 : 0) != pay_b2) continue;
            const int e2 = u2 * mp + v2;
            I &xy = pchild[static_cast<size_t>(e1) * cp_count + e2];
            I &yx = pchild[static_cast<size_t>(e2) * cp_count + e1];
            xy = std::min(cap, xy + wt);
            yx = std::min(cap, yx + wt);
          }
        }
      }
    }
  }

  // Run child-level 2-level GL reduction on (c1, pchild) over mp x mp
  RCBound child_rc;
  child_rc.set_mode(2);
  child_rc.impl = std::make_unique<RCBound::Impl>();
  auto &xc = *child_rc.impl;
  xc.m = mp;
  xc.search_mode = 2;
  xc.tail_cap = 10;
  xc.scale = p.scale;
  xc.goal = p.goal;
  xc.offset = p.offset;
  xc.levels.reset(new Matrix[mp]);

  // Build child reduced QAP (mp x mp) so any leaf evaluation matches parent's QAP exactly
  DenseMat Ac(mp), Bc(mp), Cc(mp);
  double shift_c = qr.shift + qr.C->me[row0][col0] + qr.A->me[row0][row0] * qr.B->me[col0][col0];
  for (int v1 = 0; v1 < mp; ++v1) {
    const int a1 = a_list[v1];
    for (int v2 = 0; v2 < mp; ++v2) Ac[v1][v2] = qr.A->me[a1][a_list[v2]];
  }
  for (int u1 = 0; u1 < mp; ++u1) {
    const int b1 = b_list[u1];
    for (int u2 = 0; u2 < mp; ++u2) Bc[u1][u2] = qr.B->me[b1][b_list[u2]];
  }
  for (int v = 0; v < mp; ++v) {
    const int a = a_list[v];
    for (int u = 0; u < mp; ++u) {
      const int b = b_list[u];
      Cc[v][u] = qr.C->me[a][b] + qr.A->me[a][row0] * qr.B->me[b][col0] +
                 qr.A->me[row0][a] * qr.B->me[col0][b];
    }
  }
  require(xc.objective(&Ac.m, &Bc.m, &Cc.m, shift_c), "child objective invalid");

  const bool fit32 = cap + 2 < static_cast<I>(std::numeric_limits<std::uint32_t>::max());
  if (fit32) xc.pair_cost.assign(static_cast<size_t>(cp_count) * cp_count, 0u);
  else xc.pair_cost_wide.assign(static_cast<size_t>(cp_count) * cp_count, 0);

  Matrix inner_sub{};
  for (int u1 = 0; u1 < mp; ++u1) {
    for (int v1 = 0; v1 < mp; ++v1) {
      const int e1 = u1 * mp + v1;
      for (int u2 = 0; u2 < mp; ++u2) if (u2 != u1) {
        for (int v2 = 0; v2 < mp; ++v2) if (v2 != v1) {
          const int e2 = u2 * mp + v2;
          const I pv = pchild[static_cast<size_t>(e1) * cp_count + e2];
          inner_sub[u2 - (u2 > u1)][v2 - (v2 > v1)] = (e1 < e2) ? (pv / 2) : ((pv + 1) / 2);
        }
      }
      I inner_val = 0;
      if (!reduce_lap(mp - 1, inner_sub, inner_val)) return Status::Invalid;
      xc.outer[u1][v1] = p.outer[b_list[u1]][a_list[v1]] +
                         get_pair(col0, row0, b_list[u1], a_list[v1]) + inner_val;
      for (int u2 = 0; u2 < mp; ++u2) if (u2 != u1) {
        for (int v2 = 0; v2 < mp; ++v2) if (v2 != v1) {
          const int e2 = u2 * mp + v2;
          const I rv = std::min(cap, inner_sub[u2 - (u2 > u1)][v2 - (v2 > v1)]);
          if (fit32) {
            auto &xy = xc.pair_cost[static_cast<size_t>(e1) * cp_count + e2];
            auto &yx = xc.pair_cost[static_cast<size_t>(e2) * cp_count + e1];
            xy = static_cast<std::uint32_t>(std::min<I>(cap, static_cast<I>(xy) + rv));
            yx = static_cast<std::uint32_t>(std::min<I>(cap, static_cast<I>(yx) + rv));
          } else {
            xc.pair_cost_wide[static_cast<size_t>(e1) * cp_count + e2] += rv;
            xc.pair_cost_wide[static_cast<size_t>(e2) * cp_count + e1] += rv;
          }
        }
      }
    }
  }

  I child_gl = 0;
  if (!reduce_lap(mp, xc.outer, child_gl)) return Status::Invalid;
  gain_ticks_out = child_gl - lap1;
  if (child_gl > rem0) return Status::Excluded;

  // Set xc.gl so budget(goal) == rem0 - child_gl
  xc.gl = p.gl + p.outer[col0][row0] + child_gl;
  require(xc.budget(xc.goal) == rem0 - child_gl, "child budget identity mismatch");
  auto res = child_rc.direct(max_nodes);
  visits_out = child_rc.nodes;
  return res.status;
}

} // namespace

int main(int argc, char **argv) {
  // Usage: sko_grid_lab <tag> <dat> <gridR:C> <side> <cutoff> <cp_iters> <wc_gap> <fixes> <line>
  require(argc >= 10, "usage: sko_grid_lab <tag> <dat> <R:C> <side> <cutoff> <cp_iters> <wc_gap> <fixes> <line>");
  const std::string tag = argv[1];
  char *dat_path = argv[2];
  int grid_r = 0, grid_c = 0;
  require(std::sscanf(argv[3], "%d:%d", &grid_r, &grid_c) == 2, "bad grid R:C");
  const int side = std::stoi(argv[4]);
  const double cutoff = std::stod(argv[5]);
  const int cp_iters = std::stoi(argv[6]);
  const double wc_gap = std::stod(argv[7]);
  const auto fixes = parse_fixes(argv[8]);
  const std::string line_str = argv[9];

  QAP *q = readQAPLIB(dat_path);
  require(q != nullptr, "cannot read dat");
  set_fathom_tolerance(q);
  require(symmetrize_QAP(q), "cannot symmetrize");
  const int n = q->A->m;

  QAPAssignment node(n);
  for (auto [r, c] : fixes) node.fix(r, c);
  std::vector<int> free_rows, free_cols;
  for (int i = 0; i < n; ++i) {
    if (node.p[i] == NONE) free_rows.push_back(i);
    if (node.pinv[i] == NONE) free_cols.push_back(i);
  }
  const int m = static_cast<int>(free_rows.size());
  QAP qr;
  reduceQAP(q, &qr, node);

  const bool is_row = line_str[0] == 'r';
  const int orig_line = std::stoi(line_str.substr(1));
  int local_line = -1;
  const auto &line_vec = is_row ? free_rows : free_cols;
  for (int i = 0; i < m; ++i) if (line_vec[i] == orig_line) local_line = i;
  require(local_line >= 0, "requested line already fixed");

  DNNParams dp;
  dp.max_iter = 300;
  dp.hopeless_after = 300;
  dp.gamma = 1.0;
  dp.gamma1 = 1.0;
  dp.beta = 0.3;
  dp.cheb_degree = 3;
  dp.tight_lam = 2;
  dp.refresh = 40;
  dp.beta_sched = "two,f=1.6667,t=60,w=0.25,wc=1.4";
  dp.lazycert = 1;
  dp.cp_lazycert = 0;
  dp.rc_auto_scale = true;

  DNNWarm warm;
  const clock_t t0 = std::clock();
  DNNResult r1 = dnn_bound(qr.A, qr.B, qr.C, qr.shift, cutoff, dp, nullptr, &warm);

  DNNCutParams cp;
  cp.side = side;
  cp.grid_rows = grid_r;
  cp.grid_cols = grid_c;
  cp.warm_primal = 1;
  cp.cp_iters = cp_iters;
  cp.cp_wc_gap = wc_gap;
  cp.cp_extrap = 100;
  cp.cp_extrap_gamma = 1.0;
  cp.cp_extrap_guard = 30;
  cp.cp_extrap_mode = 2;

  DNNPool pool_out;
  const std::vector<int> &free_side = (side == 0) ? free_rows : free_cols;
  std::vector<int> other_side = (side == 0) ? free_cols : free_rows;
  cp.pool_out = &pool_out;
  cp.other_orig = &other_side;

  RCBound rc;
  bool attempted = false, ready = false;
  long long scale = 0;
  double cert_cpu = 0;
  dp.rc_bound_out = &rc;
  dp.rc_attempted_out = &attempted;
  dp.rc_ready_out = &ready;
  dp.rc_scale_out = &scale;
  dp.rc_cpu_out = &cert_cpu;

  DNNCutResult cr = dnn_cut_cp(qr.A, qr.B, qr.C, qr.shift, cutoff, dp, free_side, n, cp, &warm, r1.lb, r1.primal);
  const double solve_cpu = double(std::clock() - t0) / CLOCKS_PER_SEC;
  require(ready, "CP solve either fathomed or failed to produce RC certificate");

  std::printf("NODE %s m=%d first_lb=%.4f cp_lb=%.4f shortfall=%.2f iters=%d active_cuts=%zu "
              "scale=%lld cert_init_cpu=%.3fs solve_cpu=%.2fs line=%s\n",
              tag.c_str(), m, r1.lb, cr.best_lb, cutoff - cr.best_lb, cr.iterations,
              pool_out.cuts.size(), scale, cert_cpu, solve_cpu, line_str.c_str());
  std::fflush(stdout);

  auto run_standard_arm = [&](const char *name, int mode, int cap, int retry_cap) {
    rc.set_mode(mode);
    const I n0 = rc.nodes;
    const clock_t c0 = std::clock();
    int excl = 0, solved = 0;
    std::vector<int> lim;
    for (int k = 0; k < m; ++k) {
      int r = is_row ? local_line : k, c = is_row ? k : local_line;
      auto res = rc.screen(r, c, cap);
      if (res.status == Status::Excluded) ++excl;
      else if (res.status == Status::Solved) ++solved;
      else lim.push_back(k);
    }
    bool retried = false;
    if (retry_cap > cap && !lim.empty() && static_cast<int>(lim.size()) <= 10 &&
        4 * static_cast<int>(lim.size()) <= m) {
      retried = true;
      rc.set_mode(std::max(mode, 2));
      for (int k : lim) {
        int r = is_row ? local_line : k, c = is_row ? k : local_line;
        auto res = rc.screen(r, c, retry_cap);
        if (res.status == Status::Excluded) ++excl;
        else if (res.status == Status::Solved) ++solved;
      }
    }
    const double cpu = double(std::clock() - c0) / CLOCKS_PER_SEC;
    std::printf("  ARM %-12s | excl=%2d/%2d solved=%d open=%2d | visits=%8lld | cpu=%.3fs%s\n",
                name, excl, m, solved, m - excl - solved, rc.nodes - n0, cpu,
                retried ? " (retry fired)" : "");
    std::fflush(stdout);
  };

  run_standard_arm("M0_20k", 0, 20000, 0);
  run_standard_arm("M1_20k", 1, 20000, 0);
  run_standard_arm("M2_20k", 2, 20000, 0);
  run_standard_arm("M2_retry500k", 2, 20000, 500000);
  run_standard_arm("M2_100k", 2, 100000, 0);
  run_standard_arm("M6_20k", 6, 20000, 0);

  // ChildGL2 arms: run standard M2_20k first, and on survivors run child_gl2_screen!
  for (bool tri1 : {false, true}) {
    rc.set_mode(2);
    const clock_t c0 = std::clock();
    int excl = 0, solved = 0, gl2_zero_excl = 0;
    I visits = 0;
    double max_gain_obj = 0.0, mean_gain_obj = 0.0;
    int survivors_tested = 0;
    for (int k = 0; k < m; ++k) {
      int r = is_row ? local_line : k, c = is_row ? k : local_line;
      const I n_before = rc.nodes;
      auto res = rc.screen(r, c, 20000);
      visits += rc.nodes - n_before;
      if (res.status == Status::Excluded) { ++excl; continue; }
      if (res.status == Status::Solved) { ++solved; continue; }
      ++survivors_tested;
      I v2 = 0, gain_ticks = 0;
      Status st2 = child_gl2_screen(rc, qr, pool_out, free_rows, free_cols, n,
                                    r, c, tri1, 20000, v2, gain_ticks);
      visits += v2;
      const double gain_obj = static_cast<double>(gain_ticks) / static_cast<double>(scale);
      mean_gain_obj += gain_obj;
      max_gain_obj = std::max(max_gain_obj, gain_obj);
      if (st2 == Status::Excluded) {
        ++excl;
        if (v2 == 0) ++gl2_zero_excl;
      } else if (st2 == Status::Solved) {
        ++solved;
      }
    }
    if (survivors_tested > 0) mean_gain_obj /= survivors_tested;
    const double cpu = double(std::clock() - c0) / CLOCKS_PER_SEC;
    std::printf("  ARM %-12s | excl=%2d/%2d solved=%d open=%2d | visits=%8lld | cpu=%.3fs | "
                "survivor_GL2_gain: mean=+%.3f max=+%.3f obj (0-vis excl=%d)\n",
                tri1 ? "ChildGL2+T1" : "ChildGL2", excl, m, solved, m - excl - solved,
                visits, cpu, mean_gain_obj, max_gain_obj, gl2_zero_excl);
    std::fflush(stdout);
  }

  delete q;
  return 0;
}
