// g++ -O3 -std=c++17 -ffp-contract=off -Ilatest tests/rcbound_packed_test.C latest/rcbound.C -o /tmp/rcpacked
#include "rcbound.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <numeric>
#include <random>
#include <stdexcept>

namespace {
using I = long long;
using Result = RCBound::ChildResult;
using Status = RCBound::ChildStatus;

void check(bool ok, const char *why)
{
  if (!ok) throw std::runtime_error(why);
}

struct Matrix {
  MAT a{};
  std::vector<double> values;
  std::vector<double *> rows;
  explicit Matrix(int m) : values(m*m), rows(m)
  {
    a.m = a.n = m;
    for (int i = 0; i < m; ++i) rows[i] = values.data() + i*m;
    a.me = rows.data();
  }
};

void compare(RCBound &a, RCBound &b, int m, I opt)
{
  auto counts = [&]() {
    check(a.nodes == b.nodes && a.leaves == b.leaves, "changed traversal");
  };
  auto same = [&](const Result &x, const Result &y) {
    counts();
    check(x.status != Status::Invalid && x.status == y.status &&
          x.value == y.value && x.permutation == y.permutation, "search mismatch");
  };
  check(a.gl_loss == b.gl_loss && !a.uses_compact_pairs(), "GL loss or dense storage");
  for (int budget : {0, 1, 11, 50000}) {
    same(a.direct(budget), b.direct(budget));
    for (int i = 0; i < m; ++i)
      for (int j = 0; j < m; ++j) {
        same(a.screen(i, j, budget), b.screen(i, j, budget));
        same(a.retry(i, j, budget), b.retry(i, j, budget));
      }
    for (auto fn : {&RCBound::improve, &RCBound::improve_split}) {
      std::vector<int> p, q;
      check((a.*fn)(opt - 300000., budget, &p) == (b.*fn)(opt - 300000., budget, &q)
            && p == q, "improve mismatch");
      counts();
    }
  }
}

void randomized()
{
  std::mt19937 gen(178);
  for (int m = 2; m <= 7; ++m) {
    const int n = m*m + 1;
    Matrix A(m), B(m), C(m);
    for (int trial = 0; trial < 6; ++trial) {
      for (auto mat : {&A, &B, &C})
        for (double &x : mat->values) x = int(gen() % 9) - 4;
      std::vector<int> p(m);
      std::iota(p.begin(), p.end(), 0);
      std::shuffle(p.begin(), p.end(), gen);
      std::vector<bool> planted(n);
      planted[0] = true;
      for (int i = 0; i < m; ++i) planted[1 + i*m + p[i]] = true;

      // Signed row potentials contribute the same sum on every permutation.
      // Nonnegative perturbations vanish on a planted permutation, so it
      // attains the two-level GL lower bound exactly, even after flooring.
      const double factor = trial % 2 ? 1000000. : 1.;
      std::vector<double> obj(n*n), z(n*n);
      double poly = 0;
      for (int r = 0; r < n; ++r) {
        const int i = r ? 1 + (r-1)/m : 0;
        const double bias = (i-3) * factor - 1./8192;
        if (planted[r]) poly += (m+1) * bias;
        for (int c = 0; c < n; ++c) {
          obj[r*n+c] = bias;
          if (!planted[r] || !planted[c])
            z[r*n+c] = factor * (gen() % 4096) / 1024.;
        }
      }
      // Mutually incompatible cells can still determine the scale.
      if (trial >= 4) obj[n+2] = 1e9;
      I opt = RCCertificate::limit, offset = opt;
      std::iota(p.begin(), p.end(), 0);
      do {
        I q = 0;
        std::vector<int> used{0};
        for (int i = 0; i < m; ++i) {
          used.push_back(1 + i*m + p[i]);
          q += C.rows[i][p[i]];
          for (int j = 0; j < m; ++j)
            q += A.rows[i][j] * B.rows[p[i]][p[j]];
        }
        double residual = 0;
        for (int r : used) for (int c : used)
          residual += obj[r*n+c] + 1.5 * z[r*n+c];
        opt = std::min(opt, q);
        offset = std::min(offset, q - static_cast<I>(std::ceil(residual)));
      } while (std::next_permutation(p.begin(), p.end()));

      for (bool automatic : {false, true}) {
        RCCertificate c;
        c.m = m;
        c.poly = poly;
        c.offset = offset;
        check(c.pack(obj, z.data(), 1.5, automatic), "dense pack");
        for (double cutoff : {opt - .1, opt + .1}) {
          RCBound a, b;
          I scale = 0;
          check(a.init(c, &A.a, &B.a, &C.a, 0, cutoff), "dense init");
          check(b.init_packed(m, obj, z.data(), 1.5, offset, poly, automatic,
                              &A.a, &B.a, &C.a, 0, cutoff, &scale) && scale == c.scale,
                "stream init or scale");
          compare(a, b, m, opt);
          auto x = b.direct(50000);
          check(cutoff < opt ? x.status == Status::Excluded
                             : x.status == Status::Solved && x.value == opt,
                "exhaustive optimum");
        }
      }
    }
  }
}

void boundaries()
{
  Matrix zero(3);
  const MAT *a = &zero.a;
  RCBound b;
  I scale;
  constexpr I boundary = 1LL << 32;
  // A single positive entry in each 2x2 inner LAP survives unchanged.
  // Only the identity pays the pair. Clipping the sum would let it
  // reach a leaf even when it exceeds the exact budget of 2^32 ticks.
  for (I sum : {boundary - 1, boundary, boundary + 1, 2*RCCertificate::limit}) {
    std::vector<double> obj(100), z(100);
    obj[15] = (sum / 2) / 256.;
    obj[51] = (sum - sum / 2) / 256.;
    check(b.init_packed(3, obj, z.data(), 1., 0, 0., false,
                        a, a, a, 1e10, boundary / 256., &scale), "pair boundary init");
    check(b.uses_compact_pairs() == (sum < boundary), "wrong pair width");
    std::vector<double>().swap(obj);
    std::vector<double>().swap(z);
    check(b.direct(100).status == Status::Excluded &&
          b.leaves == (sum > boundary ? 5 : 6), "clipped or wrapped pair");
  }
  std::vector<double> obj(100), z(100);
  check(!b.init_packed(3, obj, nullptr, 1., 0, 0., false, a, a, a, 0, 0, &scale),
        "missing dual");
  check(!b.init_packed(4, obj, z.data(), 1., 0, 0., false, a, a, a, 0, 0, &scale),
        "invalid problem size");
  obj.pop_back();
  check(!b.init_packed(3, obj, z.data(), 1., 0, 0., true, a, a, a, 0, 0, &scale),
        "truncated iterate");
  obj.push_back(0.);
  for (bool automatic : {false, true})
    for (double bad : {HUGE_VAL, double(NAN), -(RCCertificate::limit + 1.) / 256.}) {
      obj[98] = bad; // infeasible pair in the final row
      check(!b.init_packed(3, obj, z.data(), 1., 0, 0., automatic, a, a, a, 0, 0, &scale),
            "invalid residual accepted");
      check(!scale && !b.nodes && !b.leaves && !b.uses_compact_pairs() &&
            b.direct(100).status == Status::Invalid, "stale packed bound");
    }
}
} // namespace

int main()
{
  randomized();
  boundaries();
  std::puts("packed RC matched dense on 144 signed certificates and passed pair boundaries");
}
