// Fixed work at one root. Keep the solver's certificate, cut, and warm-state paths.
#include "dnn.h"
#include "dnncut.h"
#include "rcbound.h"
#include "qap.h"
#include "assign.h"
#include "settings.h"
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <memory>
#include <numeric>
#include <sstream>
#include <string>
#include <vector>

static uint64_t hash_bytes(const void *data, size_t n) {
  const unsigned char *b = static_cast<const unsigned char *>(data);
  uint64_t h = 14695981039346656037ULL;
  for (size_t i = 0; i < n; ++i) h = (h ^ b[i]) * 1099511628211ULL;
  return h;
}
template<class T> static unsigned long long digest(const T &v) {
  return hash_bytes(v.data(), v.size() * sizeof(v[0]));
}

int main(int argc, char **argv) {
  if (argc != 9 && argc != 10) {
    fprintf(stderr, "usage: probe instance first cp cutoff grid-or-region-file side sweeps separation-period [cut-degree]\n");
    return 2;
  }
  dnn_set_blas_threads(1);
  settings_load();
  std::unique_ptr<QAP> q(readQAPLIB(argv[1]));
  if (!q) return 2;
  symmetrize_QAP(q.get());
  int m = q->A->m;
  QAPAssignment root(m);
  QAP r;
  reduceQAP(q.get(), &r, root);
  const double cutoff = atof(argv[4]);
  DNNParams p;
  p.max_iter = atoi(argv[2]); p.tol = 0; p.hopeless_after = 0;
  p.gamma1 = p.gamma = 1.0; p.beta = 0.21;
  p.cheb_degree = m == 30 ? 2 : 3;
  p.tight_lam = m == 30 ? 1 : 2;
  p.refresh = m == 30 ? 200 : 120;
  p.cross = 2; p.cross_first = m == 30 ? 8 : 0;
  p.lazycert = 1; p.cp_lazycert = m == 30;
  p.beta_sched = m == 30 ? "w=0.36,wc=2.4" : "w=0.36,wc=2.88";
  DNNCutParams cp;
  cp.side = atoi(argv[6]); cp.cp_iters = atoi(argv[3]); cp.cp_sweeps = atoi(argv[7]);
  cp.cp_every = atoi(argv[8]); cp.stall_rounds = 0; cp.warm_primal = 1;
  if (p.max_iter < 1 || cp.cp_iters < 1 || cp.cp_every < 1 || cp.cp_sweeps < 1) return 2;
  if (sscanf(argv[5], "%d:%d", &cp.grid_rows, &cp.grid_cols) != 2) {
    std::ifstream regions(argv[5]);
    if (!regions) return 2;
    std::string line;
    while (getline(regions, line)) {
      std::istringstream row(line);
      std::vector<int> region;
      int i;
      while (row >> i) region.push_back(i);
      if (!region.empty()) cp.regions.push_back(region);
    }
  }
  std::vector<int> ids(m);
  std::iota(ids.begin(), ids.end(), 0);
  DNNWarm w;
  DNNPool pool;
  RCCertificate cert;
  cp.pool_out = &pool; cp.other_orig = &ids;
  auto a = dnn_bound(r.A, r.B, r.C, r.shift, cutoff, p, nullptr, &w);
  printf("plain it=%d lb=%.17g primal=%.17g Y=%016llx Z=%016llx cpu=%.6f\n",
         a.iterations, a.lb, a.primal, digest(w.Y), digest(w.Z), a.cpu);
  fflush(stdout);
  if (a.iterations != p.max_iter || a.status != DNN_ITER_LIMIT) return 1;
  p.rc_out = &cert;
  if (argc == 10) p.cheb_degree = atoi(argv[9]);
  auto b = dnn_cut_cp(r.A, r.B, r.C, r.shift, cutoff, p, ids, m, cp, &w, a.lb, a.primal);
  printf("cut it=%d lb=%.17g Y=%016llx Z=%016llx rounds=%d active=%d pool=%016llx "
         "offset=%lld rc=%016llx rc_cpu=%.6f cpu=%.6f\n", b.iterations, b.best_lb, digest(w.Y),
         digest(w.Z), b.rounds, b.active, digest(dnn_pool_encode(pool)),
         cert.offset, digest(cert.matrix), cert.cpu, b.cpu);
  return b.iterations != cp.cp_iters || b.status != DNN_ITER_LIMIT || cert.matrix.empty();
}
