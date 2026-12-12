// check_projection.py puts both implementations next to the shared cut types.
#include "projectors.h"
#include <cassert>

static void identical(const std::vector<double> &a, const std::vector<double> &b)
{
  assert(a.size() == b.size());
  assert(a.empty() || memcmp(a.data(), b.data(), a.size() * sizeof(double)) == 0);
}

int main()
{
  std::mt19937 rng(12);
  std::uniform_real_distribution<double> sample(-0.4, 1.6);
  int count = 0;
  for (int side : {0, 1}) for (bool verbose : {false, true}) for (int m : {4, 7, 9})
    for (bool elim : {false, true}) for (int sweeps : {1, 3}) {
      std::vector<Region> regions{{"a", {0,1}}, {"b", {1,2,3}}, {"c", {0,2,3}}};
      for (int k = 4; k < m - 1; k++) regions[k % 3].loc.push_back(k);
      std::vector<Cut> cuts;
      for (int t = 0; t < 4; t++) cuts.push_back(Cut{t, 0, 1, 2, t % 3, 0.0});
      CutProjector a(m, regions, cuts, side);
      Candidate b(m, regions, cuts, side);
      b.diagnostics = verbose;
      a.sep_every = b.sep_every = 4;
      a.sep_k = b.sep_k = 7;
      a.sweeps = b.sweeps = sweeps;
      a.passes = b.passes = 2;
      std::vector<unsigned char> mask(m * m);
      for (auto &bit : mask) bit = rng() % 10 < 2;
      const unsigned char *ep = elim ? mask.data() : nullptr;
      std::vector<double> x(a.n1 * a.n1), ya(x), yb(x);
      for (int it = 1; it <= 18; it++) {
        if (it == 5 || it == 10 || it == 13) {
          int op = it == 5 ? 0 : it == 10 ? 1 : 2;
          a.extrap(op, 0.3);
          b.extrap(op, 0.3);
        }
        for (auto &v : x) v = sample(rng);
        double beta = it < 8 ? 1.23 : 0.53;
        a.project(x.data(), ya.data(), beta, ep, it);
        b.project(x.data(), yb.data(), beta, ep, it);
        identical(ya, yb);
        identical(a.nu, b.nu);
        assert(a.keys == b.keys);
        if (verbose || it % a.sep_every == 0) {
          identical(a.Pag, b.Pag);
          identical(a.Wag, b.Wag);
        }
        if (verbose) {
          assert(a.last_viol == b.last_viol && a.last_dstep == b.last_dstep);
          assert(a.last_rnorm == b.last_rnorm && a.last_maxv == b.last_maxv);
          // Ignore only the measured times in the trace.
          a.t_p = b.t_p = a.t_h = b.t_h = a.t_sep = b.t_sep = 0;
          assert(a.trace() == b.trace());
        }
        double sa, sb, ha, hb;
        std::fill(ya.begin(), ya.end(), 0);
        std::fill(yb.begin(), yb.end(), 0);
        a.cert_term(0.97, beta, ya.data(), sa, ha);
        b.cert_term(0.97, beta, yb.data(), sb, hb);
        identical(ya, yb);
        assert(sa == sb && ha == hb);
        count++;
      }
    }
  printf("%d projections matched\n", count);
}
