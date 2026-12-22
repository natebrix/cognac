// Exercise the deferred CP certificate after a failed double refinement.
// This executable alone supplies dsyevd. Regular R steps use single precision.
#include "dnn.h"
#include "settings.h"
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <numeric>
#include <random>

#ifndef DNN_BLAS_PREFIX
#define DNN_BLAS_PREFIX
#endif
#define JOIN2(a,b) a##b
#define JOIN(a,b) JOIN2(a,b)

static int faults;
extern "C" void JOIN(DNN_BLAS_PREFIX,dsyevd_)(
    const char *, const char *, const int *, double *, const int *, double *,
    double *, const int *, int *, const int *, int *info, size_t, size_t)
{
  ++faults;
  *info = -1;  // Negative info prevents a fallback to a different driver.
}

constexpr int n = 6;
struct Equality final : public DNNYCuts {
  int saved = 0;
  // 4096 Y00 <= 4096 is valid. The two terms cancel in the certificate.
  bool cert_term(double, double, double *a, double &abs_add, double &h) override {
    a[0] += 4096;
    abs_add = h = 4096;
    return true;
  }
  int cert_term_at(int slot, double *a, double &abs_add, double &h) override {
    if (slot == 1) ++saved;
    return cert_term(0, 0, a, abs_add, h);
  }
  void project(const double *x, double *y, double, const unsigned char *, int) override {
    const int N = n*n + 1;
    for (int i = 0; i < N; i++) for (int j = 0; j < N; j++) {
      int r = i - 1, c = j - 1;
      bool zero = i && j && ((r/n == c/n) != (r%n == c%n));
      y[i*N+j] = (!i && !j) ? 1 : zero ? 0 : std::clamp(x[i*N+j], 0., 1.);
    }
  }
};

int main()
{
  settings_load();
  dnn_set_blas_threads(1);
  std::mt19937 rng(2);
  MAT *A = m_get(n,n), *B = m_get(n,n), *C = m_get(n,n);
  for (int i = 0; i < n; i++) for (int j = 0; j < n; j++) {
    A->me[i][j] = rng()%10;
    B->me[i][j] = rng()%10;
    C->me[i][j] = rng()%10;
  }
  int perm[n];
  std::iota(perm, perm+n, 0);
  double opt = HUGE_VAL;
  do {
    double obj = 0;
    for (int i = 0; i < n; ++i) {
      obj += C->me[i][perm[i]];
      for (int j = 0; j < n; ++j) obj += A->me[i][j]*B->me[perm[i]][perm[j]];
    }
    opt = std::min(opt, obj);
  } while (std::next_permutation(perm, perm+n));
  assert(opt == 396);
  for (int mode : {DNN_EIG_SINGLE, DNN_EIG_SUBSPACE}) {
    Equality eq;
    DNNParams p;
    p.eig_mode = mode;
    p.gamma = p.gamma1 = 1;
    p.check_every = 5;
    p.tol = 0;
    p.cheb_degree = 3;
    p.tight_lam = 2;
    p.hopeless_after = p.stall_window = 0;
    p.ycuts = &eq;
    p.lazycert = p.cp_lazycert = 1;
    p.cross = 0;
    p.inner_lap = DNN_LAP_EXACT;
    faults = 0;
    p.max_iter = 10;
    auto ref = dnn_bound(A, B, C, 0, opt+1, p);
    p.max_iter = 15;
    auto next = dnn_bound(A, B, C, 0, opt+1, p);
    assert(next.lb > ref.lb && !faults);
    eq.saved = 0;
    // A target just above the next full certificate triggers refinement.
    auto r = dnn_bound(A, B, C, 0, next.lb+1e-11, p);
    assert(r.status == DNN_ERROR && faults == 1 && eq.saved == 1);
    assert(std::abs(ref.lb-r.lb) < 1e-7 && r.lb <= opt);
    printf("ok   injected dsyevd failure, mode %d, saved bound %.8f, optimum %.0f\n",
           mode, r.lb, opt);
  }
  m_free(A);
  m_free(B);
  m_free(C);
}
