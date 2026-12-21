#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <ctime>
#include <string>
#include <vector>
#include <algorithm>
#include <sys/resource.h>
#include "qap.h"
#include "assign.h"
#include "util.h"
#include "dnn.h"
#include "dnncut.h"
#include "settings.h"

static double wall_sec() {
  timespec ts;
  clock_gettime(CLOCK_MONOTONIC, &ts);
  return ts.tv_sec + 1e-9 * ts.tv_nsec;
}

static double proc_cpu_sec() {
  rusage ru;
  getrusage(RUSAGE_SELF, &ru);
  return ru.ru_utime.tv_sec + 1e-6 * ru.ru_utime.tv_usec +
         ru.ru_stime.tv_sec + 1e-6 * ru.ru_stime.tv_usec;
}

static double peak_rss_mib() {
  rusage ru;
  getrusage(RUSAGE_SELF, &ru);
  return ru.ru_maxrss / 1024.0;
}

static std::vector<std::vector<int>> load_regions(const std::string &path) {
  std::vector<std::vector<int>> out;
  FILE *f = fopen(path.c_str(), "r");
  if (!f) { fprintf(stderr, "cannot open regions %s\n", path.c_str()); exit(2); }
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

static bool save_state(const std::string &path, const DNNWarm &w, const DNNPool &pool, double lb, double primal) {
  FILE *f = fopen(path.c_str(), "wb");
  if (!f) return false;
  int has_basis = (!w.Xs.empty() && w.kb > 0) ? 1 : 0;
  fwrite(&w.m, sizeof(int), 1, f);
  fwrite(&w.scale, sizeof(double), 1, f);
  fwrite(&lb, sizeof(double), 1, f);
  fwrite(&primal, sizeof(double), 1, f);
  size_t zn = w.Z.size(), yn = w.Y.size();
  fwrite(&zn, sizeof(size_t), 1, f);
  fwrite(&yn, sizeof(size_t), 1, f);
  if (zn) fwrite(w.Z.data(), sizeof(double), zn, f);
  if (yn) fwrite(w.Y.data(), sizeof(double), yn, f);
  fwrite(&has_basis, sizeof(int), 1, f);
  if (has_basis) {
    fwrite(&w.K, sizeof(int), 1, f);
    fwrite(&w.kb, sizeof(int), 1, f);
    fwrite(&w.theta_top, sizeof(double), 1, f);
    fwrite(&w.lam_hi, sizeof(double), 1, f);
    fwrite(&w.eval0, sizeof(double), 1, f);
    size_t xn = w.Xs.size(), vn = w.vtop.size();
    fwrite(&xn, sizeof(size_t), 1, f);
    fwrite(&vn, sizeof(size_t), 1, f);
    if (xn) fwrite(w.Xs.data(), sizeof(float), xn, f);
    if (vn) fwrite(w.vtop.data(), sizeof(float), vn, f);
  }
  std::string ps = dnn_pool_encode(pool);
  size_t pn = ps.size();
  fwrite(&pn, sizeof(size_t), 1, f);
  if (pn) fwrite(ps.data(), 1, pn, f);
  fclose(f);
  return true;
}

static bool load_state(const std::string &path, DNNWarm &w, DNNPool &pool, double &lb, double &primal) {
  FILE *f = fopen(path.c_str(), "rb");
  if (!f) return false;
  size_t zn = 0, yn = 0, pn = 0;
  int has_basis = 0;
  if (fread(&w.m, sizeof(int), 1, f) != 1) { fclose(f); return false; }
  fread(&w.scale, sizeof(double), 1, f);
  fread(&lb, sizeof(double), 1, f);
  fread(&primal, sizeof(double), 1, f);
  fread(&zn, sizeof(size_t), 1, f);
  fread(&yn, sizeof(size_t), 1, f);
  w.Z.resize(zn); w.Y.resize(yn);
  if (zn) fread(w.Z.data(), sizeof(double), zn, f);
  if (yn) fread(w.Y.data(), sizeof(double), yn, f);
  fread(&has_basis, sizeof(int), 1, f);
  if (has_basis) {
    size_t xn = 0, vn = 0;
    fread(&w.K, sizeof(int), 1, f);
    fread(&w.kb, sizeof(int), 1, f);
    fread(&w.theta_top, sizeof(double), 1, f);
    fread(&w.lam_hi, sizeof(double), 1, f);
    fread(&w.eval0, sizeof(double), 1, f);
    fread(&xn, sizeof(size_t), 1, f);
    fread(&vn, sizeof(size_t), 1, f);
    w.Xs.resize(xn); w.vtop.resize(vn);
    if (xn) fread(w.Xs.data(), sizeof(float), xn, f);
    if (vn) fread(w.vtop.data(), sizeof(float), vn, f);
  }
  fread(&pn, sizeof(size_t), 1, f);
  std::string ps(pn, '\0');
  if (pn) fread(&ps[0], 1, pn, f);
  dnn_pool_decode(ps, pool);
  fclose(f);
  return true;
}

static double lb_at(const std::vector<std::pair<int, double>> &hist, int step) {
  double v = -HUGE_VAL;
  for (const auto &kv : hist) {
    if (kv.first <= step) v = kv.second;
    else break;
  }
  return v;
}

int main(int argc, char **argv) {
  std::string inst, regfile, save_first, load_first, save_parent, load_parent, child_spec, extrap_spec, giveup_spec;
  double ub = HUGE_VAL, wc_gap = 0.0, beta = 0.21;
  int first_iters = 4000, cp_iters = 1000, cheb = 3, cheb_adapt = 0;
  int refresh = 120, first_refresh = 120, warm_basis = 0;
  int cp_lazy = 0, fast_cut = 0, sweeps = 1, passes = 1, fix_lazy_extrap = 0;
  int threads = 1, verbose = 0, only_first = 0, find_children = 0;
  std::string bsched = "w=0.36,wc=2.88";
  std::string tag = "run";

  for (int i = 1; i < argc; i++) {
    std::string a = argv[i];
    auto next = [&]() -> std::string { return (i + 1 < argc) ? argv[++i] : ""; };
    if (a == "-inst") inst = next();
    else if (a == "-regions") regfile = next();
    else if (a == "-ub") ub = atof(next().c_str());
    else if (a == "-first_iters") first_iters = atoi(next().c_str());
    else if (a == "-cp_iters") cp_iters = atoi(next().c_str());
    else if (a == "-cheb") cheb = atoi(next().c_str());
    else if (a == "-cheb_adapt") cheb_adapt = atoi(next().c_str());
    else if (a == "-refresh") refresh = atoi(next().c_str());
    else if (a == "-first_refresh") first_refresh = atoi(next().c_str());
    else if (a == "-warm_basis") warm_basis = atoi(next().c_str());
    else if (a == "-cp_lazy") cp_lazy = atoi(next().c_str());
    else if (a == "-fast_cut") fast_cut = atoi(next().c_str());
    else if (a == "-sweeps") sweeps = atoi(next().c_str());
    else if (a == "-passes") passes = atoi(next().c_str());
    else if (a == "-extrap") extrap_spec = next();
    else if (a == "-fix_lazy_extrap") fix_lazy_extrap = atoi(next().c_str());
    else if (a == "-wc_gap") wc_gap = atof(next().c_str());
    else if (a == "-giveup") giveup_spec = next();
    else if (a == "-bsched") bsched = next();
    else if (a == "-beta") beta = atof(next().c_str());
    else if (a == "-threads") threads = atoi(next().c_str());
    else if (a == "-save_first") save_first = next();
    else if (a == "-load_first") load_first = next();
    else if (a == "-save_parent") save_parent = next();
    else if (a == "-load_parent") load_parent = next();
    else if (a == "-child") child_spec = next();
    else if (a == "-find_children") find_children = 1;
    else if (a == "-only_first") only_first = 1;
    else if (a == "-v") verbose = atoi(next().c_str());
    else if (a == "-tag") tag = next();
  }

  if (threads > 0) dnn_set_blas_threads(threads);

  QAP *q = readQAPLIB((char *)inst.c_str());
  const int n = q->A->m;
  const double cutoff = std::isfinite(ub) ? ub - 0.95 : HUGE_VAL;
  std::vector<std::vector<int>> regions;
  if (!regfile.empty()) regions = load_regions(regfile);

  DNNParams dp;
  dp.gamma1 = 1.0;
  dp.gamma = 1.0;
  dp.beta = beta;
  dp.tight_lam = 2;
  dp.refresh = first_refresh;
  dp.cheb_degree = cheb;
  dp.cheb_adapt = cheb_adapt;
  dp.beta_sched = bsched.c_str();
  dp.lazycert = 1;
  dp.cp_lazycert = cp_lazy;
  dp.cross = 2;
  dp.hopeless_after = 100;
  dp.hopeless_after_warm = 100;
  dp.max_iter = first_iters;
  dp.fix_lazy_extrap = fix_lazy_extrap;
  dp.verbose = verbose;

  if (find_children) {
    DNNWarm pw; DNNPool ppool; double plb = -HUGE_VAL, ppr = HUGE_VAL;
    if (!load_state(load_parent, pw, ppool, plb, ppr)) {
      fprintf(stderr, "need -load_parent for -find_children\n"); return 2;
    }
    // Inspect xbar = row 0 of pw.Y to find fractional assignments and evaluate first pooled DNN
    std::vector<std::tuple<double, int, int>> cands;
    for (int i = 0; i < n; i++)
      for (int j = 0; j < n; j++) {
        double x = pw.Y[1 + i * n + j];
        if (x > 0.08 && x < 0.92) cands.push_back({-fabs(x - 0.5), i, j});
      }
    std::sort(cands.begin(), cands.end(), [](auto &a, auto &b){ return std::get<0>(a) > std::get<0>(b); });
    printf("Testing top fractional children from parent lb=%.2f cutoff=%.2f (pool=%zu)\n", plb, cutoff, ppool.cuts.size());
    int tested = 0;
    for (size_t k = 0; k < cands.size() && tested < 12; k += std::max<size_t>(1, cands.size() / 12)) {
      int ci = std::get<1>(cands[k]), cj = std::get<2>(cands[k]);
      double xij = pw.Y[1 + ci * n + cj];
      QAPAssignment node(n); node.fix(ci, cj);
      QAP qr; reduceQAP(q, &qr, node);
      DNNWarm cw, csave;
      dnn_warm_child(pw, ci, cj, cw, 2);
      std::vector<int> fo, oo;
      for (int a = 0; a < n; a++) {
        if (node.p[a] == NONE) fo.push_back(a);
        if (node.pinv[a] == NONE) oo.push_back(a);
      }
      DNNCutParams pc; pc.side = 0; pc.pool_in = &ppool; pc.other_orig = &oo;
      DNNParams cdp = dp; cdp.warm_primal = 1; cdp.cheb_degree = 3; cdp.cheb_adapt = 0; cdp.refresh = 120;
      int kept = 0, dropped = 0;
      DNNResult r = dnn_pool_bound(qr.A, qr.B, qr.C, qr.shift, cutoff, cdp, fo, n, pc, &cw, &csave, &kept, &dropped);
      double gap = cutoff - r.lb;
      printf("CAND %d:%d xbar=%.3f first_lb=%.1f gap=%.1f (%.3f%%) status=%s iters=%d cpu=%.2f kept=%d\n",
             ci, cj, xij, r.lb, gap, 100.0 * gap / ub, dnn_status_name(r.status), r.iterations, r.cpu, kept);
      fflush(stdout);
      tested++;
    }
    return 0;
  }

  QAPAssignment node(n);
  int ci = -1, cj = -1;
  if (!child_spec.empty()) {
    sscanf(child_spec.c_str(), "%d:%d", &ci, &cj);
    node.fix(ci, cj);
  }
  QAP qr;
  reduceQAP(q, &qr, node);
  std::vector<int> fo, oo;
  for (int a = 0; a < n; a++) {
    if (node.p[a] == NONE) fo.push_back(a);
    if (node.pinv[a] == NONE) oo.push_back(a);
  }

  DNNWarm warm;
  DNNPool pool_in, pool_out;
  double first_lb = -HUGE_VAL, first_primal = HUGE_VAL;
  double first_cpu = 0, first_wall = 0;
  int first_it = 0;

  if (!load_first.empty()) {
    if (!load_state(load_first, warm, pool_in, first_lb, first_primal)) {
      fprintf(stderr, "failed to load %s\n", load_first.c_str()); return 2;
    }
  } else if (!child_spec.empty() && !load_parent.empty()) {
    DNNWarm pw; DNNPool ppool; double plb = 0, ppr = 0;
    if (!load_state(load_parent, pw, ppool, plb, ppr)) {
      fprintf(stderr, "failed to load parent %s\n", load_parent.c_str()); return 2;
    }
    DNNWarm cw;
    dnn_warm_child(pw, ci, cj, cw, 2);
    DNNCutParams pc; pc.side = 0; pc.pool_in = &ppool; pc.pool_out = &pool_in; pc.other_orig = &oo;
    DNNParams cdp = dp;
    cdp.warm_primal = 1;
    cdp.save_basis = 1;
    double w0 = wall_sec(), c0 = proc_cpu_sec();
    int kept = 0, dropped = 0;
    DNNResult r = dnn_pool_bound(qr.A, qr.B, qr.C, qr.shift, cutoff, cdp, fo, n, pc, &cw, &warm, &kept, &dropped);
    first_wall = wall_sec() - w0; first_cpu = proc_cpu_sec() - c0;
    first_lb = r.lb; first_primal = r.primal; first_it = r.iterations;
    printf("FIRST tag=%s child=%d:%d m=%d lb=%.2f gap=%.2f status=%s iters=%d cpu=%.3f wall=%.3f rss=%.1fMiB kept=%d\n",
           tag.c_str(), ci, cj, qr.A->m, r.lb, cutoff - r.lb, dnn_status_name(r.status),
           r.iterations, first_cpu, first_wall, peak_rss_mib(), kept);
    if (!save_first.empty()) save_state(save_first, warm, pool_in, first_lb, first_primal);
    if (only_first || r.status == DNN_FATHOMED) return 0;
  } else {
    DNNParams fdp = dp;
    fdp.save_basis = 1;
    double w0 = wall_sec(), c0 = proc_cpu_sec();
    DNNResult r = dnn_bound(qr.A, qr.B, qr.C, qr.shift, cutoff, fdp, NULL, &warm);
    first_wall = wall_sec() - w0; first_cpu = proc_cpu_sec() - c0;
    first_lb = r.lb; first_primal = r.primal; first_it = r.iterations;
    printf("FIRST tag=%s m=%d lb=%.2f primal=%.2f status=%s iters=%d cpu=%.3f wall=%.3f rss=%.1fMiB ref=%d ref_s=%.3f sub_s=%.3f sgemm=%lld\n",
           tag.c_str(), qr.A->m, r.lb, r.primal, dnn_status_name(r.status), r.iterations,
           first_cpu, first_wall, peak_rss_mib(), r.n_refresh, r.prof[5], r.prof[6], r.sgemm_calls);
    if (!save_first.empty()) save_state(save_first, warm, pool_in, first_lb, first_primal);
    if (only_first || r.status == DNN_FATHOMED) return 0;
  }

  DNNCutParams cp;
  cp.side = 0;
  cp.regions = regions;
  if (regions.empty()) cp.prefix = true;
  cp.warm_primal = 1;
  cp.kcuts = 1000;
  cp.cp_every = 100;
  cp.cp_k = 1000;
  cp.cp_iters = cp_iters;
  cp.cp_sweeps = sweeps;
  cp.cp_passes = passes;
  cp.cp_wc_gap = wc_gap;
  cp.fast_cut = fast_cut;
  cp.warm_basis = warm_basis;
  cp.trace_hist = true;
  cp.other_orig = &oo;
  if (!pool_in.cuts.empty()) cp.pool_in = &pool_in;
  if (!save_parent.empty()) cp.pool_out = &pool_out;
  if (!extrap_spec.empty()) {
    int e = 0, g = 30, m_ = 2; double gm = 1.0;
    sscanf(extrap_spec.c_str(), "%d:%lf:%d:%d", &e, &gm, &g, &m_);
    cp.cp_extrap = e; cp.cp_extrap_gamma = gm; cp.cp_extrap_guard = g; cp.cp_extrap_mode = m_;
  }
  if (!giveup_spec.empty()) {
    int T = 0; double G = 0;
    sscanf(giveup_spec.c_str(), "%d:%lf", &T, &G);
    cp.giveup.push_back({T, G});
  }

  DNNParams cpar = dp;
  cpar.refresh = refresh;
  cpar.cheb_degree = cheb;
  cpar.cheb_adapt = cheb_adapt;
  cpar.cp_lazycert = cp_lazy;
  cpar.fix_lazy_extrap = fix_lazy_extrap;

  double w0 = wall_sec(), c0 = proc_cpu_sec();
  DNNCutResult cr = dnn_cut_cp(qr.A, qr.B, qr.C, qr.shift, cutoff, cpar, fo, n, cp, &warm, first_lb, first_primal);
  double cp_wall = wall_sec() - w0, cp_cpu = proc_cpu_sec() - c0;

  if (!save_parent.empty()) save_state(save_parent, warm, pool_out, cr.best_lb, first_primal);

  double lb100 = lb_at(cr.cert_hist, 100);
  double lb250 = lb_at(cr.cert_hist, 250);
  double lb500 = lb_at(cr.cert_hist, 500);
  double lb750 = lb_at(cr.cert_hist, 750);
  double lb1000 = lb_at(cr.cert_hist, 1000);
  double gain = cr.best_lb - first_lb;
  printf("CP tag=%s m=%d first=%.1f lb100=%.1f lb250=%.1f lb500=%.1f lb750=%.1f lb1000=%.1f best=%.1f gain=%.1f status=%s iters=%d cpu=%.3f wall=%.3f ms_it=%.2f gain_per_s=%.1f rss=%.1fMiB | ref=%d fail=%d grow=%d sgemm=%lld deg=%.2f | fwd=%.3f eig=%.3f (ref=%.3f[trd=%.3f,dc=%.3f,orm=%.3f] sub=%.3f formR=%.3f) exp=%.3f yz=%.3f (cp=%.3f[p=%.3f,h=%.3f,sep=%.3f]) cert=%.3f (dense=%.3f)\n",
         tag.c_str(), qr.A->m, first_lb, lb100, lb250, lb500, lb750, lb1000, cr.best_lb, gain,
         dnn_status_name(cr.status), cr.iterations, cp_cpu, cp_wall,
         cr.iterations > 0 ? 1e3 * cp_cpu / cr.iterations : 0.0,
         cp_cpu > 0 ? gain / cp_cpu : 0.0, peak_rss_mib(),
         cr.n_refresh, cr.ref_fail, cr.n_grow, cr.sgemm_calls,
         cr.n_sub > 0 ? cr.sum_deg / cr.n_sub : 0.0,
         cr.prof[0], cr.prof[1], cr.prof[5], cr.rsp[0], cr.rsp[1], cr.rsp[2],
         cr.prof[6], cr.prof[7], cr.prof[2], cr.prof[3], cr.cp_cpu,
         cr.t_p, cr.t_h, cr.t_sep, cr.prof[4], cr.t_dense);
  return 0;
}
