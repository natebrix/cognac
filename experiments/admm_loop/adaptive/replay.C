#include "nodes.h"
#include "study.h"
#include <ctime>
#include <iterator>

Study study;

int main(int argc, char **argv) {
  // instance, fixes, snapshot, degree policy, CP budget, original line, RC visit budget
  if (argc != 8) return 2;
  dnn_set_blas_threads(1);
  settings_load();
  Case c(argv[1]);
  QAPAssignment node(c.n);
  c.fix(node, argv[2]);
  QAP r;
  c.reduce(node, r);
  DNNWarm w;
  double first, primal;
  std::ifstream file(argv[3], std::ios::binary);
  file.read((char *)&w.m, sizeof(int));
  file.read((char *)&first, sizeof(double));
  file.read((char *)&primal, sizeof(double));
  file.read((char *)&w.scale, sizeof(double));
  require(file.good() && w.m == (int)c.rows.size() && first <= c.cutoff, "bad snapshot header");
  size_t n1 = w.m*w.m + 1;
  w.Y.resize(n1*n1); w.Z.resize(n1*n1);
  file.read((char *)w.Y.data(), n1*n1*sizeof(double));
  file.read((char *)w.Z.data(), n1*n1*sizeof(double));
  DNNPool pool, out;
  std::string encoded((std::istreambuf_iterator<char>(file)), {});
  require(file.good() && dnn_pool_decode(encoded, pool) && !pool.cuts.empty(), "bad snapshot pool");
  study.mode = atoi(argv[4]);
  require(study.mode == 2 || study.mode == 3 || study.mode == 23 || study.mode == 32, "bad degree");
  study.degree = study.mode < 10 ? study.mode : study.mode/10;
  study.start = first;
  c.cp.cp_iters = atoi(argv[5]);
  require(c.cp.cp_iters >= 10, "bad CP budget");
  study.trace.reserve(c.cp.cp_iters);
  c.cp.pool_in = &pool;
  c.cp.pool_out = &out;
  RCCertificate cert;
  c.p.rc_out = &cert;
  c.p.warm_primal = 1;
  auto phase = dnn_cut_cp(r.A, r.B, r.C, r.shift, c.cutoff, c.p, c.rows, c.n, c.cp, &w, first, primal);
  require(phase.status != DNN_ERROR && phase.iterations > 0, "CP failed");
  for (auto &s : study.trace)
    printf("point %d %d %.17g %.17g %.6f\n", s.it, s.degree, s.certified, s.proxy, s.elapsed);
  fflush(stdout);
  double improved = phase.best_lb;
  const bool col = argv[6][0] == 'c';
  require(col || argv[6][0] == 'r', "line must start with r or c");
  const int index = atoi(argv[6]+1), budget = atoi(argv[7]);
  int left = -1;
  long long visits = 0;
  std::string mask;
  clock_t t = clock();
  if (improved <= c.cutoff && budget > 0) {
    RCBound rc;
    require(rc.init(cert, r.A, r.B, r.C, r.shift, c.cutoff), "missing RC certificate");
    improved = rc.improve(improved, budget);
    visits = rc.nodes;
    if (improved <= c.cutoff) {
      const auto &line = col ? c.cols : c.rows;
      int local = std::find(line.begin(), line.end(), index) - line.begin();
      require(local < w.m, "line is fixed");
      left = 0;
      for (int j = 0; j < w.m; j++) {
        bool open = !rc.exclude(col ? j : local, col ? local : j, 20000);
        mask.push_back(open ? '1' : '0');
        left += open;
      }
    } else left = 0;
  } else if (improved > c.cutoff) left = 0;
  double rc_cpu = double(clock() - t) / CLOCKS_PER_SEC;
  printf("result m=%d policy=%d switch=%d first=%.17g cutoff=%.17g it=%d status=%s cp=%.17g "
         "seconds=%.6f active=%d post=%.17g visits=%lld rc_seconds=%.6f line=%s left=%d mask=%s\n",
         w.m, study.mode, study.switched, first, c.cutoff, phase.iterations, dnn_status_name(phase.status),
         phase.best_lb, phase.cpu, phase.active, improved, visits, rc_cpu, argv[6], left, mask.c_str());
}
