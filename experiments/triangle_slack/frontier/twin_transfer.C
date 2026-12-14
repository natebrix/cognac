// Benchmark RCBound::transfer on archived tai60b twin certificates (.pool.rc.gz)
// and live depth-2 twin grandchildren (i:x,j:y <-> i:y,j:x) via dnn_cut_cp.
#include "rcbound.C"
#include "qap.h"
#include "assign.h"
#include "dnn.h"
#include "dnncut.h"

#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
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

void build_assignment(int n, const std::vector<std::pair<int, int>> &fixes,
                      QAPAssignment &node, std::vector<int> &rows, std::vector<int> &cols) {
  node = QAPAssignment(n);
  for (auto [r, c] : fixes) {
    require(r >= 0 && r < n && c >= 0 && c < n, "fix out of range");
    require(node.p[r] == NONE && node.pinv[c] == NONE, "duplicate fix");
    node.fix(r, c);
  }
  rows.clear();
  cols.clear();
  for (int i = 0; i < n; ++i) {
    if (node.p[i] == NONE) rows.push_back(i);
    if (node.pinv[i] == NONE) cols.push_back(i);
  }
}

I rearrangement_min_delta(int m, const DenseMat &CP, double sP,
                          const DenseMat &CQ, double sQ, bool rank1_check,
                          const std::vector<I> &u_vec, const std::vector<I> &v_vec) {
  // Exact min over all permutations X of (sQ - sP) + sum_i (CQ[i][p(i)] - CP[i][p(i)])
  // via exact m x m integer Hungarian reduce_lap!
  require(m <= N, "m > max_free");
  Matrix diff{};
  for (int i = 0; i < m; ++i)
    for (int j = 0; j < m; ++j)
      diff[j][i] = static_cast<I>(std::llround(CQ.data[i * m + j] - CP.data[i * m + j]));
  I lap_min = 0;
  require(reduce_lap(m, diff, lap_min), "diff LAP failed");
  I exact = static_cast<I>(std::llround(sQ - sP)) + lap_min;
  if (rank1_check && !u_vec.empty()) {
    auto u = u_vec, v = v_vec;
    std::sort(u.begin(), u.end());
    std::sort(v.begin(), v.end(), std::greater<I>());
    I dot = static_cast<I>(std::llround(sQ - sP));
    for (int i = 0; i < m; ++i) dot += u[i] * v[i];
    require(dot == exact, "rearrangement rank-1 dot product differed from exact LAP min");
  }
  return exact;
}

