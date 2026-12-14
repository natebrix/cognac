// Test the numeric domain of chained transfers on the isolated frontier build.
#include "rcbound.h"
#include <stdexcept>

int main() {
  double a[2][2] = {}, c[2][2] = {};
  double *pa[] = {a[0],a[1]}, *pc[] = {c[0],c[1]};
  MAT A{}, C{};
  A.m = A.n = C.m = C.n = 2;
  A.me = pa;
  C.me = pc;
  RCCertificate cert;
  cert.m = 2;
  cert.matrix.resize(25);
  cert.offset = RCCertificate::limit;
  cert.scale = RCCertificate::max_scale;
  RCBound rc[2];
  if (!rc[0].init(cert,&A,&A,&C,1e12,1e12)) throw std::runtime_error("init");
  for (int i = 1; i <= 1300; ++i) {
    for (auto &row : c) for (double &v : row) v += 80000000;
    if (!rc[i%2].transfer(rc[1-i%2],&A,&A,&C,1e12,1e12))
      throw std::runtime_error("transfer");
  }
  if (rc[0].zero_visit_bound() != 1208000000000LL) throw std::runtime_error("wrong bound");
  // One stage gains 100000 and then increments by 50000. All are infeasible.
  const double answer = rc[0].improve(-1e12, 1000);
  if (answer <= -1e12 || answer > 1000000000001.) throw std::runtime_error("staging");
}
