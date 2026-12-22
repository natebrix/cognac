// Replay adaptive-study warm snapshots at the same CP exit with both RC scales.
// Native files from the local capture only. Usage: instance, fixes, snapshot, iterations.
#include "nodes.h"
#include <iterator>

int main(int argc, char **argv) {
  if (argc != 5) return 2;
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
  RCCertificate cert[2];
  DNNWarm state[2] = {w, w};
  for (int i : {0, 1}) {
    c.p.rc_auto_scale = i != 0;
    c.p.rc_out = &cert[i];
    auto phase = dnn_cut_cp(r.A, r.B, r.C, r.shift, c.cutoff, c.p, c.rows, c.n, c.cp, &state[i], first, primal);
    require(phase.iterations == c.cp.cp_iters, "CP stopped early");
    RCBound rc;
    require(rc.init(cert[i],r.A,r.B,r.C,r.shift,c.cutoff),"no valid certificate");
    auto res = rc.direct(100000);
    const char *status = res.status == RCBound::ChildStatus::Excluded ? "excluded" :
        res.status == RCBound::ChildStatus::Limited ? "limited" :
        res.status == RCBound::ChildStatus::Solved ? "solved" : "invalid";
    require(res.status!=RCBound::ChildStatus::Invalid,"failed RC");
    printf("scalecheck,%d,%d,%lld,%.10f,%s,%lld,%lld\n",w.m,phase.iterations,cert[i].scale,rc.gl_loss,status,rc.nodes,rc.leaves);
  }
  require(state[0].Y == state[1].Y && state[0].Z == state[1].Z && state[0].scale == state[1].scale,
          "warm state mismatch");
  require(cert[0].poly == cert[1].poly && cert[0].offset == cert[1].offset &&
          cert[0].matrix.size() == cert[1].matrix.size(), "different certificates");
  long long ratio = cert[1].scale / cert[0].scale;
  for (size_t k = 0; k < cert[0].matrix.size(); k++) {
    long long rem = cert[1].matrix[k] - ratio*cert[0].matrix[k];
    require(rem >= 0 && rem < ratio, "not a consistent refinement");
  }
}