int run_cached() {
  int m = 0, line_is_row = -1, line_idx = -1;
  double poly = 0, base_P = 0, sP = 0, sQ = 0;
  I offset_P = 0, target = 0;
  std::cin >> m >> offset_P >> target >> poly >> base_P >> sP >> sQ >> line_is_row >> line_idx;
  require(std::cin.good() && m >= 2 && m <= N, "bad cached header");

  DenseMat A(m), B(m), CP(m), CQ(m);
  for (int i = 0; i < m; ++i)
    for (int j = 0; j < m; ++j) std::cin >> B[i][j];
  for (int i = 0; i < m; ++i)
    for (int j = 0; j < m; ++j) std::cin >> A[i][j];
  for (int i = 0; i < m; ++i)
    for (int j = 0; j < m; ++j) std::cin >> CP[i][j];
  for (int i = 0; i < m; ++i)
    for (int j = 0; j < m; ++j) std::cin >> CQ[i][j];

  RCBound rcP;
  rcP.impl = std::make_unique<RCBound::Impl>();
  auto &xp = *rcP.impl;
  xp.m = m;
  xp.scale = 256;
  xp.goal = target;
  xp.offset = offset_P;
  I c_goal = 0, c_off = 0;
  std::cin >> c_goal >> c_off >> xp.gl;
  require(std::cin.good() && c_goal == target && c_off == offset_P, "cache header mismatch");
  const int count = m * m;
  xp.levels.reset(new Matrix[m]);
  const I room = xp.budget(target);
  const bool fit32 = room + 2 < static_cast<I>(std::numeric_limits<std::uint32_t>::max());
  if (fit32) xp.pair_cost.assign(static_cast<size_t>(count) * count, 0u);
  else xp.pair_cost_wide.assign(static_cast<size_t>(count) * count, 0);

  for (int idx = 0; idx < count; ++idx)
    std::cin >> xp.outer[idx / m][idx % m];
  for (int i = 0; i < count; ++i) {
    for (int j = i + 1; j < count; ++j) {
      if (i / m == j / m || i % m == j % m ||
          xp.outer[i / m][i % m] + xp.outer[j / m][j % m] > room)
        continue;
      I v = 0;
      std::cin >> v;
      require(std::cin.good() && v >= 0, "bad cached pair cost");
      if (fit32) {
        xp.pair_cost[static_cast<size_t>(i) * count + j] =
          xp.pair_cost[static_cast<size_t>(j) * count + i] = static_cast<std::uint32_t>(v);
      } else {
        xp.pair_cost_wide[static_cast<size_t>(i) * count + j] =
          xp.pair_cost_wide[static_cast<size_t>(j) * count + i] = v;
      }
    }
  }
  require(xp.objective(&A.m, &B.m, &CP.m, sP), "rcP objective invalid");
  rcP.gl_loss = poly - static_cast<double>(xp.gl) / 256.0;

  const double cutoff = static_cast<double>(target) - 0.95;
  const I min_delta = rearrangement_min_delta(m, CP, sP, CQ, sQ, false, {}, {});
  const double scalar_transfer_lb = base_P + static_cast<double>(min_delta);

  RCBound rcQ;
  auto t0 = std::chrono::steady_clock::now();
  require(rcQ.transfer(rcP, &A.m, &B.m, &CQ.m, sQ, cutoff), "rcQ.transfer failed");
  double transfer_ms = std::chrono::duration<double, std::milli>(
      std::chrono::steady_clock::now() - t0).count();

  const I zv_P = rcP.zero_visit_bound();
  const I zv_Q = rcQ.zero_visit_bound();

  // Direct cutoff test on Q in mode 2 and mode 6 (5,000,000 cap)
  auto run_direct = [&](int md, int cap) {
    rcQ.set_mode(md);
    const I n0 = rcQ.nodes;
    const clock_t c0 = std::clock();
    auto res = rcQ.direct(cap);
    const double s = double(std::clock() - c0) / CLOCKS_PER_SEC;
    return std::tuple<Status, I, I, double>(res.status, res.value, rcQ.nodes - n0, s);
  };
  auto [st2, val2, vis2, cpu2] = run_direct(2, 5000000);
  auto [st6, val6, vis6, cpu6] = run_direct(6, 5000000);

  // Staged improve on Q starting from max(zv_Q, scalar_transfer_lb) in mode 14 (1M staged + 4M mode 6)
  rcQ.set_mode(14);
  const double start_Q = std::max(static_cast<double>(zv_Q), scalar_transfer_lb);
  const I ni0 = rcQ.nodes;
  const clock_t ci0 = std::clock();
  std::vector<int> wit;
  const double imp_Q = rcQ.improve(start_Q, 5000000, &wit);
  const double cpu_imp = double(std::clock() - ci0) / CLOCKS_PER_SEC;
  const I vis_imp = rcQ.nodes - ni0;

  // Screen all m children on Q's line (or row 0 if unspecified) with mode 2 (20k + 500k selective retry)
  const bool use_row = (line_is_row >= 0) ? (line_is_row != 0) : true;
  const int idx = (line_idx >= 0 && line_idx < m) ? line_idx : 0;
  rcQ.set_mode(2);
  const I ns0 = rcQ.nodes;
  const clock_t cs0 = std::clock();
  int excl_20k = 0, solved_20k = 0;
  std::vector<int> lim_kids;
  for (int k = 0; k < m; ++k) {
    int r = use_row ? idx : k, c = use_row ? k : idx;
    auto sr = rcQ.screen(r, c, 20000);
    if (sr.status == Status::Excluded) ++excl_20k;
    else if (sr.status == Status::Solved) ++solved_20k;
    else lim_kids.push_back(k);
  }
  int excl_retry = excl_20k, solved_retry = solved_20k;
  if (!lim_kids.empty() && static_cast<int>(lim_kids.size()) <= 10 &&
      4 * static_cast<int>(lim_kids.size()) <= m) {
    for (int k : lim_kids) {
      int r = use_row ? idx : k, c = use_row ? k : idx;
      auto sr = rcQ.screen(r, c, 500000);
      if (sr.status == Status::Excluded) ++excl_retry;
      else if (sr.status == Status::Solved) ++solved_retry;
    }
  }
  const double cpu_scr = double(std::clock() - cs0) / CLOCKS_PER_SEC;
  const I vis_scr = rcQ.nodes - ns0;

  auto sname = [](Status s) {
    return s == Status::Excluded ? "Excluded" : (s == Status::Solved ? "Solved" : "Limited");
  };
  std::printf("RESULT m=%d target=%lld baseP=%.2f min_delta=%lld scalarQ=%.2f "
              "zvP=%lld zvQ=%lld transfer_ms=%.3f | "
              "direct2=%s(%lld,vis=%lld,%.3fs) direct6=%s(%lld,vis=%lld,%.3fs) | "
              "imp14=%.2f(vis=%lld,%.3fs) | "
              "screen_%c%d: 20k=%d+%d/%d retry=%d+%d/%d(vis=%lld,%.3fs)\n",
              m, target, base_P, min_delta, scalar_transfer_lb,
              zv_P, zv_Q, transfer_ms,
              sname(st2), val2, vis2, cpu2,
              sname(st6), val6, vis6, cpu6,
              imp_Q, vis_imp, cpu_imp,
              use_row ? 'r' : 'c', idx,
              excl_20k, solved_20k, m,
              excl_retry, solved_retry, m, vis_scr, cpu_scr);
  return 0;
}

