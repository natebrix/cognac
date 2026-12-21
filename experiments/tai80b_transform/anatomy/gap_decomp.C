// Task 3: Exact Inter-Cluster vs Intra-Cluster Gap Decomposition on DNN / CP-ADMM Y
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "dnn.h"
#include "dnncut.h"
#include "qap.h"

static std::vector<std::vector<int>> parse_clusters(const std::string &spec, int n) {
  std::vector<std::vector<int>> clusters;
  std::stringstream ss(spec);
  std::string part;
  while (std::getline(ss, part, ';')) {
    if (part.empty()) continue;
    std::vector<int> cl;
    std::stringstream ps(part);
    std::string tok;
    while (std::getline(ps, tok, ',')) {
      auto dash = tok.find('-');
      if (dash != std::string::npos) {
        int a = std::stoi(tok.substr(0, dash));
        int b = std::stoi(tok.substr(dash + 1));
        for (int x = a; x <= b; x++) cl.push_back(x);
      } else {
        cl.push_back(std::stoi(tok));
      }
    }
    clusters.push_back(cl);
  }
  std::vector<int> seen(n, 0);
  for (auto &cl : clusters)
    for (int x : cl) seen[x]++;
  for (int i = 0; i < n; i++) {
    if (seen[i] != 1) {
      std::fprintf(stderr, "Cluster spec invalid at index %d (seen=%d)\n", i, seen[i]);
      std::exit(1);
    }
  }
  return clusters;
}

static std::vector<std::vector<int>> load_regions(const std::string &path) {
  std::vector<std::vector<int>> regs;
  std::ifstream in(path);
  std::string line;
  while (std::getline(in, line)) {
    auto hash = line.find('#');
    if (hash != std::string::npos) line = line.substr(0, hash);
    std::stringstream ss(line);
    std::vector<int> r;
    int x;
    while (ss >> x) r.push_back(x);
    if (!r.empty()) regs.push_back(r);
  }
  return regs;
}

struct Decomp {
  double inter_mean = 0;
  double inter_var = 0;
  double intra_mean = 0;
  double intra_var = 0;
  double total() const { return inter_mean + inter_var + intra_mean + intra_var; }
  double inter() const { return inter_mean + inter_var; }
  double intra() const { return intra_mean + intra_var; }
  double coarse() const { return inter_mean + intra_mean; }
  double fine() const { return inter_var + intra_var; }
};

struct AParts {
  int n, K;
  std::vector<int> cl_of;
  std::vector<std::vector<int>> clusters;
  std::vector<std::vector<double>> inter_mean, inter_var, intra_mean, intra_var;

  void build(const MAT *A, const std::vector<std::vector<int>> &cls) {
    n = A->m;
    clusters = cls;
    K = (int)cls.size();
    cl_of.assign(n, -1);
    for (int c = 0; c < K; c++)
      for (int u : cls[c]) cl_of[u] = c;

    std::vector<std::vector<double>> Dmean(K, std::vector<double>(K, 0.0));
    for (int a = 0; a < K; a++) {
      for (int b = 0; b < K; b++) {
        double s = 0;
        int cnt = 0;
        for (int i : cls[a])
          for (int k : cls[b]) {
            if (i == k) continue;
            s += A->me[i][k];
            cnt++;
          }
        Dmean[a][b] = cnt > 0 ? s / cnt : 0.0;
      }
    }
    inter_mean.assign(n, std::vector<double>(n, 0.0));
    inter_var.assign(n, std::vector<double>(n, 0.0));
    intra_mean.assign(n, std::vector<double>(n, 0.0));
    intra_var.assign(n, std::vector<double>(n, 0.0));
    for (int i = 0; i < n; i++) {
      for (int k = 0; k < n; k++) {
        if (i == k) continue;
        int a = cl_of[i], b = cl_of[k];
        if (a != b) {
          inter_mean[i][k] = Dmean[a][b];
          inter_var[i][k] = A->me[i][k] - Dmean[a][b];
        } else {
          intra_mean[i][k] = Dmean[a][a];
          intra_var[i][k] = A->me[i][k] - Dmean[a][a];
        }
      }
    }
  }
};

