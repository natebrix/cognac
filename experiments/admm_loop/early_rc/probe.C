// Identical frozen starts, fixed degree three, with and without live probes.
#include "nodes.h"
#include <cstring>
#include <ctime>
#include <iterator>

struct Run {
  DNNWarm w;
  DNNPool out;
  DNNCutResult phase;
  RCCertificate cert;
  double post, exit_cpu = 0;
  long long visits = 0;
  int hit = 0;
};

static bool identical(const std::vector<double> &a, const std::vector<double> &b) {
  return a.size() == b.size() && !memcmp(a.data(), b.data(), a.size()*sizeof(double));
}

static void check_miss(const Run &a, const Run &b) {
  const auto &x = a.phase, &y = b.phase;
  require(x.iterations == y.iterations && x.rounds == y.rounds && x.status == y.status &&
          x.active == y.active && x.stalled == y.stalled && x.gaveup == y.gaveup &&
          x.best_lb == y.best_lb && x.hist == y.hist, "CP result changed on miss");
  require(a.w.scale == b.w.scale && identical(a.w.Y, b.w.Y) && identical(a.w.Z, b.w.Z),
          "warm state changed on miss");
  require(a.out.cuts.empty() == b.out.cuts.empty() &&
          (a.out.cuts.empty() || dnn_pool_encode(a.out) == dnn_pool_encode(b.out)),
          "exported pool changed on miss");
  require(a.cert.m == b.cert.m && a.cert.offset == b.cert.offset && a.cert.poly == b.cert.poly &&
          a.cert.matrix == b.cert.matrix && a.post == b.post && a.visits == b.visits,
          "exit certificate or RC search changed on miss");
}

int main(int argc, char **argv) {
  // instance, fixes, snapshot, CP cap, probe cap, run probe first (0/1)
  if (argc != 7) return 2;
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
  DNNPool pool;
  std::string encoded((std::istreambuf_iterator<char>(file)), {});
  require(file.good() && dnn_pool_decode(encoded, pool) && !pool.cuts.empty(), "bad snapshot pool");
  c.cp.cp_iters = atoi(argv[4]);
  c.cp.pool_in = &pool;
  const int cap = atoi(argv[5]), first_arm = atoi(argv[6]);
  require(c.cp.cp_iters > 50 && cap > 0 && (first_arm == 0 || first_arm == 1), "bad limits");
  Run runs[2];
  for (int arm : {first_arm, 1-first_arm}) {
    auto &v = runs[arm];
    v.w = w;
    c.cp.pool_out = &v.out;
    c.p.rc_out = &v.cert;
    c.p.rc_probe_nodes = arm ? cap : 0;
    v.phase = dnn_cut_cp(r.A, r.B, r.C, r.shift, c.cutoff, c.p, c.rows, c.n, c.cp, &v.w, first, primal);
    const auto &p = v.phase;
    require(p.status != DNN_ERROR && p.iterations > 0, "CP failed");
    for (const auto &a : p.probes) if (a.iteration) {
      require(arm && a.ready && a.visits <= cap, "unexpected or invalid probe");
      if (a.proved) v.hit = a.iteration;
      printf("probe it=%d best=%.17g gl=%.17g visits=%lld cpu=%.6f proved=%d\n",
             a.iteration, a.best, a.gl, a.visits, a.cpu, (int)a.proved);
    }
    v.post = p.best_lb;
    if (v.hit) {
      require(p.status == DNN_FATHOMED && p.iterations == v.hit && p.best_lb == floor(c.cutoff)+1 &&
              v.cert.matrix.empty() && v.out.cuts.empty(), "bad early close");
    } else if (p.best_lb <= c.cutoff) {
      const clock_t t = clock();
      RCBound rc;
      require(rc.init(v.cert, r.A, r.B, r.C, r.shift, c.cutoff), "missing exit RC");
      v.post = rc.improve(v.post, 5000000);
      v.visits = rc.nodes;
      v.exit_cpu = double(clock()-t)/CLOCKS_PER_SEC;
    }
    printf("arm id=%d first=%.17g it=%d cp=%.17g cpu=%.6f post=%.17g exit_visits=%lld exit_cpu=%.6f hit=%d\n",
           arm, first, p.iterations, p.best_lb, p.cpu, v.post, v.visits, v.exit_cpu, v.hit);
    fflush(stdout);
  }
  if (!runs[1].hit) check_miss(runs[0], runs[1]);
}