int run_live(int argc, char **argv) {
  // Usage: twin_transfer live <dat> <regions> <cutoff> <cp_iters> <fixesP> <fixesQ>
  require(argc >= 8, "usage: twin_transfer live <dat> <regions> <cutoff> <cp_iters> <fixesP> <fixesQ>");
  char *dat_path = argv[2];
  std::string reg_path = argv[3];
  const double cutoff = std::stod(argv[4]);
  const int cp_iters = std::stoi(argv[5]);
  const auto fixesP = parse_fixes(argv[6]);
  const auto fixesQ = parse_fixes(argv[7]);

  QAP *q = readQAPLIB(dat_path);
  require(q != nullptr, "cannot read QAPLIB dat");
  set_fathom_tolerance(q);
  require(symmetrize_QAP(q), "cannot symmetrize QAP");
  const int n = q->A->m;

  QAPAssignment nodeP, nodeQ;
  std::vector<int> rowsP, colsP, rowsQ, colsQ;
  build_assignment(n, fixesP, nodeP, rowsP, colsP);
  build_assignment(n, fixesQ, nodeQ, rowsQ, colsQ);
  require(rowsP == rowsQ && colsP == colsQ, "twin nodes do not leave identical free rows and columns");
  const int m = static_cast<int>(rowsP.size());

  QAP qrP, qrQ;
  reduceQAP(q, &qrP, nodeP);
  reduceQAP(q, &qrQ, nodeQ);

  std::vector<std::vector<int>> regions;
  if (reg_path != "-") {
    std::ifstream rf(reg_path);
    require(rf.good(), "cannot read regions file");
    for (std::string line; std::getline(rf, line);) {
      std::istringstream is(line);
      std::vector<int> v;
      for (int x; is >> x;) v.push_back(x);
      if (!v.empty()) regions.push_back(v);
    }
  }

  auto solve_cp = [&](QAP &qr, const std::vector<int> &rows, const std::vector<int> &cols,
                      RCBound &rc, double &total_cpu, double &best_lb, long long &scale_out) {
    DNNParams dp;
    dp.max_iter = 250;
    dp.hopeless_after = 0;
    dp.gamma = 1.0;
    dp.gamma1 = 1.0;
    dp.beta = 0.21;
    dp.cheb_degree = 3;
    dp.tight_lam = 2;
    dp.refresh = 120;
    dp.beta_sched = "w=0.36,wc=2.88";
    dp.lazycert = 1;
    dp.cp_lazycert = 1;
    dp.rc_auto_scale = true;

    DNNWarm warm;
    const clock_t t0 = std::clock();
    DNNResult r1 = dnn_bound(qr.A, qr.B, qr.C, qr.shift, cutoff, dp, nullptr, &warm);

    DNNCutParams cp;
    cp.side = 0;
    cp.warm_primal = 1;
    cp.cp_iters = cp_iters;
    cp.cp_sweeps = 2;
    cp.cp_extrap = 100;
    cp.cp_extrap_gamma = 1.0;
    cp.cp_extrap_guard = 30;
    cp.cp_extrap_mode = 2;
    if (regions.empty()) cp.prefix = true;
    else cp.regions = regions;
    std::vector<int> cols_copy = cols;
    cp.other_orig = &cols_copy;

    bool attempted = false, ready = false;
    double cert_cpu = 0;
    dp.rc_bound_out = &rc;
    dp.rc_attempted_out = &attempted;
    dp.rc_ready_out = &ready;
    dp.rc_scale_out = &scale_out;
    dp.rc_cpu_out = &cert_cpu;

    DNNCutResult cr = dnn_cut_cp(qr.A, qr.B, qr.C, qr.shift, cutoff, dp, rows, n, cp, &warm, r1.lb, r1.primal);
    total_cpu = double(std::clock() - t0) / CLOCKS_PER_SEC;
    best_lb = cr.best_lb;
    return ready || cr.status == DNN_FATHOMED;
  };

  RCBound rcP, rcQ_ind, rcQ_tr;
  double cpuP = 0, lbP = 0, cpuQ = 0, lbQ = 0;
  long long scaleP = 0, scaleQ = 0;
  require(solve_cp(qrP, rowsP, colsP, rcP, cpuP, lbP, scaleP), "solve_cp on P failed");

  // Compute exact rearrangement min delta
  DenseMat CP(m), CQ(m);
  for (int i = 0; i < m; ++i)
    for (int j = 0; j < m; ++j) {
      CP[i][j] = qrP.C->me[i][j];
      CQ[i][j] = qrQ.C->me[i][j];
    }
  const I min_delta = rearrangement_min_delta(m, CP, qrP.shift, CQ, qrQ.shift, false, {}, {});
  const double scalar_tr_lb = lbP + static_cast<double>(min_delta);

  auto t_tr = std::chrono::steady_clock::now();
  const bool tr_ok = rcQ_tr.transfer(rcP, qrQ.A, qrQ.B, qrQ.C, qrQ.shift, cutoff);
  const double tr_ms = std::chrono::duration<double, std::milli>(
      std::chrono::steady_clock::now() - t_tr).count();
  require(tr_ok, "live rcQ_tr.transfer failed");

  rcQ_tr.set_mode(14);
  std::vector<int> wit;
  const clock_t ts = std::clock();
  const double tr_imp = rcQ_tr.improve(std::max(scalar_tr_lb, static_cast<double>(rcQ_tr.zero_visit_bound())),
                                       2000000, &wit);
  int tr_excl_r0 = 0;
  rcQ_tr.set_mode(2);
  for (int c = 0; c < m; ++c)
    if (rcQ_tr.screen(0, c, 20000).status == Status::Excluded) ++tr_excl_r0;
  const double tr_search_s = double(std::clock() - ts) / CLOCKS_PER_SEC;

  // Independent solve on Q for ground-truth comparison
  require(solve_cp(qrQ, rowsQ, colsQ, rcQ_ind, cpuQ, lbQ, scaleQ), "solve_cp on Q failed");
  int ind_excl_r0 = 0;
  if (lbQ <= cutoff) {
    rcQ_ind.set_mode(2);
    for (int c = 0; c < m; ++c)
      if (rcQ_ind.screen(0, c, 20000).status == Status::Excluded) ++ind_excl_r0;
  } else {
    ind_excl_r0 = m;
  }

  std::printf("LIVE m=%d cutoff=%.2f scaleP=%lld | "
              "P: lb=%.2f zv=%lld cpu=%.2fs | "
              "Transfer P->Q (%.3f ms + %.3fs search): min_delta=%lld scalar_lb=%.2f zvQ=%lld impQ=%.2f r0_excl=%d/%d | "
              "Independent Q: lb=%.2f cpu=%.2fs r0_excl=%d/%d\n",
              m, cutoff, scaleP,
              lbP, rcP.zero_visit_bound(), cpuP,
              tr_ms, tr_search_s, min_delta, scalar_tr_lb, rcQ_tr.zero_visit_bound(), tr_imp, tr_excl_r0, m,
              lbQ, cpuQ, ind_excl_r0, m);
  delete q;
  return 0;
}
} // namespace

int main(int argc, char **argv) {
  require(argc >= 2, "expected mode: cached or live");
  std::string cmd = argv[1];
  if (cmd == "cached") return run_cached();
  if (cmd == "live") return run_live(argc, argv);
  throw std::runtime_error("unknown mode " + cmd);
}