static Decomp eval_perm(const AParts &ap, const MAT *B, const std::vector<int> &p) {
  Decomp d;
  int n = ap.n;
  for (int i = 0; i < n; i++) {
    for (int k = 0; k < n; k++) {
      double b = B->me[p[i]][p[k]];
      d.inter_mean += ap.inter_mean[i][k] * b;
      d.inter_var += ap.inter_var[i][k] * b;
      d.intra_mean += ap.intra_mean[i][k] * b;
      d.intra_var += ap.intra_var[i][k] * b;
    }
  }
  return d;
}

static Decomp eval_Y(const AParts &ap, const MAT *B, const std::vector<double> &Y) {
  Decomp d;
  int n = ap.n;
  size_t n1 = (size_t)n * n + 1;
  for (int i = 0; i < n; i++) {
    for (int j = 0; j < n; j++) {
      const double *yrow = Y.data() + (size_t)(1 + i * n + j) * n1;
      for (int k = 0; k < n; k++) {
        double aim = ap.inter_mean[i][k];
        double aiv = ap.inter_var[i][k];
        double inm = ap.intra_mean[i][k];
        double inv = ap.intra_var[i][k];
        if (aim == 0 && aiv == 0 && inm == 0 && inv == 0) continue;
        const double *brow = B->me[j];
        const double *yp = yrow + 1 + k * n;
        double s = 0.0;
        for (int l = 0; l < n; l++) s += brow[l] * yp[l];
        d.inter_mean += aim * s;
        d.inter_var += aiv * s;
        d.intra_mean += inm * s;
        d.intra_var += inv * s;
      }
    }
  }
  return d;
}

static void analyze_marginals(const char *tag, const AParts &ap, const std::vector<double> &Y,
                              const std::vector<int> &sln_p) {
  int n = ap.n, K = ap.K;
  // sln cluster of each facility
  std::vector<int> sln_cl(n, -1);
  for (int i = 0; i < n; i++) sln_cl[sln_p[i]] = ap.cl_of[i];

  // x[i][j] = Y[0, 1 + i*n + j]
  // z[a][j] = sum_{i in C_a} x[i][j]
  double H_tot_sum = 0, H_cl_sum = 0, H_in_sum = 0;
  double max_z_sum = 0, sln_z_sum = 0;
  int n_gt90 = 0, n_gt50 = 0, n_top_matches_sln = 0;
  std::vector<double> cl_H(K, 0.0), cl_maxz(K, 0.0), cl_slnz(K, 0.0);
  std::vector<int> cl_cnt(K, 0);

  for (int j = 0; j < n; j++) {
    std::vector<double> z(K, 0.0);
    double ht = 0.0;
    for (int i = 0; i < n; i++) {
      double x = std::max(0.0, Y[1 + i * n + j]);
      z[ap.cl_of[i]] += x;
      if (x > 1e-12) ht -= x * std::log(x);
    }
    double hc = 0.0, mz = 0.0;
    int best_a = 0;
    for (int a = 0; a < K; a++) {
      if (z[a] > 1e-12) hc -= z[a] * std::log(z[a]);
      if (z[a] > mz) { mz = z[a]; best_a = a; }
    }
    H_tot_sum += ht;
    H_cl_sum += hc;
    H_in_sum += (ht - hc);
    max_z_sum += mz;
    sln_z_sum += z[sln_cl[j]];
    if (mz >= 0.90) n_gt90++;
    if (mz >= 0.50) n_gt50++;
    if (best_a == sln_cl[j]) n_top_matches_sln++;
    cl_H[sln_cl[j]] += hc;
    cl_maxz[sln_cl[j]] += mz;
    cl_slnz[sln_cl[j]] += z[sln_cl[j]];
    cl_cnt[sln_cl[j]]++;
  }
  double max_H_cl = std::log((double)K);
  std::printf("  [%s marginals] mean H_tot=%.3f | H_cluster=%.3f (%.1f%% of ln K=%.2f, eff_K=%.2f) | H_intra=%.3f\n",
              tag, H_tot_sum / n, H_cl_sum / n, 100.0 * (H_cl_sum / n) / max_H_cl, max_H_cl,
              std::exp(H_cl_sum / n), H_in_sum / n);
  std::printf("    max_a z_{a,j} mean=%.3f (>=0.90: %d/%d, >=0.50: %d/%d) | sln-cluster mass mean=%.3f | argmax==sln: %d/%d\n",
              max_z_sum / n, n_gt90, n, n_gt50, n, sln_z_sum / n, n_top_matches_sln, n);
  for (int a = 0; a < K; a++) {
    std::printf("    sln C%d (sz=%2d): mean H_cl=%.3f, mean max_z=%.3f, mean z_sln=%.3f\n",
                a, cl_cnt[a], cl_H[a] / cl_cnt[a], cl_maxz[a] / cl_cnt[a], cl_slnz[a] / cl_cnt[a]);
  }
}

