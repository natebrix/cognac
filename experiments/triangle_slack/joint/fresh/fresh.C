// Export the unmodified CP exit certificate for a trusted adaptive-study snapshot.
#include "nodes.h"
#include <cstdint>
#include <iterator>

int main(int argc, char **argv) {
  if (argc != 6) return 2; // instance, history, solver snapshot, CP limit, binary output
  static_assert(sizeof(double) == 8 && sizeof(long long) == 8);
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
  size_t n = w.m*w.m + 1;
  w.Y.resize(n*n);
  w.Z.resize(n*n);
  file.read((char *)w.Y.data(), n*n*sizeof(double));
  file.read((char *)w.Z.data(), n*n*sizeof(double));
  DNNPool pool;
  std::string encoded((std::istreambuf_iterator<char>(file)), {});
  require(file.good() && dnn_pool_decode(encoded, pool) && !pool.cuts.empty(), "bad snapshot pool");
  c.cp.cp_iters = atoi(argv[4]);
  c.cp.pool_in = &pool;
  RCCertificate cert;
  c.p.rc_out = &cert;
  c.p.rc_auto_scale = false;
  auto phase = dnn_cut_cp(r.A, r.B, r.C, r.shift, c.cutoff, c.p, c.rows, c.n,
                          c.cp, &w, first, primal);
  require(phase.iterations == c.cp.cp_iters && phase.status != DNN_ERROR &&
          phase.best_lb <= c.cutoff, "unexpected CP exit");
  RCBound rc;
  require(rc.init(cert, r.A, r.B, r.C, r.shift, c.cutoff), "invalid RC certificate");
  auto result = rc.direct(100000);
  using State = RCBound::ChildStatus;
  require(result.status != State::Invalid && cert.m == w.m && cert.scale == 256 &&
          cert.matrix.size() == n*n, "unexpected certificate or search");
  const char *status = result.status == State::Excluded ? "closed" :
                       result.status == State::Solved ? "solved" : "limit";

  // No padding. Keep the original A-row to B-column orientation of the reduced QAP.
  std::ofstream out(argv[5], std::ios::binary);
  const int64_t header[] = {cert.m, cert.offset, cert.scale};
  const double values[] = {cert.poly, r.shift, c.cutoff};
  out.write((const char *) header, sizeof header);
  out.write((const char *) values, sizeof values);
  for (auto matrix : {r.A, r.B, r.C})
    for (int i = 0; i < cert.m; ++i)
      out.write((const char *)matrix->me[i], cert.m * sizeof(double));
  out.write((const char *)cert.matrix.data(), n*n*sizeof(long long));
  out.close();
  require(out.good(), "failed to write replay input");
  printf("fresh,%d,%d,%lld,%.17g,%.17g,%.17g,%.17g,%lld,%s,%lld,%lld,%lld\n",
         cert.m, phase.iterations, cert.scale, c.cutoff, first, phase.best_lb, cert.poly,
         cert.offset, status, rc.nodes, rc.leaves, result.value);
}