static void print_decomp(const char *label, const Decomp &d, const Decomp &opt_d) {
  double tot = d.total();
  double gap = opt_d.total() - tot;
  std::printf("  %-14s total=%13.1f (gap=%10.1f) | inter_mean=%13.1f (%+9.1f, %5.1f%%) "
              "| inter_var=%11.1f (%+9.1f, %5.1f%%) | intra_mean=%11.1f (%+9.1f, %5.1f%%) "
              "| intra_var=%10.1f (%+9.1f, %5.1f%%)\n",
              label, tot, gap,
              d.inter_mean, opt_d.inter_mean - d.inter_mean,
              gap > 1.0 ? 100.0 * (opt_d.inter_mean - d.inter_mean) / gap : 0.0,
              d.inter_var, opt_d.inter_var - d.inter_var,
              gap > 1.0 ? 100.0 * (opt_d.inter_var - d.inter_var) / gap : 0.0,
              d.intra_mean, opt_d.intra_mean - d.intra_mean,
              gap > 1.0 ? 100.0 * (opt_d.intra_mean - d.intra_mean) / gap : 0.0,
              d.intra_var, opt_d.intra_var - d.intra_var,
              gap > 1.0 ? 100.0 * (opt_d.intra_var - d.intra_var) / gap : 0.0);
  if (gap > 1.0) {
    double c_gap = opt_d.coarse() - d.coarse();
    double f_gap = opt_d.fine() - d.fine();
    double inter_gap = opt_d.inter() - d.inter();
    double intra_gap = opt_d.intra() - d.intra();
    std::printf("    SUMMARY GAP: COARSE(inter_mean+intra_mean)=%+10.1f (%5.1f%%) vs FINE(inter_var+intra_var)=%+10.1f (%5.1f%%)\n",
                c_gap, 100.0 * c_gap / gap, f_gap, 100.0 * f_gap / gap);
    std::printf("                 INTER(all)=%+10.1f (%5.1f%%) vs INTRA(all)=%+10.1f (%5.1f%%)\n",
                inter_gap, 100.0 * inter_gap / gap, intra_gap, 100.0 * intra_gap / gap);
  }
}

int main(int argc, char **argv) {
  if (argc < 6) {
    std::fprintf(stderr, "Usage: %s <dat> <sln> <regions|-> <cp_iters|-1> <clusters_spec>\n", argv[0]);
    return 1;
  }
  dnn_set_blas_threads(1);
  QAP *qap = readQAPLIB(argv[1]);
  symmetrize_QAP(qap);
  int n = qap->A->m;

  std::ifstream sin(argv[2]);
  int n2;
  long long opt_val;
  sin >> n2 >> opt_val;
  std::vector<int> p(n);
  for (int i = 0; i < n; i++) { int x; sin >> x; p[i] = x - 1; }

  auto clusters = parse_clusters(argv[5], n);
  AParts ap;
  ap.build(qap->A, clusters);

  Decomp opt_d = eval_perm(ap, qap->B, p);
  std::printf("=== %s (n=%d, K=%d, opt=%lld, check=%.1f) ===\n", argv[1], n, ap.K, opt_val, opt_d.total());
  std::printf("  OPT breakdown: total=%13.1f | inter=%13.1f (%5.1f%%) [mean=%13.1f (%5.1f%%), var=%+11.1f (%+5.1f%%)] "
              "| intra=%11.1f (%5.1f%%) [mean=%11.1f (%5.1f%%), var=%+10.1f (%+5.1f%%)]\n",
              opt_d.total(),
              opt_d.inter(), 100.0 * opt_d.inter() / opt_d.total(),
              opt_d.inter_mean, 100.0 * opt_d.inter_mean / opt_d.total(),
              opt_d.inter_var, 100.0 * opt_d.inter_var / opt_d.total(),
              opt_d.intra(), 100.0 * opt_d.intra() / opt_d.total(),
              opt_d.intra_mean, 100.0 * opt_d.intra_mean / opt_d.total(),
              opt_d.intra_var, 100.0 * opt_d.intra_var / opt_d.total());

  int cp_iters = std::atoi(argv[4]);
  if (cp_iters < 0) return 0;

  DNNParams dp;
  dp.gamma1 = 1.0;
  dp.gamma = 1.0;
  dp.cheb_degree = 3;
  dp.tight_lam = 2;
  dp.beta = 0.21;
  dp.refresh = 120;
  dp.beta_sched = "w=0.36,wc=2.88";
  dp.cross = 2;
  dp.lazycert = 1;
  dp.hopeless_after = 0;
  dp.max_iter = 300;
  dp.stall_window = 0;

  double cutoff = (double)opt_val + 0.05;
  DNNWarm warm;
  DNNResult r1 = dnn_bound(qap->A, qap->B, qap->C, qap->shift, cutoff, dp, nullptr, &warm);
  std::printf("\n  [Uncut DNN] iters=%d cpu=%.2fs lb=%.1f (gap=%.1f) primal=%.1f (duality=%.1f)\n",
              r1.iterations, r1.cpu, r1.lb, (double)opt_val - r1.lb, r1.primal, r1.primal - r1.lb);
  Decomp d_uncut = eval_Y(ap, qap->B, warm.Y);
  std::printf("  (verify <L,Y>=%.1f vs primal=%.1f, diff=%.3f)\n", d_uncut.total(), r1.primal, d_uncut.total() - r1.primal);
  print_decomp("Uncut Y", d_uncut, opt_d);
  analyze_marginals("Uncut Y", ap, warm.Y, p);

  if (cp_iters > 0 && std::string(argv[3]) != "-") {
    DNNCutParams cp;
    cp.warm_primal = 1;
    cp.side = 0;
    cp.regions = load_regions(argv[3]);
    cp.cp_every = 100;
    cp.cp_k = 1000;
    cp.cp_iters = cp_iters;
    cp.rounds = 12;
    cp.iters = 200;
    cp.freeze_iters = 0;
    cp.stall_rounds = 0;

    std::vector<int> free_orig(n);
    for (int i = 0; i < n; i++) free_orig[i] = i;
    DNNCutResult r2 = dnn_cut_cp(qap->A, qap->B, qap->C, qap->shift, cutoff, dp,
                                 free_orig, n, cp, &warm, r1.lb, r1.primal);
    Decomp d_cp = eval_Y(ap, qap->B, warm.Y);
    std::printf("\n  [CP-ADMM %d iters] actual_iters=%d cpu=%.2fs active=%d lb=%.1f (lb_gap=%.1f) primal=<L,Y>=%.1f (primal_gap=%.1f, cert_gap=%.1f)\n",
                cp_iters, r2.iterations, r2.cpu, r2.active, r2.best_lb, (double)opt_val - r2.best_lb,
                d_cp.total(), (double)opt_val - d_cp.total(), d_cp.total() - r2.best_lb);
    print_decomp("CP-ADMM Y", d_cp, opt_d);
    analyze_marginals("CP-ADMM Y", ap, warm.Y, p);
  }
  return 0;
}
