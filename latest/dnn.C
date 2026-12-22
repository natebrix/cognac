/*
============================================================
 dnn.C: certified DNN lower bound for a QAP subproblem (see dnn.h).

 Port of experiments/dnn_bound/nug20/dnn.py. The math is the same; what
 differs is how it is computed:

 1. Products with V. dnn.py forms V explicitly and multiplies dense
    (m^2+1)-square matrices by it (O(m^6) per product). Here the basis
    Vb of e-perp (m x (m-1)) is the first m-1 columns of the Householder
    reflector H with H e_{m-1} = e/sqrt(m), so V'MV and VRV' are a
    reflection along each of the four tensor modes plus a 2x2 rotation:
    O(m^4) per product. Any orthonormal basis gives the same R-step and
    the same bound, because both are invariant under an orthogonal
    change of basis.

 2. Certificate. For a symmetric multiplier Z, every Y = V R V' feasible
    for the relaxation has trace(R) = trace(Y) = m+1 (the arrow
    constraint follows from the gangster zeros and range(V)), so

      DNN value >= min_{Y in P} <L + Z, Y> - (m+1) lambda_max(V'ZV)

    for any polyhedral P containing the feasible Y. dnn.py takes P = box
    {Y_00 = 1, gangster zeros, 0 <= Y <= 1} and Z projected so that
    V'ZV <= 0, at the cost of an extra eigendecomposition per check.
    Here (default) Z' = Z + beta (Y - V R V') from the R-step is used:
    V'Z'V = beta * (W - P_psd(W)) is negative semidefinite by
    construction, with no extra eigendecomposition. lambda_max(V'Z'V)
    is bounded rigorously by a Cholesky factorization of delta I - V'Z'V
    (Rump's criterion), and the bound pays (m+1) * delta.

    The polyhedral part (DNN_POLY_GL) uses a smaller P that still
    contains every feasible Y: each column of Y lies in range(V), so
    for column (ij) the m x m block Y_(kl),(ij) has all row and column
    sums equal to x_ij = Y_0,(ij), and x is doubly stochastic. The
    minimum over that set is a Gilmore-Lawler computation on M = L + Z:

      M_00 + LAP_m(c),  c_ij = 2 M_0,(ij) + M_(ij),(ij)
                               + LAP_{m-1}(M_(kl),(ij), k != i, l != j)

    It is never below the box value, has the same limit at the dual
    optimum, and in the nug20 tests reaches a given value 1.5-6x
    sooner. Every LAP value used is the objective of a dual-feasible
    point, so an inexact inner solve (DNN_LAP_REDUCE) is still valid.

 Provenance of the certificate (noted Nov 8 2026). The form of the bound,
    a dual multiplier Z with V'ZV <= 0 and the minimum of <L + Z, Y> over a
    polyhedral set containing the feasible Y (the box), is Oliveira,
    Wolkowicz and Xu, "ADMM for the SDP relaxation of the QAP", Math. Prog.
    Comp. 2018, reused by Graham, Hu, Im, Li and Wolkowicz (INFORMS J.
    Comput. 2022). Bounding lambda_max by a Cholesky test is Rump (2006), in
    the tradition of Jansson, Chaykin and Keil's rigorous SDP bounds (SIAM J.
    Numer. Anal. 2007). The Gilmore-Lawler bound (1962) as a dual-feasible
    point of the level-1 RLT relaxation is Adams and Johnson (1994), and
    Hahn and Grant's dual ascent. What we believe is new here: the
    polyhedral set above (the RLT-1 column-block structure) evaluated by a
    Gilmore-Lawler computation on the residual M = L + Z, with every LAP
    value dual-feasible so inexact inner solves stay valid; the multiplier
    Z' = Z + beta (Y - VRV') that is negative semidefinite on the face by
    construction, with no second eigendecomposition; and the explicit
    floating-point margins in place of interval arithmetic. A literature
    check on Nov 8 (three searches) found no earlier Gilmore-Lawler
    evaluation inside an SDP dual certificate; it was not an exhaustive
    review. The certificate study (experiments/wil50_feasibility/roadmap/
    certificate) shows the remaining freedom at a fixed iterate is a skew
    transfer; a Hahn-Grant polish of it bought about 1.04x in iterations to
    fathom (the DNN_CERTX experiment, removed Nov 9; the report has the numbers).

 3. R-step eigensolver. dnn.py takes a full double eigendecomposition
    of W = V'(Y + Z/beta)V every iteration; it is most of the cost, and
    W has hundreds of eigenvalues of each sign, so a partial spectrum
    does not help. The default (DNN_EIG_SUBSPACE) tracks the negative
    eigenspace of W between iterations by a Chebyshev-filtered subspace
    iteration in single precision (BLAS-3), with a full ssyevd every 20
    iterations. R is formed as W minus the computed negative part, so
    W - R stays negative semidefinite exactly and the certificate in 2
    is unaffected by the eigensolver's accuracy; only the ADMM step is
    inexact, and the tests show the same iteration counts.

 4. Step size. dnn.py's penalty is beta = m/3 (for the objective
    scaled to max |L| = 1). The default here is 0.3 m/3, which
    certifies 2-3x sooner on the nug20/nug30 nodes tested. Prototype
    mode (dnntest -P) restores beta, the eigensolver and the box
    certificate of dnn.py and reproduces its certified values.

 5. Floating point. The certified value subtracts a safety margin
    built from standard error bounds with generous constants: Rump's
    Cholesky criterion, the error of the Householder transforms, and
    the summation error of the polyhedral part (accumulated in long
    double). This is not interval arithmetic, but the margins are
    orders of magnitude above the errors seen (DNNResult::margin
    reports the largest one used; ~1e-7 at m = 28 for nug30).

 Index conventions (as in dnn.py): the lifted index of x_ij (facility i
 at location j) is 1 + i*m + j, index 0 is the constant 1. Matrices of
 the lifted size n1 = m^2+1 are stored dense and row-major.
============================================================
*/

#include "amx_gemm.h"   // fused split-bf16 W*Y on Intel AMX (DNN_AMX=1)
#include "dnn.h"
#include "rcbound.h"
#include "assign.h"   // LowerSum
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cfloat>
#include <ctime>
#include <vector>
#include <algorithm>
#include <string>
#include "settings.h"

/*
 LAPACK / BLAS. DNN_BLAS_PREFIX is prepended to the Fortran names
 (scipy-openblas exports scipy_dsyevd_ etc.); DNN_OPENBLAS enables the
 OpenBLAS thread control. Set both from latest/makefile. Character
 arguments are followed by their hidden Fortran lengths.
*/
#ifndef DNN_BLAS_PREFIX
#define DNN_BLAS_PREFIX
#endif
#define DNN_CAT2(a, b) a##b
#define DNN_CAT(a, b) DNN_CAT2(a, b)
#define F77(name) DNN_CAT(DNN_BLAS_PREFIX, name##_)

typedef int lapack_int;

extern "C" {
void F77(dsyevd)(const char *jobz, const char *uplo, const lapack_int *n, double *a,
                 const lapack_int *lda, double *w, double *work, const lapack_int *lwork,
                 lapack_int *iwork, const lapack_int *liwork, lapack_int *info,
                 size_t, size_t);
void F77(ssyevd)(const char *jobz, const char *uplo, const lapack_int *n, float *a,
                 const lapack_int *lda, float *w, float *work, const lapack_int *lwork,
                 lapack_int *iwork, const lapack_int *liwork, lapack_int *info,
                 size_t, size_t);
// the pieces of ssyevd, for a refresh that back-transforms only the columns the
// tracker reads (the partial refresh)
void F77(ssytrd)(const char *uplo, const lapack_int *n, float *a, const lapack_int *lda,
                 float *d, float *e, float *tau, float *work, const lapack_int *lwork,
                 lapack_int *info, size_t);
void F77(sstedc)(const char *compz, const lapack_int *n, float *d, float *e, float *z,
                 const lapack_int *ldz, float *work, const lapack_int *lwork, lapack_int *iwork,
                 const lapack_int *liwork, lapack_int *info, size_t);
// the QR eigensolvers, for when a divide and conquer (sstedc, ssyevd, dsyevd) fails to converge
void F77(ssteqr)(const char *compz, const lapack_int *n, float *d, float *e, float *z,
                 const lapack_int *ldz, float *work, lapack_int *info, size_t);
void F77(ssyev)(const char *jobz, const char *uplo, const lapack_int *n, float *a,
                const lapack_int *lda, float *w, float *work, const lapack_int *lwork,
                lapack_int *info, size_t, size_t);
void F77(dsyev)(const char *jobz, const char *uplo, const lapack_int *n, double *a,
                const lapack_int *lda, double *w, double *work, const lapack_int *lwork,
                lapack_int *info, size_t, size_t);
void F77(sormtr)(const char *side, const char *uplo, const char *trans, const lapack_int *m,
                 const lapack_int *n, const float *a, const lapack_int *lda, const float *tau,
                 float *c, const lapack_int *ldc, float *work, const lapack_int *lwork,
                 lapack_int *info, size_t, size_t, size_t);
void F77(dsyrk)(const char *uplo, const char *trans, const lapack_int *n, const lapack_int *k,
                const double *alpha, const double *a, const lapack_int *lda,
                const double *beta, double *c, const lapack_int *ldc, size_t, size_t);
void F77(dpotrf)(const char *uplo, const lapack_int *n, double *a, const lapack_int *lda,
                 lapack_int *info, size_t);
void F77(spotrf)(const char *uplo, const lapack_int *n, float *a, const lapack_int *lda,
                 lapack_int *info, size_t);
void F77(sgemm)(const char *ta, const char *tb, const lapack_int *m, const lapack_int *n,
                const lapack_int *k, const float *alpha, const float *a, const lapack_int *lda,
                const float *b, const lapack_int *ldb, const float *beta, float *c,
                const lapack_int *ldc, size_t, size_t);
void F77(sgemv)(const char *trans, const lapack_int *m, const lapack_int *n, const float *alpha,
                const float *a, const lapack_int *lda, const float *x, const lapack_int *incx,
                const float *beta, float *y, const lapack_int *incy, size_t);
void F77(ssyrk)(const char *uplo, const char *trans, const lapack_int *n, const lapack_int *k,
                const float *alpha, const float *a, const lapack_int *lda,
                const float *beta, float *c, const lapack_int *ldc, size_t, size_t);
void F77(strtri)(const char *uplo, const char *diag, const lapack_int *n, float *a,
                 const lapack_int *lda, lapack_int *info, size_t, size_t);
void F77(strsm)(const char *side, const char *uplo, const char *transa, const char *diag,
                const lapack_int *m, const lapack_int *n, const float *alpha, const float *a,
                const lapack_int *lda, float *b, const lapack_int *ldb,
                size_t, size_t, size_t, size_t);
#ifdef DNN_OPENBLAS
void DNN_CAT(DNN_BLAS_PREFIX, openblas_set_num_threads)(int);
#endif
}

#define DNN_STR2(x) #x
#define DNN_STR(x) DNN_STR2(x)

const char *dnn_lapack_name()
{
#ifdef DNN_OPENBLAS
  return "OpenBLAS (prefix '" DNN_STR(DNN_BLAS_PREFIX) "')";
#elif defined(DNN_ACCELERATE)
  return "Accelerate";
#else
  return "system LAPACK/BLAS";
#endif
}

bool dnn_set_blas_threads(int n)
{
#ifdef DNN_OPENBLAS
  DNN_CAT(DNN_BLAS_PREFIX, openblas_set_num_threads)(n);
  return true;
#else
  (void)n;
  return false;
#endif
}

const char *dnn_status_name(int s)
{
  switch (s) {
  case DNN_FATHOMED: return "fathomed";
  case DNN_CONVERGED: return "converged";
  case DNN_STALLED: return "stalled";
  case DNN_HOPELESS: return "hopeless";
  case DNN_ITER_LIMIT: return "iter_limit";
  case DNN_TIME_LIMIT: return "time_limit";
  default: return "error";
  }
}

DNNParams::DNNParams()
{
  max_iter = 4000;
  time_limit = 0;
  check_every = 10;
  tol = 1e-5;
  gamma = 1.618;
  gamma1 = 0;
  beta = 0.3;
  poly = DNN_POLY_GL;
  inner_lap = DNN_LAP_AUTO;
  auto_gap = 0;
  prototype_cert = 0;
  eig_mode = DNN_EIG_SUBSPACE;
  refresh = 20;
  cheb_degree = 2;
  tight_lam = 0;
  stall_window = 0;
  stall_lb = 0.05;
  stall_gap = 0.5;
  hopeless_after = 200;
  hopeless_after_warm = 0;
  hopeless_gap_ratio = 0;
  hopeless_zone = 0;
  hopeless_delay = 100;
  L_add = NULL;
  check_log = NULL;
  beta_sched = NULL;
  cross = cross_first = -1;
  lazycert = cp_lazycert = -1;
  cheb_adapt = 0;
  warm_basis = 0;
  save_basis = 0;
  elim = NULL;
  L_add_abs = 0;
  cut_round = 0;
  warm_primal = 0;
  child_bounds = 0;
  ycuts = NULL;
  cp_extrap = 0; cp_extrap_guard = 30; cp_extrap_mode = 2; cp_extrap_gamma = 1.0;
  verbose = 0;
}

namespace {

const double U_ROUND = DBL_EPSILON / 2;   // unit roundoff 2^-53

double thread_cpu()
{
  timespec ts;
  clock_gettime(CLOCK_THREAD_CPUTIME_ID, &ts);
  return ts.tv_sec + 1e-9 * ts.tv_nsec;
}

/*
 Dot products with four partial sums: without -ffast-math the compiler
 keeps a single sum in order, which serializes on the add latency. The
 order is fixed, so results stay reproducible.
*/
inline double dot4(const double *x, const double *y, size_t n)
{
  double a0 = 0, a1 = 0, a2 = 0, a3 = 0;
  size_t i = 0;
  for (; i + 4 <= n; i += 4) {
    a0 += x[i] * y[i];
    a1 += x[i + 1] * y[i + 1];
    a2 += x[i + 2] * y[i + 2];
    a3 += x[i + 3] * y[i + 3];
  }
  for (; i < n; i++) a0 += x[i] * y[i];
  return (a0 + a1) + (a2 + a3);
}

/*
 Hungarian method (shortest augmenting paths, O(n^3)) on a dense n x n
 cost matrix. Returns a lower bound on the assignment value that is the
 objective of a dual-feasible point: the row duals of the method, with
 the column duals recomputed as v_j = min_i (c_ij - u_i), so the bound
 does not depend on the method having converged exactly.
*/
struct Hungarian {
  int nmax;
  std::vector<double> u, v, minv;
  std::vector<int> p, way;
  std::vector<char> used;

  void init(int n)
  {
    nmax = n;
    u.assign(n + 1, 0); v.assign(n + 1, 0); minv.assign(n + 1, 0);
    p.assign(n + 1, 0); way.assign(n + 1, 0); used.assign(n + 1, 0);
  }

  // c is row-major with leading dimension ldc
  long double solve(int n, const double *c, int ldc)
  {
    for (int j = 0; j <= n; j++) { u[j] = 0; v[j] = 0; p[j] = 0; way[j] = 0; }
    for (int i = 1; i <= n; i++) {
      p[0] = i;
      int j0 = 0;
      for (int j = 0; j <= n; j++) { minv[j] = HUGE_VAL; used[j] = 0; }
      do {
        used[j0] = 1;
        int i0 = p[j0], j1 = 0;
        double delta = HUGE_VAL;
        const double *row = c + (size_t)(i0 - 1) * ldc;
        for (int j = 1; j <= n; j++) {
          if (used[j]) continue;
          double cur = row[j - 1] - u[i0] - v[j];
          if (cur < minv[j]) { minv[j] = cur; way[j] = j0; }
          if (minv[j] < delta) { delta = minv[j]; j1 = j; }
        }
        if (j1 == 0) break;   // only with NaN costs; the bound below stays valid
        for (int j = 0; j <= n; j++) {
          if (used[j]) { u[p[j]] += delta; v[j] -= delta; }
          else minv[j] -= delta;
        }
        j0 = j1;
      } while (p[j0] != 0);
      do { int j1 = way[j0]; p[j0] = p[j1]; j0 = j1; } while (j0);
    }
    // dual-feasible repair and value
    long double lb = 0;
    for (int i = 1; i <= n; i++) lb += u[i];
    for (int j = 0; j < n; j++) {
      double mn = HUGE_VAL;
      for (int i = 0; i < n; i++) mn = std::min(mn, c[(size_t)i * ldc + j] - u[i + 1]);
      lb += mn;
    }
    return lb;
  }
};

// Row then column reduction: the cheapest dual-feasible LAP bound.
long double lap_reduce(int n, const double *c, int ldc, double *colmin)
{
  long double lb = 0;
  for (int j = 0; j < n; j++) colmin[j] = HUGE_VAL;
  for (int i = 0; i < n; i++) {
    const double *row = c + (size_t)i * ldc;
    double mn = HUGE_VAL;
    for (int j = 0; j < n; j++) mn = std::min(mn, row[j]);
    lb += mn;
    for (int j = 0; j < n; j++) colmin[j] = std::min(colmin[j], row[j] - mn);
  }
  for (int j = 0; j < n; j++) lb += colmin[j];
  return lb;
}

/*
 Work: everything one dnn_bound call needs. No state outlives the call.
*/
struct Work {
  const unsigned char *elim = NULL;   // eliminated assignments (DNNParams::elim)
  std::vector<int> elim_idx;          // their lifted indices 1 + i m + j
  std::vector<double> red;   // certify: reduced costs of the outer LAP (child bounds)
  bool want_red = false;
  int m, N, n1, K, ll;
  double tau;                 // H = I - tau u u'
  std::vector<double> hu;     // Householder vector u (length m)
  std::vector<int> kept;      // K kept transformed indices
  std::vector<int> kept_of;   // lifted index -> position in kept, or -1
  std::vector<double> L;      // unscaled symmetric lifted objective
  std::vector<double> Y, Z, VRV, Zc, T;
  std::vector<double> W, W2, F, R, tmp;
  std::vector<double> evals, ework;
  std::vector<float> Wf, evalsf;           // single-precision eigensolver
  // subspace tracking of the negative eigenspace of W (DNN_EIG_SUBSPACE)
  std::vector<float> Xs;
  std::vector<float> vtop, vtmp;   // top eigenvector estimate (tight_lam)
  std::vector<float> trd_e, trd_tau;   // ssytrd's off-diagonal and reflector scalars (the partial refresh)
  std::vector<float> trd_d0, trd_e0;   // the tridiagonal as ssytrd left it, for ssteqr when sstedc fails
  double rsp[3] = {0, 0, 0};           // refresh split, s: ssytrd, sstedc, sormtr (verbose >= 2)
  std::vector<double> Wprev;
  int kb, since_refresh;
  bool have_basis;
  double lam_hi, theta_top;
  std::vector<lapack_int> eiwork;
  std::vector<double> sub, cmat, colmin;
  Hungarian hung;
  double prof[8];             // CPU seconds per phase, printed with verbose >= 2
  double sp[14];              // subspace-step split, ms, printed with verbose >= 2 (DNN_AMX etc.)
  int n_refresh, sum_kb, sum_nneg, n_sub;   // subspace eigensolver statistics
  int ref_sched, ref_weyl, ref_small, ref_fail;   // why a full refresh ran
  int n_grow;                 // block extended with fresh vectors instead of a refresh
  unsigned grow_seed;
  bool basis_recal = false;   // carried Xs needs 1-step RR recalibration on iter 1
  int steps_since_grow = 1000;
  double delta_rel;           // last relative Cholesky shift that worked (certify)
  double maxL_cert = 0;       // max|L| of the objective the certificate reads (cert_poly's elimination penalty)
  // Chebyshev filter and Rayleigh-Ritz products W Y on Intel AMX (amx_gemm.h):
  // opt-in with DNN_AMX=1 when the CPU has AMX-BF16; W is split into bf16 hi
  // and lo parts once per iteration, Y per product, three tile products
  // (about 16 significant bits per operand). Falls back to sgemm.
  amx_ctx amx = {};
  int use_amx = 0;
  bool amx_packed = false;
  // forward writes Wf alongside W in the subspace mode (wf_ready), so the
  // eigensolver's conversion pass is saved
  bool wf_ready = false;
  ~Work() { if (use_amx) amx_ctx_free(&amx); }

  void alloc(int m_, bool slim_subspace = false)
  {
    m = m_; N = m * m; n1 = N + 1; K = (m - 1) * (m - 1) + 1;
    ll = 1 + (m - 1) * m + (m - 1);
    size_t nn = (size_t)n1 * n1, kk = (size_t)K * K;
    L.assign(nn, 0); Y.assign(nn, 0); Z.assign(nn, 0); VRV.assign(nn, 0);
    Zc.assign(nn, 0); T.assign(nn, 0);
    W.assign(kk, 0);
    if (!slim_subspace) {
      // Non-subspace modes allocate dedicated W2, F, R and fp64 dsyevd workspace.
      // Subspace mode aliases dead VRV/T/W buffers and lazy-allocates these only on rare fp64 refinement.
      W2.assign(kk, 0); F.assign(kk, 0); R.assign(kk, 0);
      ework.assign(1 + 6 * (size_t)K + 2 * kk, 0);
    }
    tmp.assign(4 * (size_t)n1 + m + 8, 0);
    evals.assign(K, 0);
    eiwork.assign(3 + 5 * (size_t)K, 0);
    sub.assign((size_t)m * m, 0); cmat.assign((size_t)m * m, 0); colmin.assign(m, 0);
    hung.init(m);
    for (int t = 0; t < 8; t++) prof[t] = 0;
    for (int t = 0; t < 14; t++) sp[t] = 0;
    n_refresh = sum_kb = sum_nneg = n_sub = 0;
    ref_sched = ref_weyl = ref_small = ref_fail = 0;
    n_grow = 0; grow_seed = 12345u;
    basis_recal = false; steps_since_grow = 1000;
    delta_rel = 1e-13;

    // Householder vector mapping e/sqrt(m) to e_{m-1}: u = e/sqrt(m) - e_{m-1}
    hu.assign(m, 1.0 / sqrt((double)m));
    hu[m - 1] -= 1.0;
    double uu = 0;
    for (int i = 0; i < m; i++) uu += hu[i] * hu[i];
    tau = 2.0 / uu;

    kept.clear();
    kept.push_back(0);
    for (int a = 0; a < m - 1; a++)
      for (int b = 0; b < m - 1; b++) kept.push_back(1 + a * m + b);
    kept_of.assign(n1, -1);
    for (int t = 0; t < K; t++) kept_of[kept[t]] = t;
  }

  void alloc_single()
  {
    size_t kk = (size_t)K * K;
    Wf.assign(kk, 0); evalsf.assign(K, 0);
  }

  void alloc_subspace(int tight_lam = 0)
  {
    size_t kk = (size_t)K * K;
    alloc_single();
    Xs.assign(kk, 0);
    vtop.assign(K, 0); vtmp.assign(K, 0);
    trd_e.assign(K, 0); trd_tau.assign(K, 0); trd_d0.assign(K, 0); trd_e0.assign(K, 0);
    if (!(tight_lam > 0)) Wprev.assign(kk, 0);
    kb = since_refresh = 0;
    have_basis = false;
    basis_recal = false;
    steps_since_grow = 1000;
    lam_hi = theta_top = 0;
    if (const int e = (int)setting_i("dnn.amx"); e > 0)
      if (!use_amx && amx_available() && amx_ctx_init(&amx, K, K) == 0) use_amx = e;   // 1: W*Y; 2: also CholQR and Rayleigh-Ritz
    amx_packed = false;
  }
};

/*
 Transforms. G = Rot * diag(1, H kron H), where Rot rotates the pair of
 lifted coordinates (0, ll) by 45 degrees (ll = index of (m-1, m-1)).
 Then V = G' restricted to the kept columns, so V'MV = (G M G')[kept,
 kept] and V R V' = G' pad(R) G. G is orthogonal and both factors are
 symmetric involutions, so G^-1 = G' = diag(1, H kron H) * Rot.
*/

// X <- H X H for an m x m row-major block
inline void hh_block(Work &w, double *X)
{
  const int m = w.m;
  const double *u = w.hu.data(), tau = w.tau;
  double *s = w.tmp.data();
  for (int k = 0; k < m; k++) {
    double *row = X + k * m, d = tau * dot4(row, u, m);
    for (int l = 0; l < m; l++) row[l] -= d * u[l];
  }
  for (int l = 0; l < m; l++) s[l] = 0;
  for (int k = 0; k < m; k++) {
    const double *row = X + k * m;
    for (int l = 0; l < m; l++) s[l] += u[k] * row[l];
  }
  for (int k = 0; k < m; k++) {
    double *row = X + k * m, f = tau * u[k];
    for (int l = 0; l < m; l++) row[l] -= f * s[l];
  }
}

// rotation of the pair (0, ll) of a row: x <- x Rot
inline void col_rot(double *row, int ll)
{
  const double h = sqrt(0.5);
  double a = row[0], b = row[ll];
  row[0] = h * (a + b);
  row[ll] = h * (a - b);
}

// rows 0 and ll: M <- Rot M
void rows_rot(Work &w, double *M)
{
  const int n1 = w.n1;
  const double h = sqrt(0.5);
  double *r0 = M, *rl = M + (size_t)w.ll * n1;
  for (int c = 0; c < n1; c++) {
    double a = r0[c], b = rl[c];
    r0[c] = h * (a + b);
    rl[c] = h * (a - b);
  }
}

// M <- D M (D = diag(1, H kron H) on the row index). The rows 1 + i*m + j
// form an m x m grid of row vectors; H is applied along j and along i. Done
// in chunks of columns, so that a chunk of all N rows stays in cache and
// the matrix is read and written once.
void rows_D(Work &w, double *M)
{
  const int m = w.m, n1 = w.n1;
  double *acc = w.tmp.data();
  const int CB = 48;
  for (int c0 = 0; c0 < n1; c0 += CB) {
    const int nc = std::min(CB, n1 - c0);
    for (int pass = 0; pass < 2; pass++) {
      const double *u = w.hu.data();
      const double tau = w.tau;
      for (int g = 0; g < m; g++) {
        // pass 0: along j for fixed i = g; pass 1: along i for fixed j = g
        for (int c = 0; c < nc; c++) acc[c] = 0;
        for (int t = 0; t < m; t++) {
          int r = pass == 0 ? 1 + g * m + t : 1 + t * m + g;
          const double *row = M + (size_t)r * n1 + c0;
          double ut = u[t];
          for (int c = 0; c < nc; c++) acc[c] += ut * row[c];
        }
        for (int t = 0; t < m; t++) {
          int r = pass == 0 ? 1 + g * m + t : 1 + t * m + g;
          double *row = M + (size_t)r * n1 + c0, f = tau * u[t];
          for (int c = 0; c < nc; c++) row[c] -= f * acc[c];
        }
      }
    }
  }
}

// symmetrize an n x n row-major matrix in place, (X + X')/2, in tiles
void symmetrize(double *X, int n)
{
  const int bs = 32;
  for (int ib = 0; ib < n; ib += bs)
    for (int jb = ib; jb < n; jb += bs)
      for (int i = ib; i < std::min(ib + bs, n); i++)
        for (int j = std::max(jb, i + 1); j < std::min(jb + bs, n); j++) {
          double a = 0.5 * (X[(size_t)i * n + j] + X[(size_t)j * n + i]);
          X[(size_t)i * n + j] = X[(size_t)j * n + i] = a;
        }
}

/*
 W = V' M V (K x K, symmetric) with M = A + coef * B (B may be NULL).
 Works in w.T (A may be w.T itself). Column side row by row (the row is in
 cache), then the row side in one chunked pass.
*/
// Wf_out: also write W in single
// precision, so the eigensolver's conversion pass is saved. W is not symmetrised
// (it is symmetric to rounding by construction; the eigensolver reads one
// triangle or multiplies by the full matrix; unconditional since Nov 9).
// force_sym: symmetrise anyway (the certificate's transform, whose multiplier is
// symmetric only to rounding).
void forward(Work &w, const double *A, double *Wout, const double *B = NULL,
             double coef = 0, float *Wf_out = NULL, bool force_sym = false)
{
  const bool nosym = !force_sym;   // symmetrise only for the certificate (force_sym); the
                                   // iterate is symmetric to rounding (speed/nov6_core, Nov 8)
  const int n1 = w.n1, K = w.K, ll = w.ll;
  double *T = w.T.data();
  for (int r = 0; r < n1; r++) {
    double *row = T + (size_t)r * n1;
    const double *a = A + (size_t)r * n1;
    if (B) {
      const double *b = B + (size_t)r * n1;
      for (int c = 0; c < n1; c++) row[c] = a[c] + coef * b[c];
    } else if (A != T) {
      memcpy(row, a, n1 * sizeof(double));
    }
    hh_block(w, row + 1);
    col_rot(row, ll);
  }
  rows_D(w, T);
  rows_rot(w, T);
  if (Wf_out && nosym) {   // with the symmetrisation below Wf would be stale, so it is not written then
    for (int s = 0; s < K; s++) {
      const double *row = T + (size_t)w.kept[s] * n1;
      double *wo = Wout + (size_t)s * K;
      float *wf = Wf_out + (size_t)s * K;
      for (int t = 0; t < K; t++) { const double v = row[w.kept[t]]; wo[t] = v; wf[t] = (float)v; }
    }
    w.wf_ready = true;
  } else {
    for (int s = 0; s < K; s++) {
      const double *row = T + (size_t)w.kept[s] * n1;
      for (int t = 0; t < K; t++) Wout[(size_t)s * K + t] = row[w.kept[t]];
    }
  }
  if (!nosym) symmetrize(Wout, K);
}

// Mout = V R V' (n1 x n1, symmetric) for a full symmetric K x K R:
// pad R, then Rot and D on both sides (rows outside kept stay zero under
// the column-side operations)
void expand(Work &w, const double *R, double *Mout)
{
  const int K = w.K, n1 = w.n1, ll = w.ll;
  for (int r = 0; r < n1; r++) {
    double *row = Mout + (size_t)r * n1;
    memset(row, 0, n1 * sizeof(double));
    int s = w.kept_of[r];
    if (s < 0) continue;
    const double *rs = R + (size_t)s * K;
    for (int t = 0; t < K; t++) row[w.kept[t]] = rs[t];
    col_rot(row, ll);
    hh_block(w, row + 1);
  }
  rows_rot(w, Mout);
  rows_D(w, Mout);
  // No symmetrisation pass (a read and write of the n1 x n1 matrix; measured in
  // experiments/wil50_feasibility/speed/nov6_core, unconditional since Nov 9).
  // The transform of a symmetric R is symmetric to rounding, so Y, Z and the
  // certificate multiplier are symmetric to rounding only; the certificate then reads both arrow
  // entries of M (cert_poly) and symmetrises its own transform (cert_lam), which
  // keeps it a bound for sym(Zc), and <Zc, Y> = <sym(Zc), Y> for every symmetric Y.
}

// A divide-and-conquer eigensolver that fails to converge (info > 0) is followed by the QR algorithm on the same
// matrix. Accelerate's sstedc does so on an M2 with VECLIB_MAXIMUM_THREADS=1 at iteration 2,663 of nug25's root
// solve (info 125714 at K = 577: the block of rows 217 to 288; W finite; Nov 26 2026), and never with its
// default threading or under OpenBLAS. One line on stderr each time, at most 20 a process.
static void dc_fallback_note(const char *dc, const char *qr, long info_dc, long K, long info_qr)
{
  static int notes = 0;
  if (notes >= 20) return;
  notes++;
  fprintf(stderr, "dnn: %s returned info %ld (K = %ld): %s instead, info %ld\n", dc, info_dc, K, qr, info_qr);
}

// A failed R-step projection ends the solve with DNN_ERROR. Say on stderr which LAPACK call failed, with what
// info, and whether W was finite: nug25's root solve ends this way at iteration 2,662 under Accelerate on an
// M2 (Nov 26 2026; never on Linux with OpenBLAS). At most 20 lines a process.
static void proj_fail_report(const char *where, const char *call, long info, const double *Win,
                             const float *Wf, long K, const char *why)
{
  static int reports = 0;
  if (reports >= 20) return;
  reports++;
  const size_t kk = (size_t)K * K;
  size_t bad = 0, badf = 0;
  double mx = 0, mxf = 0;
  for (size_t t = 0; t < kk; t++) {
    if (!std::isfinite(Win[t])) bad++; else mx = std::max(mx, fabs(Win[t]));
    if (Wf) { if (!std::isfinite(Wf[t])) badf++; else mxf = std::max(mxf, (double)fabsf(Wf[t])); }
  }
  fprintf(stderr, "dnn: R-step projection failed in %s: %s returned info %ld (K = %ld; %s); W has %zu non-finite "
          "entries of %zu, largest finite |W| %.6g", where, call, info, K, why, bad, kk, mx);
  if (Wf) fprintf(stderr, "; its fp32 copy %zu non-finite, largest %.6g", badf, mxf);
  fprintf(stderr, "\n");
}

/*
 R = P_psd(W) for symmetric K x K W (row-major = column-major). Uses
 the eigendecomposition (dsyevd) and sums the smaller of the positive
 and negative parts with dsyrk. With neg_form, R = W - (negative part)
 always, so that W - R is negative semidefinite by construction (a sum
 of -|w| v v'), however inaccurate the eigenvectors: the certificate
 then passes its Cholesky check with a tiny shift. Writes R (full) into
 Rout != Win. Returns false on LAPACK failure. npos receives the
 positive count.
*/
bool proj_psd(Work &w, const double *Win, double *Rout, int *npos, bool single = false,
              bool neg_form = false)
{
  const lapack_int K = w.K;
  const size_t kk = (size_t)K * K;
  if (w.W2.size() < kk) w.W2.assign(kk, 0);
  if (w.F.size() < kk) w.F.assign(kk, 0);
  if (!single && w.ework.size() < 1 + 6 * (size_t)K + 2 * kk)
    w.ework.assign(1 + 6 * (size_t)K + 2 * kk, 0);
  double *A = w.W2.data();
  lapack_int liwork = (lapack_int)w.eiwork.size(), info = 0;
  if (!single) {
    memcpy(A, Win, kk * sizeof(double));
    lapack_int lwork = (lapack_int)w.ework.size();
    F77(dsyevd)("V", "L", &K, A, &K, w.evals.data(), w.ework.data(), &lwork,
                w.eiwork.data(), &liwork, &info, 1, 1);
    if (info > 0) {   // not converged: A is overwritten, so from W again, by QR
      const lapack_int info_dc = info;
      memcpy(A, Win, kk * sizeof(double));
      F77(dsyev)("V", "L", &K, A, &K, w.evals.data(), w.ework.data(), &lwork, &info, 1, 1);
      dc_fallback_note("dsyevd", "dsyev", (long)info_dc, (long)K, (long)info);
    }
  } else {
    // about twice as fast; eigenvectors good to ~1e-7, enough for the ADMM
    // step (the certificate checks its own semidefiniteness in double)
    float *Af = w.Wf.data();
    for (size_t t = 0; t < kk; t++) Af[t] = (float)Win[t];
    float *ewf = reinterpret_cast<float *>(w.T.data());
    lapack_int lwork = (lapack_int)((size_t)w.n1 * w.n1 * 2);
    F77(ssyevd)("V", "L", &K, Af, &K, w.evalsf.data(), ewf, &lwork,
                w.eiwork.data(), &liwork, &info, 1, 1);
    if (info > 0) {   // not converged: as above
      const lapack_int info_dc = info;
      for (size_t t = 0; t < kk; t++) Af[t] = (float)Win[t];
      F77(ssyev)("V", "L", &K, Af, &K, w.evalsf.data(), ewf, &lwork, &info, 1, 1);
      dc_fallback_note("ssyevd", "ssyev", (long)info_dc, (long)K, (long)info);
    }
    for (int i = 0; i < K; i++) w.evals[i] = w.evalsf[i];
    // (review E5, Nov 9: F is built from the fp32 eigenvectors below, so the
    // K^2 widening pass into A is gone)
  }
  if (info != 0) {
    proj_fail_report("proj_psd", single ? "ssyevd" : "dsyevd", (long)info, Win, single ? w.Wf.data() : NULL, (long)K,
                     "the full eigendecomposition");
    return false;
  }
  const double *ev = w.evals.data();
  const float *Af = single ? w.Wf.data() : NULL;
  int np = 0;
  for (int i = 0; i < K; i++) if (ev[i] > 0) np++;
  *npos = np;
  const int nneg = K - np;   // eigenvalues ascending: negatives first
  double *F = w.F.data();
  const double one = 1, zero = 0;
  // column i of the eigenvector matrix, scaled by s, into f
  auto scaled_col = [&](int i, double s, double *f) {
    if (Af) { const float *v = Af + (size_t)i * K; for (int r = 0; r < K; r++) f[r] = s * (double)v[r]; }
    else { const double *v = A + (size_t)i * K; for (int r = 0; r < K; r++) f[r] = s * v[r]; }
  };
  if (np <= nneg && !neg_form) {
    // R = sum_{w>0} w v v'
    for (int c = 0; c < np; c++) {
      int i = nneg + c;
      scaled_col(i, sqrt(ev[i]), F + (size_t)c * K);
    }
    lapack_int k = np;
    if (k > 0) F77(dsyrk)("L", "N", &K, &k, &one, F, &K, &zero, Rout, &K, 1, 1);
    else memset(Rout, 0, (size_t)K * K * sizeof(double));
  } else {
    // R = W - sum_{w<=0} w v v' = W + sum |w| v v'
    for (int c = 0; c < nneg; c++) scaled_col(c, sqrt(-ev[c]), F + (size_t)c * K);
    if (Rout != Win) memcpy(Rout, Win, (size_t)K * K * sizeof(double));
    lapack_int k = nneg;
    if (k > 0) F77(dsyrk)("L", "N", &K, &k, &one, F, &K, &one, Rout, &K, 1, 1);
  }
  // dsyrk filled the lower triangle (column-major) = upper triangle (row-major)
  // in our row-major view: copy it to the other half
  for (int c = 0; c < K; c++)
    for (int r = c + 1; r < K; r++) Rout[(size_t)r * K + c] = Rout[(size_t)c * K + r];
  return true;
}

/*
 R = P_psd(W) approximately, by tracking the negative eigenspace of W from
 one ADMM iteration to the next (DNN_EIG_SUBSPACE). W changes little per
 iteration, so a block of kb >= #negative eigenvalues + guard vectors from
 the previous iteration is refined by a Chebyshev filter of degree `degree`
 that damps [theta_top, lam_hi] (theta_top = the block's largest Ritz
 value, lam_hi an upper bound on the spectrum kept by Weyl's inequality)
 and a Rayleigh-Ritz step, all in single precision with BLAS-3. Every
 `refresh` iterations, or when the block looks too small or the
 orthonormalization fails, a full ssyevd restarts it.

 R = W - sum_{theta < 0} theta x x' (the negative form): W - R is negative
 semidefinite by construction, so certificates are unaffected by the
 approximation; only the ADMM step is inexact.
*/
bool proj_psd_subspace(Work &w, const double *Win, double *Rout, int *npos, int refresh,
                       int degree, int guard, int tight_lam, bool cert_step = true,
                       int cheb_adapt = 0)
{
  const lapack_int K = w.K;
  const size_t kk = (size_t)K * K;
  float *Wf = w.Wf.data();
  const float one = 1, zero = 0;
  // Alias scratch onto dead n1 x n1 double buffers (VRV is overwritten right after
  // proj_psd_subspace by expand(), and T is dead until forward/Y-step):
  //   VRV holds Ys_buf [0, kk) and Hs_buf [kk, 2*kk) (2*kk floats < 2*n1^2 floats).
  //   T   holds ewf [0, 2*n1^2) (2*n1^2 >= 1+6K+2K^2 for all m >= 2), Ts_buf [0, kk),
  //       and F_buf [0, kk) doubles (all non-overlapping in lifetime).
  float *ewf = reinterpret_cast<float *>(w.T.data());
  const lapack_int lewf = (lapack_int)((size_t)w.n1 * w.n1 * 2);
  float *Ys_buf = reinterpret_cast<float *>(w.VRV.data());
  float *Hs_buf = Ys_buf + kk;
  float *Ts_buf = reinterpret_cast<float *>(w.T.data());
  double *F_buf = w.T.data();

  // Weyl: lambda_max(W) <= lambda_max(Wprev) + ||W - Wprev||_F. With tight_lam
  // the estimate below replaces it, so the difference and the Wprev copy (two
  // passes over W, about 16 ms at K = 2117) are skipped (node_speed.md trim a).
  double tw0 = thread_cpu();
  if (w.have_basis && !(tight_lam > 0)) {
    double *d = F_buf;   // scratch: F is rebuilt below
    for (size_t t = 0; t < kk; t++) d[t] = Win[t] - w.Wprev[t];
    w.lam_hi += sqrt(dot4(d, d, kk)) * (1 + 1e-6);
  }
  if (!(tight_lam > 0)) memcpy(w.Wprev.data(), Win, kk * sizeof(double));
  w.sp[0] += (thread_cpu() - tw0) * 1e3; tw0 = thread_cpu();
  if (!w.wf_ready) for (size_t t = 0; t < kk; t++) Wf[t] = (float)Win[t];
  w.wf_ready = false;
  w.sp[1] += (thread_cpu() - tw0) * 1e3;
  w.amx_packed = false;   // W changed: the AMX pack is rebuilt at the first product

  lapack_int kb = w.kb;
  float *X = w.Xs.data();
  std::vector<float> &theta = w.evalsf;
  // T = W Yin (K x kb): the products of a filter step, on AMX when enabled
  auto WY = [&](const float *Yin, float *Tout) {
    double tg0 = thread_cpu();
    if (w.use_amx) {
      if (!w.amx_packed) { amx_pack_W(&w.amx, Wf); w.amx_packed = true; w.sp[2] += (thread_cpu() - tg0) * 1e3; tg0 = thread_cpu(); }
      amx_gemm(&w.amx, Yin, (int)kb, Tout);
    } else
      F77(sgemm)("N", "N", &K, &kb, &K, &one, Wf, &K, Yin, &K, &zero, Tout, &K, 1, 1);
    w.sp[3] += (thread_cpu() - tg0) * 1e3;
  };
  // When subspace basis was carried across solves (first DNN -> CP where beta may jump),
  // recalibrate theta_top & evalsf[0] with 1 Rayleigh-Ritz before computing lam_hi.
  if (w.basis_recal && w.have_basis) {
    w.basis_recal = false;
    double tr0 = thread_cpu();
    WY(X, Ts_buf);
    F77(sgemm)("T", "N", &kb, &kb, &K, &one, X, &K, Ts_buf, &K, &zero, Hs_buf, &kb, 1, 1);
    for (int i = 0; i < kb; i++)
      for (int j = i + 1; j < kb; j++)
        Hs_buf[(size_t)i * kb + j] = Hs_buf[(size_t)j * kb + i] =
            0.5f * (Hs_buf[(size_t)i * kb + j] + Hs_buf[(size_t)j * kb + i]);
    lapack_int lwork = lewf, liwork = (lapack_int)w.eiwork.size(), info = 0;
    F77(ssyevd)("V", "L", &kb, Hs_buf, &kb, theta.data(), ewf, &lwork,
                w.eiwork.data(), &liwork, &info, 1, 1);
    if (info == 0) {
      F77(sgemm)("N", "N", &K, &kb, &kb, &one, X, &K, Hs_buf, &kb, &zero, Ys_buf, &K, 1, 1);
      memcpy(X, Ys_buf, (size_t)K * kb * sizeof(float));
      w.theta_top = theta[kb - 1];
    } else {
      w.have_basis = false;
    }
    w.prof[6] += thread_cpu() - tr0;
  }

  if (tight_lam > 0 && w.have_basis) {
    // lam_hi from shifted power steps on the top eigenvector of the last full
    // refresh, carried along. The shift by |most negative Ritz value| makes
    // lambda_max + s the dominant eigenvalue of W + s I (late in a run
    // |lambda_min| exceeds lambda_max). The Rayleigh quotient is a lower bound
    // on lambda_max, so it is padded; an underestimate only weakens the filter
    // for this iteration (the Ritz values above it are not damped), and the
    // theta_top >= lam_hi test below still forces a refresh.
    float *v = w.vtop.data(), *t = w.vtmp.data();
    const lapack_int inc = 1;
    const float sh = (float)(1.05 * std::max(0.0, -(double)w.evalsf[0]));
    double rho = 0;
    const int psteps = w.since_refresh == 0 ? std::max(tight_lam, 4) : tight_lam;
    for (int it = 0; it < psteps; it++) {
      F77(sgemv)("N", &K, &K, &one, Wf, &K, v, &inc, &zero, t, &inc, 1);
      double vt = 0, tt = 0;
      for (int i = 0; i < K; i++) {
        t[i] += sh * v[i];
        vt += (double)v[i] * t[i]; tt += (double)t[i] * t[i];
      }
      rho = vt - sh;   // Rayleigh quotient of W (v is a unit vector)
      const double nrm = sqrt(tt) + 1e-30;
      for (int i = 0; i < K; i++) v[i] = (float)(t[i] / nrm);
    }
    const double est = rho * 1.1 + 1e-3 * fabs(rho) + 1e-6;
    w.lam_hi = std::max(est, w.theta_top + 1e-3 * (fabs(w.theta_top) + 1e-6));
  }

  bool full = !w.have_basis || w.since_refresh >= refresh || w.theta_top >= w.lam_hi;
  // why this call refreshes (proj_fail_report), and which of the refresh's calls failed
  const char *full_why = !full ? "" : !w.have_basis ? "the first refresh" : w.since_refresh >= refresh
                         ? "a scheduled refresh" : "a refresh forced by the eigenvalue bound";
  const char *full_call = "ssytrd";
  if (full) { if (!w.have_basis || w.since_refresh >= refresh) w.ref_sched++; else w.ref_weyl++; }
  int nneg = 0;
  while (true) {
    if (full) {
      lapack_int lwork = lewf, liwork = (lapack_int)w.eiwork.size(),
                 info = 0;
      double tf0 = thread_cpu();
      memcpy(X, Wf, kk * sizeof(float));
      // The refresh (experiments/wil50_feasibility/speed/nov6_core, Nov 8):
      // ssyevd's three steps called one by one (ssytrd, sstedc, sormtr: the same
      // eigenvalues and vectors bit for bit), with the back-transformation applied
      // to the nneg + guard lowest eigenvectors and the top one only, which is all
      // the tracker reads; the other K - kb columns of ssyevd's 2 K^3 flops are
      // never formed (about a third of the refresh at K = 2117). Review E2 (Nov 9,
      // experiments/eigensolver/README.md) tried the selected eigenpairs by MRRR
      // (ssterf + sstemr) and by bisection + inverse iteration (sstebz + sstein) in
      // place of sstedc: on Accelerate both cost 4 to 14x sstedc's time, and ssytrd
      // is 67 to 80% of the refresh anyway, so the divide and conquer stays.
      {
        float *Zt = Ys_buf, *e = w.trd_e.data(), *tau = w.trd_tau.data();   // Ys_buf is in VRV, disjoint from ewf in T
        double tr = thread_cpu();
        F77(ssytrd)("L", &K, X, &K, theta.data(), e, tau, ewf, &lwork, &info, 1);
        w.rsp[0] += thread_cpu() - tr; tr = thread_cpu();
        if (info == 0) {
          full_call = "sstedc";
          // sstedc leaves the tridiagonal undefined when it fails: keep it for the QR algorithm
          memcpy(w.trd_d0.data(), theta.data(), (size_t)K * sizeof(float));
          memcpy(w.trd_e0.data(), e, (size_t)K * sizeof(float));
          F77(sstedc)("I", &K, theta.data(), e, Zt, &K, ewf, &lwork,
                      w.eiwork.data(), &liwork, &info, 1);
          if (info > 0) {
            // the same tridiagonal by implicit QR: the same eigenvalues (ascending) and vectors to rounding,
            // slower (it is the refresh's cheap third when it works), and what sstedc itself falls back on
            // for small blocks
            const lapack_int info_dc = info;
            memcpy(theta.data(), w.trd_d0.data(), (size_t)K * sizeof(float));
            memcpy(e, w.trd_e0.data(), (size_t)K * sizeof(float));
            full_call = "ssteqr (after sstedc failed)";
            F77(ssteqr)("I", &K, theta.data(), e, Zt, &K, ewf, &info, 1);
            dc_fallback_note("sstedc", "ssteqr", (long)info_dc, (long)K, (long)info);
          }
        }
        w.rsp[1] += thread_cpu() - tr; tr = thread_cpu();
        if (info == 0) {
          nneg = 0;
          while (nneg < K && theta[nneg] < 0) nneg++;
          kb = std::min<lapack_int>(K, nneg + guard);
          full_call = "sormtr";
          F77(sormtr)("L", "L", "N", &K, &kb, X, &K, tau, Zt, &K, ewf, &lwork, &info, 1, 1, 1);
          if (info == 0 && tight_lam > 0 && kb < K) {
            const lapack_int one_c = 1;
            full_call = "sormtr (top vector)";
            F77(sormtr)("L", "L", "N", &K, &one_c, X, &K, tau, Zt + (size_t)(K - 1) * K, &K,
                        ewf, &lwork, &info, 1, 1, 1);
          }
          w.rsp[2] += thread_cpu() - tr;
          if (info == 0) {
            if (tight_lam > 0) memcpy(w.vtop.data(), Zt + (size_t)(K - 1) * K, K * sizeof(float));
            memcpy(X, Zt, (size_t)kb * K * sizeof(float));
          }
        }
      }
      w.prof[5] += thread_cpu() - tf0; w.n_refresh++;
      if (info != 0) {
        proj_fail_report("proj_psd_subspace", full_call, (long)info, Win, Wf, (long)K, full_why);
        return false;
      }
      nneg = 0;
      while (nneg < K && theta[nneg] < 0) nneg++;
      kb = std::min<lapack_int>(K, nneg + guard);
      w.lam_hi = theta[K - 1] + 1e-6 * (fabs(theta[K - 1]) + fabs(theta[0]));
      w.since_refresh = 0;
      w.steps_since_grow = 1000;
      w.have_basis = true;
      break;
    }
    int eff_deg = degree;
    if (cheb_adapt == 1)
      eff_deg = (w.since_refresh < 10 || w.steps_since_grow < 5) ? degree : std::min(degree, 2);
    else if (cheb_adapt == 2)
      eff_deg = (w.since_refresh < 10 || w.steps_since_grow < 5) ? degree : 1;
    // Chebyshev filter: Y_{j+1} = 2 (W - c) Y_j / h - Y_{j-1}, Y_0 = X
    double ts0 = thread_cpu();
    float *Y = Ys_buf, *T = Ts_buf, *Yp = X;
    const float c = (float)(0.5 * (w.lam_hi + w.theta_top)),
                h = (float)(0.5 * (w.lam_hi - w.theta_top));
    const size_t nb = (size_t)K * kb;
    WY(Yp, T);
    double tc0 = thread_cpu();
    for (size_t t = 0; t < nb; t++) Y[t] = (T[t] - c * Yp[t]) / h;
    w.sp[4] += (thread_cpu() - tc0) * 1e3;
    for (int d = 2; d <= eff_deg; d++) {
      WY(Y, T);
      tc0 = thread_cpu();
      for (size_t t = 0; t < nb; t++) Yp[t] = 2 * (T[t] - c * Y[t]) / h - Yp[t];
      w.sp[4] += (thread_cpu() - tc0) * 1e3;
      std::swap(Y, Yp);
    }
    // Y now holds the filtered block (in y_buf or Xs); orthonormalize by one CholQR
    // pass (a second pass was measured not worth it: node_speed.md trim d, Nov 8)
    float *G = Hs_buf;
    bool ok = true;
    tc0 = thread_cpu();
    do {
      lapack_int info = 0;
      if (w.use_amx >= 2) {
        // G = Y'Y on AMX (symmetric, so row-major is column-major), Cholesky, then
        // Y <- Y R^-1 as an explicit inverse times Y on AMX (strtri is 1-3 ms)
        amx_gemm_tn(&w.amx, Y, Y, (int)kb, (int)kb, G);
        F77(spotrf)("U", &kb, G, &kb, &info, 1);
        if (info != 0) { ok = false; break; }
        F77(strtri)("U", "N", &kb, G, &kb, &info, 1, 1);
        if (info != 0) { ok = false; break; }
        for (int cc = 0; cc < kb; cc++)   // the strictly lower triangle (column-major) of the inverse is zero
          for (int r = cc + 1; r < kb; r++) G[(size_t)cc * kb + r] = 0;
        amx_gemm_ng(&w.amx, Y, (int)kb, G, (int)kb, (int)kb, Y);
      } else {
        F77(ssyrk)("U", "T", &kb, &K, &one, Y, &K, &zero, G, &kb, 1, 1);
        F77(spotrf)("U", &kb, G, &kb, &info, 1);
        if (info != 0) { ok = false; break; }
        F77(strsm)("R", "U", "N", "N", &K, &kb, &one, G, &kb, Y, &K, 1, 1, 1, 1);
      }
    } while (0);
    w.sp[5] += (thread_cpu() - tc0) * 1e3;
    if (!ok) { w.ref_fail++; full = true; full_why = "a refresh after the subspace step's Cholesky (spotrf or strtri) failed"; continue; }
    // Rayleigh-Ritz: H = Y' W Y, X = Y Q
    WY(Y, T);
    tc0 = thread_cpu();
    if (w.use_amx >= 2) amx_gemm_tn(&w.amx, NULL, T, (int)kb, (int)kb, G);   // Y's tiles are the last product's
    else F77(sgemm)("T", "N", &kb, &kb, &K, &one, Y, &K, T, &K, &zero, G, &kb, 1, 1);
    for (int i = 0; i < kb; i++)
      for (int j = i + 1; j < kb; j++)
        G[(size_t)i * kb + j] = G[(size_t)j * kb + i] =
            0.5f * (G[(size_t)i * kb + j] + G[(size_t)j * kb + i]);
    w.sp[6] += (thread_cpu() - tc0) * 1e3; tc0 = thread_cpu();
    {
      lapack_int lwork = lewf, liwork = (lapack_int)w.eiwork.size(),
                 info = 0;
      F77(ssyevd)("V", "L", &kb, G, &kb, theta.data(), ewf, &lwork,
                  w.eiwork.data(), &liwork, &info, 1, 1);
      if (info != 0) { w.ref_fail++; full = true; full_why = "a refresh after the subspace step's ssyevd failed"; continue; }
    }
    w.sp[7] += (thread_cpu() - tc0) * 1e3; tc0 = thread_cpu();
    float *Xn = (Y == X) ? T : X;
    if (w.use_amx >= 2) amx_gemm_ng(&w.amx, Y, (int)kb, G, (int)kb, (int)kb, Xn);
    else F77(sgemm)("N", "N", &K, &kb, &kb, &one, Y, &K, G, &kb, &zero, Xn, &K, 1, 1);
    if (Xn != X) memcpy(X, Xn, nb * sizeof(float));
    w.sp[8] += (thread_cpu() - tc0) * 1e3;
    nneg = 0;
    while (nneg < kb && theta[nneg] < 0) nneg++;
    w.prof[6] += thread_cpu() - ts0;
    w.since_refresh++; w.steps_since_grow++; w.n_sub++; w.sum_kb += kb; w.sum_nneg += nneg;
    w.theta_top = theta[kb - 1];
    if (nneg > kb - (guard + 1) / 2) {
      // block too small: the negative count grew into the guard. Rather than
      // a full refresh, append `guard` fresh pseudo-random vectors (a
      // deterministic LCG, so runs stay reproducible); the next filter and
      // CholQR2 orthonormalize them against the block and the next
      // Rayleigh-Ritz gives them Ritz values. A full ssyevd runs only when
      // the block cannot grow.
      lapack_int add = std::min<lapack_int>(guard, K - kb);
      if (add <= 0) { w.ref_small++; full = true; continue; }
      float *xn = X + (size_t)kb * K;
      for (size_t t = 0; t < (size_t)add * K; t++) {
        w.grow_seed = w.grow_seed * 1664525u + 1013904223u;
        xn[t] = (float)((w.grow_seed >> 8) & 0xffffu) / 65536.0f - 0.5f;
      }
      kb += add;
      w.n_grow++;
      w.steps_since_grow = 0;
    } else {
      kb = std::min<lapack_int>(kb, nneg + guard);   // keep the lowest Ritz vectors
    }
    break;
  }
  w.kb = kb;
  if (full) w.theta_top = theta[kb - 1];
  *npos = K - nneg;

  // R = W - sum_{theta<0} theta x x'. The rank-nneg term is formed in fp32
  // (ssyrk on the fp32 eigenvectors, which is their precision anyway) and added
  // to W in fp64, except on certificate iterations, which keep dsyrk
  // (node_speed.md trim b, speed/r32_noncert; unconditional since Nov 9). The certificate multiplier
  // Zc = Z + beta (Y - VRV') reads its own iteration's R and no earlier one
  // (V'ZcV = beta (W - R)), so only certificate iterations need W - R =
  // -fl64(FF') negative semidefinite; elsewhere R is just the ADMM step.
  double tr0 = thread_cpu();
  lapack_int k = nneg;
  if (!cert_step && k > 0) {   // fp32 except on certificate iterations (speed/r32_noncert)
    float *Ff = Hs_buf, *Rf = Ts_buf;   // disjoint (VRV vs T), free after filter step
    for (int i = 0; i < nneg; i++) {
      const float sq = (float)sqrt(-(double)theta[i]);
      const float *x = X + (size_t)i * K;
      float *f = Ff + (size_t)i * K;
      for (int r = 0; r < K; r++) f[r] = sq * x[r];
    }
    w.sp[9] += (thread_cpu() - tr0) * 1e3; tr0 = thread_cpu();
    F77(ssyrk)("L", "N", &K, &k, &one, Ff, &K, &zero, Rf, &K, 1, 1);
    w.sp[10] += (thread_cpu() - tr0) * 1e3; tr0 = thread_cpu();
    // lower triangle (column-major) of Rf holds F F'; R = W + it, both triangles (safe for Rout == Win)
    for (int c = 0; c < K; c++) {
      const float *rc = Rf + (size_t)c * K;
      Rout[(size_t)c * K + c] = Win[(size_t)c * K + c] + rc[c];
      for (int r = c + 1; r < K; r++) {
        const double v = Win[(size_t)c * K + r] + rc[r];
        Rout[(size_t)c * K + r] = v; Rout[(size_t)r * K + c] = v;
      }
    }
    w.sp[11] += (thread_cpu() - tr0) * 1e3;
    w.prof[7] += thread_cpu() - tr0;
    return true;
  }
  double *F = F_buf;
  for (int i = 0; i < nneg; i++) {
    double sq = sqrt(-(double)theta[i]);
    const float *x = X + (size_t)i * K;
    double *f = F + (size_t)i * K;
    for (int r = 0; r < K; r++) f[r] = sq * x[r];
  }
  if (Rout != Win) memcpy(Rout, Win, kk * sizeof(double));
  w.sp[9] += (thread_cpu() - tr0) * 1e3; tr0 = thread_cpu();
  const double done = 1;
  if (k > 0) F77(dsyrk)("L", "N", &K, &k, &done, F, &K, &done, Rout, &K, 1, 1);
  w.sp[10] += (thread_cpu() - tr0) * 1e3; tr0 = thread_cpu();
  for (int c = 0; c < K; c++)
    for (int r = c + 1; r < K; r++) Rout[(size_t)r * K + c] = Rout[(size_t)c * K + r];
  w.sp[11] += (thread_cpu() - tr0) * 1e3;
  w.prof[7] += thread_cpu() - tr0;
  return true;
}

/*
 Certificate. Given a symmetric multiplier Zm (scaled units) with
 V'Zm V (approximately) negative semidefinite, return a certified lower
 bound on the subproblem (unscaled, shift excluded), or -HUGE_VAL when
 the semidefiniteness check fails. Uses w.T, w.W, w.W2.
*/
struct CertInfo {
  double margin;             // total safety margin subtracted
  double sdp_penalty;        // its semidefinite part, (m+1) * scale * lambda bound
  bool chol_ok;
  double poly_reduce, poly;  // diagnostics (unscaled)
  double lam = HUGE_VAL;     // the rigorous lambda_max bound used (scaled units)
  double margin_poly = 0;    // the margin's rounding terms (polyhedral part and L), without sdp_penalty
};

/*
 The certificate's two parts, so that the polyhedral value can be evaluated
 alone (DNN_CORE_LAZYCERT: it is an upper bound on the certified value, since
 the semidefinite penalty is never negative). certify() below calls both in
 the order it always did, so its result is unchanged bit for bit.
*/
// lambda_max(V'ZmV) <= lam, by Cholesky of delta I - S (Rump 2006: if
// floating-point Cholesky of A - cI succeeds, A is positive definite).
// Sets ci.lam, ci.sdp_penalty and ci.chol_ok; false when no shift up to 1e-3
// relative passes. Uses w.T, w.W, w.W2.
static bool cert_lam(Work &w, const double *Zm, double scale, CertInfo &ci)
{
  const int m = w.m, n1 = w.n1;
  const lapack_int K = w.K;
  ci.chol_ok = false;
  ci.sdp_penalty = 0;
  double *S = w.W.data();
  forward(w, Zm, S, NULL, 0, NULL, true);
  // (1 + 1e-8): rounding of the sums of squares, with room for any m that fits in memory
  double znorm = sqrt(dot4(Zm, Zm, (size_t)n1 * n1)) * (1 + 1e-8);
  double snorm = sqrt(dot4(S, S, (size_t)K * K)) * (1 + 1e-8);
  // try delta = rel * ||S||_F, starting a decade below the last value that
  // worked and growing tenfold, up to 1e-3 (single-precision eigenvectors
  // typically need ~1e-7, double ~1e-13). Review E6 (Nov 9) proposed trying
  // the last value first: measured, the bounds come out identical and the
  // certificate time does not move, since a failing dpotrf stops at its first
  // non-positive pivot; the decade-below probe keeps the shift tight.
  double lam = HUGE_VAL;
  // (an integer exponent: repeated *= 10 can overshoot 1e-3 and skip the last try)
  int e = (int)floor(log10(std::max(1e-14, w.delta_rel / 10)) + 0.5);
  double *A = w.T.data();   // forward() above is done with w.T; n1^2 > K^2
  for (e = std::max(e, -14); e <= -3 && lam == HUGE_VAL; e++) {
    const double rel = pow(10.0, e);
    double delta = rel * snorm + 1e-14 * znorm + 1e-300;
    long double tr = 0;
    double maxdiag = 0;
    for (size_t i = 0; i < (size_t)K * K; i++) A[i] = -S[i];
    for (int i = 0; i < K; i++) {
      A[(size_t)i * K + i] += delta;
      tr += A[(size_t)i * K + i];
      maxdiag = std::max(maxdiag, fabs(A[(size_t)i * K + i]));
    }
    lapack_int info = 0;
    F77(dpotrf)("L", &K, A, &K, &info, 1);
    if (info != 0) continue;
    double g = (K + 1) * U_ROUND / (1 - (K + 1) * U_ROUND);
    // c >= g/(1-g) * trace(A + cI): solve for c, generously rounded up
    double trA = (double)tr * (1 + 1e-12) + 1e-300;
    // 1.25: slack for LAPACK/OpenBLAS scaling by a reciprocal instead of dividing
    double c = (g / (1 - g)) * trA / (1 - K * g / (1 - g)) * 1.25
               + 4.0 * K * (2.0 * (K + 1) + maxdiag) * DBL_TRUE_MIN;
    lam = delta + c + U_ROUND * maxdiag;
    w.delta_rel = rel;
  }
  if (lam == HUGE_VAL) return false;
  ci.chol_ok = true;
  // error of the computed transform against an exact orthonormal V
  lam += 64.0 * m * U_ROUND * znorm;
  ci.lam = lam;
  ci.sdp_penalty = (m + 1) * scale * lam;
  return true;
}

// The polyhedral part on M = L + scale * Zm (unscaled): the minimum over P
// (box or Gilmore-Lawler) and, in ci.margin_poly, the rounding terms of the
// margin that do not depend on the semidefinite part. Returns the value val
// (not yet reduced by any margin); -HUGE_VAL only on a non-finite value.
double maxabs_of(const double *x, size_t n);   // below

static double cert_poly(Work &w, const double *Zm, double scale, double sumabsL, int poly,
                        int inner_lap, double exact_above, double exact_below, CertInfo &ci)
{
  const int m = w.m, n1 = w.n1;
  ci.poly_reduce = ci.poly = -HUGE_VAL;
  ci.margin_poly = 0;
  const double *L = w.L.data();
  long double absM = 0;
  long double m00 = L[0] + scale * Zm[0];
  long double val = 0;
  if (poly == DNN_POLY_BOX) {
    for (int r = 0; r < n1; r++) {
      const double *lr = L + (size_t)r * n1, *zr = Zm + (size_t)r * n1;
      int i = (r - 1) / m, j = (r - 1) % m;
      for (int c = 0; c < n1; c++) {
        if (r == 0 && c == 0) continue;
        if (r > 0 && c > 0) {
          int k = (c - 1) / m, l = (c - 1) % m;
          if ((k == i) != (l == j)) continue;   // gangster
        }
        // eliminated assignments: Y is zero there in every solution
        if ((r > 0 && w.elim && w.elim[r - 1]) || (c > 0 && w.elim && w.elim[c - 1])) continue;
        double x = lr[c] + scale * zr[c];
        absM += fabs(x);
        if (x < 0) val += x;
      }
    }
    val += m00;
    ci.poly_reduce = ci.poly = (double)val;
  } else {
    // Gilmore-Lawler on M: inner LAPs per row (ij), outer LAP on c
    double *sub = w.sub.data(), *cm = w.cmat.data();
    bool exact = inner_lap == DNN_LAP_EXACT;
    // Eliminated assignments get a penalty P in the inner and outer LAPs. Any
    // P is valid: permutations of the node never use them, so changing their
    // costs changes no feasible objective. P >= 4 (m+1) max|M| keeps them out of
    // the LAP solutions whenever a feasible alternative exists, and is counted
    // in absM like any other entry, so the margin stays rigorous.
    double pen = 0;
    if (w.elim) {
      // P = 4 (m+1) (max|L| + scale max|Zm|) >= 4 (m+1) max|M| (review E7, Nov 9):
      // max|L| is known once per objective (w.maxL_cert, the cut term's bound
      // added under CP-ADMM), so only Zm is read here, a plain max pass in
      // place of a pass forming every entry of M
      pen = 4.0 * (m + 1) * (w.maxL_cert + scale * maxabs_of(Zm, (size_t)n1 * n1));
    }
    for (int pass = 0; pass < 2; pass++) {
      absM = 0;
      for (int i = 0; i < m; i++)
        for (int j = 0; j < m; j++) {
          int r = 1 + i * m + j;
          const double *lr = L + (size_t)r * n1, *zr = Zm + (size_t)r * n1;
          // sub = M_(ij),(kl) for k != i, l != j, as (m-1) x (m-1)
          int kk = 0;
          for (int k = 0; k < m; k++) {
            if (k == i) continue;
            int cb = 1 + k * m, ss = 0;
            for (int l = 0; l < m; l++) {
              if (l == j) continue;
              double x = lr[cb + l] + scale * zr[cb + l];
              if (w.elim && w.elim[k * m + l]) x += pen;
              sub[kk * (m - 1) + ss++] = x;
              absM += fabs(x);
            }
            kk++;
          }
          long double inner = 0;
          if (m > 1)
            inner = exact ? w.hung.solve(m - 1, sub, m - 1)
                          : lap_reduce(m - 1, sub, m - 1, w.colmin.data());
          // the two arrow entries M_(ij),0 and M_0,(ij) separately: equal (and the
          // sums below exactly those of 2 M_(ij),0) when M is symmetric, and a valid
          // row-by-row evaluation of <M, yy'> when it is symmetric to rounding only
          // (no symmetrisation pass after the transforms)
          const double d0 = lr[0] + scale * zr[0], d0t = L[r] + scale * Zm[r], dd = lr[r] + scale * zr[r];
          absM += fabs(d0) + fabs(d0t) + fabs(dd) + fabsl(inner);
          cm[i * m + j] = (double)((long double)d0 + d0t + dd + inner);
          if (w.elim && w.elim[i * m + j]) {
            cm[i * m + j] += pen;
            absM += pen;
          }
        }
      val = m00 + w.hung.solve(m, cm, m);
      if (pass == 0 && !exact) ci.poly_reduce = (double)val;
      if (exact || inner_lap != DNN_LAP_AUTO || (double)val <= exact_above ||
          (double)val > exact_below)
        break;
      exact = true;   // AUTO: close to the cutoff, redo with exact inner LAPs
    }
    ci.poly = (double)val;
    for (int t = 0; t < m * m; t++) absM += fabs(cm[t]);
    if (w.want_red) {
      // reduced costs of the outer LAP with the dual-repaired potentials that
      // gave val: v_j = min_i (cm_ij - u_i), r_ij = cm_ij - u_i - v_j >= 0, so
      // that every permutation with sigma(i) = j has polyhedral value at least
      // val + r_ij. Less a rounding allowance for the two subtractions.
      const double *u = w.hung.u.data() + 1;
      w.red.resize((size_t)m * m);
      for (int j = 0; j < m; j++) {
        double vj = HUGE_VAL;
        for (int i = 0; i < m; i++) vj = std::min(vj, cm[i * m + j] - u[i]);
        for (int i = 0; i < m; i++) {
          double c = cm[i * m + j];
          w.red[i * m + j] = ((c - u[i]) - vj)
                             - 4 * U_ROUND * (fabs(c) + fabs(u[i]) + fabs(vj));
        }
      }
    }
  }
  absM += fabsl(m00);
  // summation and rounding errors of the polyhedral part and objective rounding;
  // (m + 2) u sum|L|: rounding of L itself and of cancellations in a row
  ci.margin_poly = 8.0 * (m + 2) * U_ROUND * (double)absM + (m + 2) * U_ROUND * sumabsL;
  if (!std::isfinite((double)val) || !std::isfinite(ci.margin_poly)) return -HUGE_VAL;
  return (double)val;
}

double certify(Work &w, const double *Zm, double scale, double sumabsL, int poly,
               int inner_lap, double exact_above, double exact_below, CertInfo &ci)
{
  ci.chol_ok = false;
  ci.margin = ci.sdp_penalty = 0;
  ci.poly_reduce = ci.poly = -HUGE_VAL;
  if (!cert_lam(w, Zm, scale, ci)) return -HUGE_VAL;
  const double val = cert_poly(w, Zm, scale, sumabsL, poly, inner_lap, exact_above, exact_below, ci);
  // the semidefinite term is added last, as before the split: the same sum, bit for bit
  double margin = ci.margin_poly + ci.sdp_penalty;
  ci.margin = margin;
  // a NaN or infinity anywhere (OpenBLAS's Cholesky accepts NaN) certifies nothing
  if (!std::isfinite(ci.lam) || !std::isfinite(val) || !std::isfinite(margin))
    return -HUGE_VAL;
  return val - margin;
}

// Shared integer certificate for a CP iterate and a frozen-pool exit.
// Keep shift and the cut constant separate until the directed sum.
struct RCBuilder {
  const DNNParams &par;
  const MAT *A, *B, *C;
  double cutoff;
  double high = -HUGE_VAL; // fresh GL history local to this CP call

  bool pack_rc(const std::vector<double> &objective, const double *Zc, double scale,
               double shift, double hsum, double assembly_error, int m, const CertInfo &ci,
               RCCertificate &out, RCBound *search) const;
  bool cp_certificate(Work &w, DNNYCuts &cuts, const double *Zc, double scale, double beta,
                      double shift, double sumabsL, RCCertificate &out, RCBound *search,
                      RCProbe *probe = nullptr);
};

bool RCBuilder::pack_rc(const std::vector<double> &objective, const double *Zc, double scale,
                        double shift, double hsum, double assembly_error, int m, const CertInfo &ci,
                        RCCertificate &out, RCBound *search) const
{
  // Every selected entry has coefficient +1. Include the full rounding
  // and spectral margin, subtract one further objective unit and round
  // down. Publish only a complete, range-checked residual.
  LowerSum base;
  base.add(shift);
  base.add(-hsum);
  base.add(-ci.margin);
  if (assembly_error) base.add(-assembly_error);
  base.add(-1);
  const double b = floor(base.lower());
  if (!std::isfinite(b) || fabs(b) > RCCertificate::limit) return false;
  // Stream only into a caller-owned search. No pointer into Work can outlive this call.
  if (search && par.rc_compact) {
    if (!search->init_packed(m, objective, Zc, scale, (long long)b, ci.poly, par.rc_auto_scale,
                             A, B, C, shift, cutoff, &out.scale)) return false;
  } else if (!out.pack(objective, Zc, scale, par.rc_auto_scale)) return false;
  out.m = m;
  out.offset = (long long)b;
  out.poly = ci.poly;
  return !search || par.rc_compact || search->init(out, A, B, C, shift, cutoff);
}

// One fresh check during CP or at handover. In particular, do not reuse the
// margin of a running best, lazy check or pre-extrapolation iterate.
// Any multiplier is valid with its own SDP penalty and any nonnegative
// cut weights. Rebuild the objective and use them together in certify().
bool RCBuilder::cp_certificate(Work &w, DNNYCuts &cuts, const double *Zc, double scale, double beta,
                               double shift, double sumabsL, RCCertificate &out, RCBound *search,
                               RCProbe *probe)
{
  const size_t count = (size_t)w.n1 * w.n1;
  std::fill(w.VRV.begin(), w.VRV.end(), 0.0);
  double abs_add = 0, hsum = 0;
  if (!cuts.cert_term(scale, beta, w.VRV.data(), abs_add, hsum) ||
      !std::isfinite(hsum) || !std::isfinite(abs_add)) return false;
  const double add_max = maxabs_of(w.VRV.data(), count);
  for (size_t k = 0; k < count; ++k) w.VRV[k] += w.L[k];
  sumabsL += abs_add + add_max;
  const double saved_maxL = w.maxL_cert;
  w.maxL_cert = saved_maxL + add_max;
  CertInfo ci;
  std::swap(w.L, w.VRV);
  const double lb = certify(w, Zc, scale, sumabsL, DNN_POLY_GL, DNN_LAP_EXACT, 0, 0, ci);
  std::swap(w.L, w.VRV);
  w.maxL_cert = saved_maxL;
  if (!ci.chol_ok || !std::isfinite(lb) || !(ci.margin >= 0)) return false;

  if (probe) {
    probe->gl = nextafter(nextafter(lb - hsum, -HUGE_VAL) + shift, -HUGE_VAL);
    if (par.rc_probe_late) {
      probe->skip = par.rc_policy.after_gl(cutoff, probe->gl, high);
      if (probe->skip) return false;
    }
  }
  return pack_rc(w.VRV, Zc, scale, shift, hsum, 0, w.m, ci, out, search);
}

// whether some permutation avoids every eliminated assignment (elim is m x m,
// 1 = forbidden): augmenting paths (Kuhn), O(m^3)
static bool augment(const unsigned char *elim, int m, int i, std::vector<int> &match,
                    std::vector<char> &seen)
{
  for (int j = 0; j < m; j++) {
    if (elim[i * m + j] || seen[j]) continue;
    seen[j] = 1;
    if (match[j] < 0 || augment(elim, m, match[j], match, seen)) { match[j] = i; return true; }
  }
  return false;
}

bool has_perfect_matching(const unsigned char *elim, int m)
{
  std::vector<int> match(m, -1);
  for (int i = 0; i < m; i++) {
    std::vector<char> seen(m, 0);
    if (!augment(elim, m, i, match, seen)) return false;
  }
  return true;
}

// largest |x[t]|
double maxabs_of(const double *x, size_t n)
{
  double mx = 0;
  for (size_t t = 0; t < n; t++) mx = std::max(mx, fabs(x[t]));
  return mx;
}

// optimum for m <= 1 (the relaxation needs m >= 2), plus shift: the value
// rounded to nearest, and a lower bound on it (LowerSum: a product cancelling
// against c or the shift can lose more than an ulp of the result)
double trivial_value(const MAT *A, const MAT *B, const MAT *C, int m, double shift,
                     double &lower)
{
  LowerSum s;
  s.add(shift);
  if (m == 1) {
    s.add_product(A->me[0][0], B->me[0][0]);
    s.add(C->me[0][0]);
  }
  lower = s.lower();
  return (double)s.sum;
}

} // namespace

/*
 Warm start of a child from its parent's multiplier Z: the child fixes the
 parent's facility i to location j (parent-local indices). Lifted indices
 of the child map to the parent's with row i and column j removed; the
 child's index 0 (the constant 1) stands for the parent's 0 and (ij)
 together, since x_ij = 1 in the child, so Z is mapped like the objective
 (<Z, Y> is the same for every permutation of the child). Z is always
 carried over; ymode (QAP_DNN_WARM_Y) says whether Y is too: 0 no (the
 child's Y starts from scratch), 1 the parent's Y restricted to the child's
 indices, 2 (the default) the parent's Y conditioned on x_ij = 1. Early
 tests favoured Z alone; the conditioned Y won once the rest of the recipe
 was in place (experiments/wil50_feasibility/warm_y).
*/
bool dnn_warm_child(const DNNWarm &par, int i, int j, DNNWarm &child, int ymode)
{
  const int m = par.m, mc = m - 1;
  if (m < 3 || i < 0 || i >= m || j < 0 || j >= m ||
      par.Z.size() != (size_t)(m * m + 1) * (m * m + 1))
    return false;
  const int n1 = m * m + 1, nc = mc * mc + 1;
  std::vector<int> map(nc);   // child lifted index -> parent lifted index
  map[0] = 0;
  for (int k = 0, kc = 0; k < m; k++) {
    if (k == i) continue;
    for (int l = 0, lc = 0; l < m; l++) {
      if (l == j) continue;
      map[1 + kc * mc + lc] = 1 + k * m + l;
      lc++;
    }
    kc++;
  }
  const int r = 1 + i * m + j;
  const double *Z = par.Z.data();
  child.m = mc;
  child.scale = par.scale;
  child.Z.assign((size_t)nc * nc, 0);
  for (int a = 1; a < nc; a++) {
    int pa = map[a];
    for (int b = 1; b < nc; b++) child.Z[(size_t)a * nc + b] = Z[(size_t)pa * n1 + map[b]];
    child.Z[a] = child.Z[(size_t)a * nc] = Z[pa] + Z[(size_t)r * n1 + pa];
  }
  child.Z[0] = Z[0] + 2 * Z[r] + Z[(size_t)r * n1 + r];
  child.Y.clear();
  if (ymode > 0) {
    // the parent's final primal iterate, for a full-state start (ymode 1:
    // restricted; ymode 2: conditioned on x_ij = 1). Both keep the child's
    // gangster zeros (they are the parent's) and the box; the child's Y-step
    // reimposes both at its first iteration anyway.
    if (par.Y.size() != (size_t)n1 * n1) return false;
    const double *Y = par.Y.data();
    auto clip = [](double v) { return v < 0 ? 0.0 : (v > 1 ? 1.0 : v); };
    child.Y.assign((size_t)nc * nc, 0);
    child.Y[0] = 1;
    if (ymode == 1) {
      for (int a = 1; a < nc; a++) {
        const int pa = map[a];
        child.Y[a] = child.Y[(size_t)a * nc] = clip(Y[pa]);
        for (int b = 1; b < nc; b++) child.Y[(size_t)a * nc + b] = clip(Y[(size_t)pa * n1 + map[b]]);
      }
    } else {
      const double xr = Y[(size_t)r * n1 + r];
      std::vector<double> q(nc, 0);
      for (int a = 1; a < nc; a++) {
        const int pa = map[a];
        q[a] = xr >= 0.05 ? clip(Y[(size_t)r * n1 + pa] / xr) : clip(Y[pa]);
        child.Y[a] = child.Y[(size_t)a * nc] = child.Y[(size_t)a * nc + a] = q[a];
      }
      for (int a = 1; a < nc; a++) {
        const double da = Y[(size_t)map[a] * n1 + map[a]];
        for (int b = 1; b < nc; b++) {
          if (b == a) continue;
          const double db = Y[(size_t)map[b] * n1 + map[b]];
          const double den = da * db;
          child.Y[(size_t)a * nc + b] = den > 1e-12
              ? clip(Y[(size_t)map[a] * n1 + map[b]] * sqrt(q[a] * q[b] / den)) : 0.0;
        }
      }
    }
  }
  return true;
}

bool dnn_warm_write_bin(const char *path, const DNNWarm &d, int bits)
{
  const size_t n1 = (size_t)d.m * d.m + 1;
  if (!path || d.m < 1 || d.Z.size() != n1 * n1 || !(d.scale > 0)) return false;
  if (bits != 32 && bits != 64) bits = 32;
  const int hasY = (d.Y.size() == n1 * n1) ? 1 : 0;
  FILE *f = fopen(path, "wb");
  if (!f) return false;
  struct { unsigned int magic; int bits, m, hasY; double scale; } hdr = { 0x44575331u, bits, d.m, hasY, d.scale };
  bool ok = (fwrite(&hdr, sizeof hdr, 1, f) == 1);
  const int nm = hasY ? 2 : 1;
  if (ok && bits == 64) {
    for (int pass = 0; pass < nm && ok; pass++) {
      const std::vector<double> &M = pass == 0 ? d.Z : d.Y;
      ok = (fwrite(M.data(), sizeof(double), n1 * n1, f) == n1 * n1);
    }
  } else if (ok) {
    std::vector<float> row(n1);
    for (int pass = 0; pass < nm && ok; pass++) {
      const std::vector<double> &M = pass == 0 ? d.Z : d.Y;
      for (size_t i = 0; i < n1 && ok; i++) {
        const size_t cnt = n1 - i;
        for (size_t k = 0; k < cnt; k++) row[k] = (float)M[i * n1 + i + k];
        ok = (fwrite(row.data(), sizeof(float), cnt, f) == cnt);
      }
    }
  }
  if (fclose(f) != 0) ok = false;
  if (!ok) remove(path);
  return ok;
}

bool dnn_warm_read_bin(const char *path, DNNWarm &d)
{
  if (!path) return false;
  FILE *f = fopen(path, "rb");
  if (!f) return false;
  struct { unsigned int magic; int bits, m, hasY; double scale; } hdr;
  bool ok = (fread(&hdr, sizeof hdr, 1, f) == 1) &&
            hdr.magic == 0x44575331u && (hdr.bits == 32 || hdr.bits == 64) &&
            hdr.m >= 1 && hdr.m <= 1000 && (hdr.hasY == 0 || hdr.hasY == 1) && hdr.scale > 0;
  if (ok) {
    const size_t n1 = (size_t)hdr.m * hdr.m + 1;
    d.m = hdr.m;
    d.scale = hdr.scale;
    d.Z.assign(n1 * n1, 0.0);
    if (hdr.hasY) d.Y.assign(n1 * n1, 0.0); else d.Y.clear();
    const int nm = hdr.hasY ? 2 : 1;
    if (hdr.bits == 64) {
      for (int pass = 0; pass < nm && ok; pass++) {
        std::vector<double> &M = pass == 0 ? d.Z : d.Y;
        ok = (fread(M.data(), sizeof(double), n1 * n1, f) == n1 * n1);
      }
    } else {
      std::vector<float> row(n1);
      for (int pass = 0; pass < nm && ok; pass++) {
        std::vector<double> &M = pass == 0 ? d.Z : d.Y;
        for (size_t i = 0; i < n1 && ok; i++) {
          const size_t cnt = n1 - i;
          ok = (fread(row.data(), sizeof(float), cnt, f) == cnt);
          for (size_t k = 0; k < cnt; k++) M[i * n1 + i + k] = M[(i + k) * n1 + i] = (double)row[k];
        }
      }
    }
  }
  fclose(f);
  return ok;
}

/*
 dnn.beta_sched (DNN_BETA_SCHED; experiments/wil50_feasibility/speed/beta_sched):
 the ADMM penalty by call. Unset, beta is par.beta * m/3 for the whole call.
 beta changes only at the top of an iteration whose R-step runs a scheduled
 full eigendecomposition (subspace mode; every iteration in the exact modes),
 and never after iteration 200: the tracker restarts from a full ssyevd of
 the jumped W, and the give-up rule sees a stationary iteration. Z is the
 unscaled multiplier (Y-step Pi_P(VRV' - (L/scale + Z)/beta), R-step
 P_psd(V'(Y + Z/beta)V), Z-step Z += gamma beta (Y - VRV')), so nothing is
 rescaled when beta changes: the fixed points do not depend on beta, a
 child's mapped Z is beta-free, and the certificate multiplier
 Z' = Z + beta (Y - VRV') satisfies V'Z'V = beta (W - R) <= 0 for the beta of
 its own iteration (W, the steps and Z' all use it). Comma-separated:
   two,f=F,t=T  beta = F * base until the first scheduled refresh at or
       after iteration T, then base
   w=FW       warm-started calls instead run at FW * base throughout (no
              change), cold ones as `two` says; `w=FW` alone leaves cold
              calls at base. Measured: two,f=1.6667,t=60,w=0.7 (cold
              0.5 -> 0.3 m/3, warm 0.21 m/3; experiments/wil50_feasibility/
              speed/beta_sched); on 24 warm children w=0.25 needs 40% fewer
              iterations than 0.7 (speed/nov6_admm)
   wc=FC      the warm-started solve of a cut phase (par.cut_round 1) runs
              at FC * base instead of w's factor, so that children and cut
              phases can differ (unset: w for both). A pooled child carries a
              cut term too (par.L_add) but is a child: it takes w (until
              Nov 6 it took wc, which made the laptop's wlowc arm identical
              to fast; pipeline_ab/README.md)
 Any other token is an error. The residual-balancing kind (rb) and the keys
 f2, force, freeze and nodes were removed on Dec 3, 2026 (set by no recipe).
 Read at every call (tests set and unset it within a process).
*/
struct BetaSched {
  int kind = 0;          // 0 off, 1 two-phase, 3 fixed (set per call: w)
  double f = 1, w = 0, wc = 0;   // wc: w for the warm solve of a cut phase
  int t = 60;
  static const int freeze = 200;   // no change after this iteration
  explicit BetaSched(const char *e)   // dnn.beta_sched: default w=0.36, the record recipe's warm-child beta; "" turns it off
  {
    if (!*e) return;
    std::string s = e;
    for (size_t pos = 0; pos <= s.size();) {
      size_t end = s.find(',', pos);
      if (end == std::string::npos) end = s.size();
      const std::string tok = s.substr(pos, end - pos);
      pos = end + 1;
      if (tok.empty()) continue;
      const size_t eq = tok.find('=');
      const std::string k = tok.substr(0, eq), v = eq == std::string::npos ? "" : tok.substr(eq + 1);
      if (tok == "two") kind = 1;
      else if (eq != std::string::npos && k == "f") f = atof(v.c_str());
      else if (eq != std::string::npos && k == "t") t = atoi(v.c_str());
      else if (eq != std::string::npos && k == "w") w = atof(v.c_str());
      else if (eq != std::string::npos && k == "wc") wc = atof(v.c_str());
      else {
        fprintf(stderr, "dnn.beta_sched: unknown token '%s' in '%s' (two, f=, t=, w=, wc=; rb, f2, force, freeze "
                "and nodes were removed on Dec 3, 2026)\n", tok.c_str(), e);
        exit(2);
      }
    }
    if (!(f > 0) || !(w >= 0) || !(wc >= 0)) kind = 0, w = 0, wc = 0;
  }
};

void dnn_check_params(const DNNParams &par)
{
  BetaSched bs(par.beta_sched ? par.beta_sched : setting_s("dnn.beta_sched"));   // exits 2 on a bad token
  (void)bs;
}

DNNResult dnn_bound(const MAT *A, const MAT *B, const MAT *C, double shift,
                    double cutoff, const DNNParams &par, const DNNWarm *start,
                    DNNWarm *save)
{
  DNNResult res;
  RCBuilder builder{par, A, B, C, cutoff};
  if (par.rc_out) *par.rc_out = RCCertificate();
  res.lb = -HUGE_VAL; res.primal = HUGE_VAL; res.status = DNN_ERROR;
  res.iterations = 0; res.cpu = 0; res.certificates = 0; res.cert_failures = 0;
  res.refinements = 0;
  res.margin = 0;
  double t0 = thread_cpu();

  if (!A || !B || !C || A->m != A->n || B->m != A->m || B->n != A->m ||
      C->m != A->m || C->n != A->m)
    return res;
  const int m = A->m;
  if (par.elim && !has_perfect_matching(par.elim, m)) {
    // no permutation avoids the eliminated assignments: no feasible completion
    res.lb = res.primal = HUGE_VAL;
    res.status = DNN_FATHOMED;
    res.cpu = thread_cpu() - t0;
    return res;
  }
  if (m <= 1) {
    res.primal = trivial_value(A, B, C, m, shift, res.lb);
    res.status = res.lb > cutoff ? DNN_FATHOMED : DNN_CONVERGED;
    res.cpu = thread_cpu() - t0;
    return res;
  }

  Work w;
  const bool slim_sub = (par.eig_mode == DNN_EIG_SUBSPACE);
  w.alloc(m, slim_sub);
  w.elim = par.elim;
  if (par.elim)
    for (int a = 0; a < m * m; a++) if (par.elim[a]) w.elim_idx.push_back(1 + a);
  if (par.eig_mode == DNN_EIG_SINGLE) w.alloc_single();
  if (par.eig_mode == DNN_EIG_SUBSPACE) {
    w.alloc_subspace(par.tight_lam);
    if (par.warm_basis && start && start->K == w.K && start->kb > 0 && start->kb <= w.K &&
        start->Xs.size() >= (size_t)w.K * start->kb) {
      memcpy(w.Xs.data(), start->Xs.data(), (size_t)w.K * start->kb * sizeof(float));
      w.kb = start->kb;
      w.theta_top = start->theta_top;
      w.lam_hi = start->lam_hi;
      w.evalsf[0] = (float)start->eval0;
      if (start->vtop.size() == (size_t)w.K) w.vtop = start->vtop;
      w.have_basis = true;
      w.basis_recal = true;
      w.since_refresh = 0;
    }
  }
  const int n1 = w.n1;

  // lifted objective, symmetrized: L_(ij),(kl) = (a_ik b_jl + a_ki b_lj)/2,
  // L_0,(ij) = c_ij / 2. The margin's "rounding of L" term needs the sum of
  // the terms' magnitudes, not of |L|: when neither A nor B is symmetric the
  // two products can be large and cancel, and their rounding errors do not.
  double *L = w.L.data();
  double maxabs = 0;
  long double sumabsL = 0;
  for (int i = 0; i < m; i++)
    for (int j = 0; j < m; j++) {
      double *row = L + (size_t)(1 + i * m + j) * n1;
      long double rowabs = 0;
      for (int k = 0; k < m; k++)
        for (int l = 0; l < m; l++) {
          double p1 = A->me[i][k] * B->me[j][l], p2 = A->me[k][i] * B->me[l][j];
          row[1 + k * m + l] = 0.5 * (p1 + p2);
          rowabs += 0.5 * (fabs(p1) + fabs(p2));
        }
      row[0] = L[1 + i * m + j] = 0.5 * C->me[i][j];
      sumabsL += rowabs + fabs(C->me[i][j]);
    }
  if (par.L_add) {
    for (size_t t = 0; t < (size_t)n1 * n1; t++) L[t] += par.L_add[t];
    sumabsL += par.L_add_abs + (long double)maxabs_of(par.L_add, (size_t)n1 * n1);
  }
  for (size_t t = 0; t < (size_t)n1 * n1; t++)
    maxabs = std::max(maxabs, fabs(L[t]));
  w.maxL_cert = maxabs;
  // as dnn.py: scale the objective to max |L| = 1, beta = m/3
  const double scale = std::max(1.0, maxabs), iscale = 1.0 / scale;
  // beta changes only under DNN_BETA_SCHED (bs below)
  const double beta0 = (par.beta > 0 ? par.beta : 1.0) * m / 3.0;
  double beta = beta0, ibeta = 1.0 / beta;
  const double gamma_par = par.gamma, gamma1_par = par.gamma1;
  const int check_every = std::max(1, par.check_every);
  // DNN_ADMM_CROSS=n (off unless set; experiments/wil50_feasibility/speed/nov6_admm):
  // between two regular certificates, when the running best is below the cutoff
  // and rising, predict the iteration at which it crosses from the last two
  // certified values (their gain per iteration, decayed by the ratio of the last
  // two gains) and certify there when that is before the next regular check; at
  // most n extra certificates per interval. An extra check tests the fathom only:
  // the give-up and stall rules see the regular checks alone, so with the switch
  // a node can only fathom earlier, never decide anything else differently.
  const int cross_max = par.cross >= 0 ? par.cross : (int)setting_i("dnn.cross");
  // dnn.cross_first = k (with dnn.cross, warm-started calls only): one more
  // extra certificate at iteration k < check_every, so that the first regular check
  // already has two points and can predict a crossing in its own first interval
  // (in the production search a third of the fathoms come at the second check)
  const int cross_first = cross_max > 0 ? (par.cross_first >= 0 ? par.cross_first : (int)setting_i("dnn.cross_first")) : 0;
  int cross_at = -1, cross_n = 0, cross_extra = 0;
  std::vector<std::pair<int, double>> cr_hist;   // (iteration, running best) at every check

  double *Y = w.Y.data(), *Z = w.Z.data(), *VRV = w.VRV.data(), *Zc = w.Zc.data();
  Y[0] = 1.0;
  if (par.warm_primal && start) {
    // Explicit same-node initialization; never infer it from dimension alone.
    const size_t count = (size_t)n1 * n1;
    if (start->m != m || start->Y.size() != count || start->Z.size() != count ||
        !std::isfinite(start->scale) || start->scale <= 0) {
      res.status = DNN_ERROR; res.cpu = thread_cpu() - t0; return res;
    }
    for (size_t t = 0; t < count; t++)
      if (!std::isfinite(start->Y[t]) || !std::isfinite(start->Z[t])) {
        res.status = DNN_ERROR; res.cpu = thread_cpu() - t0; return res;
      }
    std::copy(start->Y.begin(), start->Y.end(), Y);
  }
  if (start && start->m == m && start->Z.size() == (size_t)n1 * n1 && start->scale > 0) {
    // multipliers are kept in unscaled units across nodes
    const double f = start->scale / scale;
    for (size_t t = 0; t < (size_t)n1 * n1; t++) {
      Z[t] = start->Z[t] * f;
      if (par.warm_primal && !std::isfinite(Z[t])) {
        res.status = DNN_ERROR; res.cpu = thread_cpu() - t0; return res;
      }
    }
  }
  double best = -HUGE_VAL;
  std::vector<double> red_cur, red_best;   // child bounds (par.child_bounds)
  double lbs_best = -HUGE_VAL;
  std::vector<double> lbhist;   // certified lb at each check (for the stall test)
  std::vector<double> besthist; // running best at each check (for the hopeless test)
  int confirm_at = -1;          // par.hopeless_zone: a deferred give-up is confirmed from here
  int status = -1, npos = 0;
  double obj = HUGE_VAL;
  const double gap = par.auto_gap > 0 ? par.auto_gap : 1e-3 * std::max(1.0, fabs(cutoff));
  // no finite cutoff: never close to it, so never the exact pass (was NaN)
  const double exact_above = std::isfinite(cutoff) ? cutoff - gap - shift : HUGE_VAL;

  const int guard_div = 20;   // subspace block guard = K / 20 (node_speed.md trim c: 40 was no better)
  // dnn.beta_sched (see BetaSched)
  BetaSched bs(par.beta_sched ? par.beta_sched : setting_s("dnn.beta_sched"));
  const bool warm_call = start && start->Z.size() == (size_t)n1 * n1;
  // dnn.giveup_warm: a warm call may give up earlier than a cold one (review_nov10, section 2.3)
  // (only where a give-up rule is active at all: the cut phase's solves set hopeless_after = 0 and
  // must never give up, warm though they are)
  const int hop_after = (warm_call && par.hopeless_after > 0 && par.hopeless_after_warm > 0) ? par.hopeless_after_warm : par.hopeless_after;
  // CP-ADMM (par.ycuts): cuts projected in the Y-step, certified with their
  // multipliers at every check (see DNNYCuts)
  DNNYCuts *const yc = par.ycuts;
  if (yc && (par.prototype_cert || par.child_bounds)) {
    res.status = DNN_ERROR; res.cpu = thread_cpu() - t0; return res;
  }
  double cp_cpu = 0;   // CPU seconds in the hook's projection
  {
    if (warm_call && bs.w > 0) bs.kind = 3;   // w: a fixed beta on warm-started calls
    // wc: the factor for the warm solve of a cut phase (par.cut_round, dnncut.C),
    // so that children and cut phases can run at different betas
    // (experiments/wil50_feasibility/speed/nov6_admm); unset: w for both. Not
    // par.L_add: a pooled child carries a cut term as well, and is a child
    // (cut_round 2: a phase that keeps w, cut.cp_wc_gap; bound_lab/cpfast)
    if (warm_call && par.cut_round == 1 && bs.wc > 0) { bs.kind = 3; bs.w = bs.wc; }
  }
  if (par.verbose && cross_max > 0) printf("admm cross %d\n", cross_max);
  int bs_phase = 0;
  // DNN_CORE_LAZYCERT=1 (experiments/wil50_feasibility/speed/nov6_core): Rump's test
  // only at checks that can decide something (see the check below). Off by default;
  // not with the prototype certificate, the certificate variants, the stall rule or
  // the child bounds, which read every check's certified value. Under CP-ADMM
  // (par.ycuts) only with DNN_CP_LAZYCERT=1 as well: the skipped checks keep their
  // multipliers in the hook (DNNYCuts::snapshot), and the exit certifies them with
  // their own cut term (roadmap/admm/cpadmm, "In the search")
  const int lazy_env = par.lazycert >= 0 ? par.lazycert : (int)setting_i("dnn.lazycert");
  const int cp_lazy_env = par.cp_lazycert >= 0 ? par.cp_lazycert : (int)setting_i("cut.cp_lazycert");
  const bool lazy_ok = lazy_env > 0 && !par.prototype_cert && par.stall_window == 0 &&
                       !par.child_bounds && (!par.ycuts || cp_lazy_env > 0);
  std::vector<double> lz_Z;                 // the stored multiplier with the best polyhedral estimate
  bool lz_have = false, lz_exit = false;    // stored; the run stopped on a check that skipped the test
  double lz_pen = 0;                        // the semidefinite penalty of the last full certificate
  double lz_est = -HUGE_VAL;                // this check's estimate (unshifted)
  double lz_best_proxy = -HUGE_VAL, lz_best_est = -HUGE_VAL;   // running maxima (shifted)
  int lz_skipped = 0;
  if (bs.kind == 1) { beta = bs.f * beta0; ibeta = 1.0 / beta; bs_phase = 1; }
  if (bs.kind == 3) { beta = bs.w * beta0; ibeta = 1.0 / beta; }
  if (bs.kind && par.verbose)
    printf("bsched kind %d beta %.6g (base %.6g) f %g t %d w %g\n", bs.kind, beta, beta0, bs.f, bs.t, bs.w);
  // cp_extrap (see DNNParams): the checkpoint, the guard copy and the pending test
  const int ex_E = (yc && par.cp_extrap >= 2 && par.cp_extrap_gamma > 0) ? par.cp_extrap : 0;
  std::vector<double> ex_Yck, ex_Zck, ex_Ysg, ex_Zsg;
  bool ex_have = false, ex_pending = false;
  double ex_gamma = par.cp_extrap_gamma, ex_ref = -HUGE_VAL, ex_last = -HUGE_VAL;
  int ex_it = 0, ex_jumps = 0, ex_reverts = 0;
  for (int it = 1; it <= par.max_iter; it++) {
    if (ex_E > 0 && it > 1) {
      const size_t nn = (size_t)n1 * n1;
      const int k = it - 1;   // iterations done
      if (k % ex_E == ex_E / 2 && !ex_pending) {
        if (par.cp_extrap_mode >= 2) ex_Zck.assign(Z, Z + nn);
        if (par.cp_extrap_mode >= 3) ex_Yck.assign(Y, Y + nn);
        yc->extrap(0, 0);
        ex_have = true;
      } else if (k % ex_E == 0 && ex_have && !ex_pending && ex_last > -HUGE_VAL) {
        ex_Zsg.assign(Z, Z + nn); ex_Ysg.assign(Y, Y + nn);
        if (par.cp_extrap_mode >= 2) for (size_t t = 0; t < nn; t++) Z[t] += ex_gamma * (Z[t] - ex_Zck[t]);
        if (par.cp_extrap_mode >= 3) for (size_t t = 0; t < nn; t++) Y[t] += ex_gamma * (Y[t] - ex_Yck[t]);
        yc->extrap(1, ex_gamma);
        ex_pending = true; ex_ref = ex_last; ex_it = it; ex_jumps++; ex_have = false;
        if (par.eig_mode == DNN_EIG_SUBSPACE) w.since_refresh = par.refresh;   // a full eigendecomposition after the jump
        if (par.verbose) printf("extrap it %d gamma %g (ref %.4f)\n", it, ex_gamma, ex_ref);
      }
    }
    if (bs.kind == 1 && bs_phase == 1 && it > 1 && it <= bs.freeze && it >= bs.t &&
        (par.eig_mode != DNN_EIG_SUBSPACE || !w.have_basis || w.since_refresh >= par.refresh)) {
      // the change of beta, only where the R-step will run a scheduled full eigendecomposition
      const double nb = beta0;
      bs_phase = 2;
      if (nb != beta) {
        if (par.verbose) printf("bsched it %d beta %.6g -> %.6g (factor %.4g of base)\n", it, beta, nb, nb / beta0);
        beta = nb; ibeta = 1.0 / beta;
      }
    }
    // R-step: W = V'(Y + Z/beta)V, R = P_psd(W), VRV = V R V'
    double tp = thread_cpu(), tq;
    forward(w, Y, w.W.data(), Z, ibeta,
            par.eig_mode == DNN_EIG_SUBSPACE ? w.Wf.data() : NULL);   // Wf with W (forward writes it unless force_sym)
    tq = thread_cpu(); w.prof[0] += tq - tp; tp = tq;
    const double gamma1 = gamma1_par, gamma = gamma_par;
    const bool regular = it % check_every == 0 || it == par.max_iter;
    // cross_at: DNN_ADMM_CROSS's extra certificate; cross_first: its early one on warm calls
    const bool first_extra = warm_call && cross_first > 0 && cross_first < check_every && it == cross_first;
    bool check = regular || it == cross_at || first_extra;
    if (it == cross_at || first_extra) { cross_at = -1; cross_extra++; }
    bool rstep_cert = check && !par.prototype_cert;
    double *R_ptr = slim_sub ? w.W.data() : w.R.data();
    bool okp = par.eig_mode == DNN_EIG_SUBSPACE
                   ? proj_psd_subspace(w, w.W.data(), R_ptr, &npos, par.refresh,
                                       par.cheb_degree, std::max(8, w.K / guard_div), par.tight_lam,
                                       rstep_cert, par.cheb_adapt)
                   : proj_psd(w, w.W.data(), R_ptr, &npos,
                              par.eig_mode == DNN_EIG_SINGLE, rstep_cert);
    if (!okp) {
      fprintf(stderr, "dnn: the solve stops with status error at iteration %d (m = %d, %s start)\n", it, m,
              warm_call ? "warm" : "cold");
      status = DNN_ERROR;
      break;
    }
    tq = thread_cpu(); w.prof[1] += tq - tp; tp = tq;
    expand(w, R_ptr, VRV);
    tq = thread_cpu(); w.prof[2] += tq - tp; tp = tq;

    // Y-step, Z-step (and the certificate multiplier Zc = Z + beta (Y - VRV)),
    // a row at a time: clip, then the fixed entries, then the updates
    long double pres2 = 0, dy2 = 0;
    long double pres2_0 = 0, dy2_0 = 0;   // the arrow's share (row and column 0), verbose only
    double *yn = w.tmp.data();
    // Only regular checks use the residuals for convergence. Extra certificates
    // test the cutoff alone. Keep the residuals on verbose checks for the log.
    const bool need_norms = regular || (check && par.verbose);
    auto update_row = [&](int r, const double *next, const double *vr, double *yr, double *zr) {
      if (!need_norms) {
        for (int c = 0; c < n1; c++) {
          double y = next[c], res_ = y - vr[c];
          zr[c] += gamma * beta * res_;
          yr[c] = y;
        }
        return;
      }
      double *rs = w.tmp.data() + n1, *ds = rs + n1;
      for (int c = 0; c < n1; c++) {
        double y = next[c], res_ = y - vr[c];
        zr[c] += gamma * beta * res_;
        rs[c] = res_;
        ds[c] = y - yr[c];
        yr[c] = y;
      }
      pres2 += dot4(rs, rs, n1);
      dy2 += dot4(ds, ds, n1);
      if (par.verbose && !yc) {
        if (r == 0) { pres2_0 += dot4(rs, rs, n1); dy2_0 += dot4(ds, ds, n1); }
        else { pres2_0 += rs[0] * rs[0]; dy2_0 += ds[0] * ds[0]; }
      }
    };
    if (yc) {
      // CP-ADMM: Zc and the first dual step as below, X = VRV - (L/scale + Z)/beta
      // (in T), projected in-place onto P and the cuts by the hook, then the Z-step
      double *X = w.T.data(), *Yn = w.T.data();
      for (int r = 0; r < n1; r++) {
        const double *lr = L + (size_t)r * n1, *vr = VRV + (size_t)r * n1;
        double *yr = Y + (size_t)r * n1, *zr = Z + (size_t)r * n1, *cr = Zc + (size_t)r * n1;
        double *xr = X + (size_t)r * n1;
        if (rstep_cert)
          for (int c = 0; c < n1; c++) cr[c] = zr[c] + beta * (yr[c] - vr[c]);
        if (gamma1 > 0)
          for (int c = 0; c < n1; c++) zr[c] += gamma1 * beta * (yr[c] - vr[c]);
        for (int c = 0; c < n1; c++) xr[c] = vr[c] - (lr[c] * iscale + zr[c]) * ibeta;
      }
      const double tc = thread_cpu();
      yc->project(X, Yn, beta, w.elim, it);
      cp_cpu += thread_cpu() - tc;
      for (int r = 0; r < n1; r++) {
        const size_t offset = (size_t)r * n1;
        update_row(r, Yn + offset, VRV + offset, Y + offset, Z + offset);
      }
    } else   // the plain Y/Z step
    for (int r = 0; r < n1; r++) {
      const double *lr = L + (size_t)r * n1, *vr = VRV + (size_t)r * n1;
      double *yr = Y + (size_t)r * n1, *zr = Z + (size_t)r * n1, *cr = Zc + (size_t)r * n1;
      if (rstep_cert)
        for (int c = 0; c < n1; c++) cr[c] = zr[c] + beta * (yr[c] - vr[c]);
      if (gamma1 > 0)
        for (int c = 0; c < n1; c++) zr[c] += gamma1 * beta * (yr[c] - vr[c]);
      for (int c = 0; c < n1; c++) {
        double y = vr[c] - (lr[c] * iscale + zr[c]) * ibeta;
        yn[c] = std::min(1.0, std::max(0.0, y));
      }
      if (r == 0) {
        yn[0] = 1;
      } else {
        // gangster: same facility i or same location j, except (ij) itself
        int i = (r - 1) / m, j = (r - 1) % m;
        for (int l = 0; l < m; l++) if (l != j) yn[1 + i * m + l] = 0;
        for (int k = 0; k < m; k++) if (k != i) yn[1 + k * m + j] = 0;
      }
      if (w.elim) {
        // eliminated assignments: their lifted rows and columns are zero
        if (r > 0 && w.elim[r - 1]) {
          for (int c = 0; c < n1; c++) yn[c] = 0;
        } else {
          for (int a : w.elim_idx) yn[a] = 0;
        }
      }
      update_row(r, yn, vr, yr, zr);
    }
    res.iterations = it;
    tq = thread_cpu(); w.prof[3] += tq - tp; tp = tq;
    if (!check) continue;

    // certified bound
    CertInfo ci;
    double lbs;
    // CP-ADMM: this check's cut term G'mu goes into the objective the certificate
    // reads (assembled into dead w.VRV, swapped with w.L and restored below) and
    // h'mu into the shift; else shift_c == shift
    double cp_hsum = 0, sumabsL_c = (double)sumabsL;
    bool cp_swapped = false;
    if (yc) {
      const size_t nn = (size_t)n1 * n1;
      std::fill(w.VRV.begin(), w.VRV.end(), 0.0);
      double abs_add = 0;
      if (yc->cert_term(scale, beta, w.VRV.data(), abs_add, cp_hsum)) {
        const double add_max = maxabs_of(w.VRV.data(), nn);
        for (size_t t = 0; t < nn; t++) w.VRV[t] += L[t];
        sumabsL_c += abs_add + add_max;
        w.maxL_cert = maxabs + add_max;
        std::swap(w.L, w.VRV);   // L (the pointer) still reads the plain objective (now in w.VRV)
        cp_swapped = true;
      } else cp_hsum = 0;
    }
    // The lazy exit can certify a saved multiplier even after LAPACK fails.
    // Restore the plain objective before it reuses VRV for that check's cuts.
    auto restore_objective = [&]() {
      if (!cp_swapped) return;
      std::swap(w.L, w.VRV);
      L = w.L.data();
      VRV = w.VRV.data();
      w.maxL_cert = maxabs;
    };
    const double shift_c = yc ? shift - cp_hsum : shift;
    const double exact_above_c = !yc ? exact_above : (std::isfinite(cutoff) ? cutoff - gap - shift_c : HUGE_VAL);
    if (par.prototype_cert) {
      // dnn.py: Zt = Z - V P_psd(V'ZV) V' (extra eigendecomposition)
      forward(w, Z, w.W.data());
      int np2;
      if (w.R.size() < (size_t)w.K * w.K) w.R.assign((size_t)w.K * w.K, 0);
      if (!proj_psd(w, w.W.data(), w.R.data(), &np2)) {
        restore_objective();
        status = DNN_ERROR;
        break;
      }
      expand(w, w.R.data(), Zc);
      for (size_t t = 0; t < (size_t)n1 * n1; t++) Zc[t] = Z[t] - Zc[t];
    }
    const double exact_below = cutoff - shift_c + 1e-6 * (1 + fabs(cutoff));
    w.want_red = par.child_bounds && par.poly != DNN_POLY_BOX;
    bool lazy_this = false;   // DNN_CORE_LAZYCERT: this check skipped Rump's test
    if (lazy_ok) {
      // The polyhedral value first: it is an upper bound on the certified value
      // (the semidefinite penalty is never negative), so when even it cannot clear
      // the cutoff the node cannot fathom at this check and Rump's test (forward +
      // dpotrf, about 130 of the certificate's 143 ms at K = 2117) is skipped. The
      // test runs at the first check, whenever the polyhedral value could fathom,
      // at the last iteration, on a pending cp_extrap guard check, and (below) at
      // the exit on the check that stopped the run and on the stored multiplier with
      // the best polyhedral value, so the fathom decisions and the returned lb are
      // those of certifying every check.
      // Under CP-ADMM the values are those of the cut-modified objective (w.L swapped
      // above): shift_c, sumabsL_c and exact_above_c, which equal shift, sumabsL and
      // exact_above without it.
      ci.chol_ok = false; ci.margin = ci.sdp_penalty = 0;
      const double val = cert_poly(w, Zc, scale, sumabsL_c, par.poly, par.inner_lap,
                                   exact_above_c, exact_below, ci);
      const double proxy = val > -HUGE_VAL ? val - ci.margin_poly : -HUGE_VAL;
      const bool could_fathom = proxy > -HUGE_VAL && nextafter(proxy + shift_c, -HUGE_VAL) > cutoff;
      const bool ex_guard_due = ex_E > 0 && regular && ex_pending && it >= ex_it + par.cp_extrap_guard - 1;
      if (res.certificates == 0 || it == par.max_iter || could_fathom || proxy == -HUGE_VAL || ex_guard_due) {
        // decisive: the full certificate, as without the switch
        if (!cert_lam(w, Zc, scale, ci)) lbs = -HUGE_VAL;
        else {
          ci.margin = ci.margin_poly + ci.sdp_penalty;
          lbs = (std::isfinite(ci.lam) && std::isfinite(val) && std::isfinite(ci.margin)) ? val - ci.margin : -HUGE_VAL;
        }
        lz_pen = ci.chol_ok ? ci.sdp_penalty : lz_pen;
      } else {
        lazy_this = true;
        lz_skipped++;
        lbs = -HUGE_VAL;   // no certified value at this check
        // the estimate for the stopping rules, and the stored multiplier with the best
        // polyhedral value so far (verified at the exit if it can raise the result)
        lz_est = proxy - lz_pen - (cp_swapped ? cp_hsum : 0.0);   // of the plain objective (unshifted)
        if (yc) yc->snapshot(0, scale, beta);   // this check's multipliers, for an exit on it
        if (lz_est + shift > lz_best_proxy) {
          lz_best_proxy = lz_est + shift;
          if (lz_Z.empty()) lz_Z.resize((size_t)n1 * n1);
          memcpy(lz_Z.data(), Zc, (size_t)n1 * n1 * sizeof(double));
          if (yc) yc->snapshot(1, scale, beta);
          lz_have = true;
        }
      }
    } else {
      lbs = certify(w, Zc, scale, sumabsL_c, par.poly, par.inner_lap, exact_above_c,
                    exact_below, ci);
    }
    if (w.want_red) red_cur = w.red;
    if (!lazy_this) res.certificates++;
    if (!lazy_this && !ci.chol_ok) res.cert_failures++;
    if (!lazy_this && !par.prototype_cert && par.eig_mode != DNN_EIG_DOUBLE &&
        (!ci.chol_ok || (lbs + shift_c <= cutoff && lbs + shift_c + ci.sdp_penalty > cutoff))) {
      // single-precision R-steps leave V'Z'V slightly indefinite; when that
      // costs the fathom, project it in double: Z' <- Z' - V P_psd(V'Z'V) V'
      forward(w, Zc, w.W.data());
      int np2;
      if (w.R.size() < (size_t)w.K * w.K) w.R.assign((size_t)w.K * w.K, 0);
      if (!proj_psd(w, w.W.data(), w.R.data(), &np2)) {
        restore_objective();
        status = DNN_ERROR;
        break;
      }
      std::vector<double> ref_vrv((size_t)n1 * n1);   // keep w.VRV intact when cp_swapped holds plain L
      expand(w, w.R.data(), ref_vrv.data());
      for (size_t t = 0; t < (size_t)n1 * n1; t++) Zc[t] -= ref_vrv[t];
      CertInfo c2;
      double l2 = certify(w, Zc, scale, sumabsL_c, par.poly, par.inner_lap,
                          exact_above_c, exact_below, c2);
      res.refinements++;
      if (l2 > lbs) { lbs = l2; ci = c2; if (w.want_red) red_cur = w.red; }
    }
    restore_objective();
    // CP-ADMM: the bound of the cut-modified objective less h'mu (rounded up by
    // the hook), rounded down; lb = lbs + shift below rounds down once more
    if (cp_swapped && lbs > -HUGE_VAL) lbs = nextafter(lbs - cp_hsum, -HUGE_VAL);
    bool ex_revert = false;
    if (ex_E > 0 && regular) {
      const double cur = lazy_this
                             ? (lz_est > -HUGE_VAL ? nextafter(lz_est + shift, -HUGE_VAL) : -HUGE_VAL)
                             : (lbs > -HUGE_VAL ? lbs + shift : -HUGE_VAL);
      if (ex_pending && it >= ex_it + par.cp_extrap_guard - 1) {
        ex_pending = false;
        if (cur < ex_ref) ex_revert = true;   // restored below, after this check's bookkeeping
        if (par.verbose) printf("extrap guard it %d cert %.4f ref %.4f -> %s\n", it, cur, ex_ref, ex_revert ? "REVERT" : "kept");
      }
      if (!ex_pending && !ex_revert) ex_last = cur;
    }
    if (lbs > -HUGE_VAL) {
      double lb = nextafter(lbs + shift, -HUGE_VAL);   // covers the addition's rounding
      if (lb > best) {
        best = lb;
        if (w.want_red) { red_best = red_cur; lbs_best = lbs; }
      }
      res.margin = std::max(res.margin, ci.margin);
    }
    // the running best the stopping rules see: the certified best, or under
    // DNN_CORE_LAZYCERT the polyhedral estimate of the checks that skipped Rump's test
    double best_rule = best;
    if (lazy_ok) {
      lz_best_est = std::max(lz_best_est, lazy_this ? (lz_est > -HUGE_VAL ? nextafter(lz_est + shift, -HUGE_VAL) : -HUGE_VAL) : best);
      best_rule = lz_best_est;
    }
    tq = thread_cpu(); w.prof[4] += tq - tp; tp = tq;
    obj = dot4(L, Y, (size_t)n1 * n1) + shift;
    double pres = sqrt((double)pres2), dy = sqrt((double)dy2);
    if (par.verbose)
      printf("it %5d lb %.4f (cert %.4f, margin %.2e%s) primal %.4f pres %.2e dY %.2e npos %d cpu %.2f%s\n",
             it, best_rule, lazy_this ? lz_est + shift : (lbs > -HUGE_VAL ? lbs + shift : -HUGE_VAL), ci.margin,
             lazy_this ? ", lazy" : (ci.chol_ok ? "" : ", chol FAILED"), obj, pres, dy, npos, thread_cpu() - t0,
             regular ? "" : " extra");
    if (par.verbose && !yc && it % 50 == 0)
      printf("split it %d arrow share of pres^2 %.3f of dY^2 %.3f\n", it, pres2 > 0 ? (double)(pres2_0 / pres2) : 0.0,
             dy2 > 0 ? (double)(dy2_0 / dy2) : 0.0);
    if (par.verbose && yc) {
      const std::string t = yc->trace();
      const double cv = lbs > -HUGE_VAL ? nextafter(lbs + shift, -HUGE_VAL) : -HUGE_VAL;
      printf("cp it %5d cert %.17g hsum %.6g cpcpu %.2f %s\n", it, cv, cp_hsum, cp_cpu, t.c_str());
    }
    if (ex_revert) {
      // the jump lost: back to the state of before it, half the factor
      memcpy(Y, ex_Ysg.data(), (size_t)n1 * n1 * sizeof(double));
      memcpy(Z, ex_Zsg.data(), (size_t)n1 * n1 * sizeof(double));
      yc->extrap(2, 0);
      ex_gamma *= 0.5; ex_reverts++; ex_have = false;
      if (par.eig_mode == DNN_EIG_SUBSPACE) w.since_refresh = par.refresh;
    }
    // DNN_ADMM_CROSS: the crossing prediction from the (iteration, running best)
    // history of the checks; an extra check at a predicted crossing that did not
    // fathom predicts again from its own value (at most cross_max per interval)
    // It reads best_rule, the running best the stopping rules see: equal to best
    // unless DNN_CORE_LAZYCERT, whose skipped checks leave best unchanged.
    auto cross_predict = [&]() {
      const double bb = best_rule;
      if (cross_max <= 0 || !std::isfinite(cutoff) || bb <= -HUGE_VAL) return;
      cr_hist.push_back(std::make_pair(it, bb));
      if (regular) cross_n = 0;
      if (bb > cutoff || cross_n >= cross_max) return;
      const size_t n = cr_hist.size();
      if (n < 2) return;
      const int i1 = cr_hist[n - 2].first;
      const double b1 = cr_hist[n - 2].second;
      if (!(b1 > -HUGE_VAL) || it <= i1) return;
      double g = (bb - b1) / (it - i1);   // gain per iteration over the last interval
      if (!(g > 0)) return;
      // decayed as the gains decay: by the ratio of the last two gains (clamped to
      // [0.3, 1]) or, with two points only, by 0.5 (on wil50 warm children the gain
      // of the second interval is about 0.36 of the first's; a rate taken at face
      // value predicts the crossing 20-30 iterations early, diag_k1.py)
      double decay = 0.5;
      if (n >= 3 && cr_hist[n - 3].second > -HUGE_VAL && i1 > cr_hist[n - 3].first) {
        const double g0 = (b1 - cr_hist[n - 3].second) / (i1 - cr_hist[n - 3].first);
        if (g0 > 0) decay = std::min(1.0, std::max(0.3, g / g0));
      }
      g *= decay;
      const int next_regular = std::min(par.max_iter, (it / check_every + 1) * check_every);
      const double need = (cutoff - bb) / g;
      if (!(need < check_every)) return;
      const int p = it + std::max(1, (int)ceil(need));
      if (p < next_regular) { cross_at = p; cross_n++; }
    };
    if (!regular) {
      // an extra certificate: the fathom test only, then the next prediction
      if (best > cutoff) { status = DNN_FATHOMED; break; }
      cross_predict();
      continue;
    }
    lbhist.push_back(lazy_this ? lz_est + shift : (lbs > -HUGE_VAL ? lbs + shift : -HUGE_VAL));
    if (par.check_log) par.check_log->push_back({it, lbhist.back()});

    if (best > cutoff) { status = DNN_FATHOMED; break; }
    if (yc && yc->stop(it, best_rule)) { status = DNN_STALLED; break; }   // CP-ADMM: the caller's rule
    if (pres < par.tol && dy < par.tol) { status = DNN_CONVERGED; lz_exit = lazy_this; break; }
    if (par.time_limit > 0 && thread_cpu() - t0 > par.time_limit) { status = DNN_TIME_LIMIT; lz_exit = lazy_this; break; }
    besthist.push_back(best_rule);
    if (hop_after > 0 && it >= hop_after && best_rule > -HUGE_VAL &&
        it >= confirm_at) {
      // extrapolate the running best certified value: with d1, d2 its gains
      // over the last two windows of ~50 iterations and r = d1/d2, a
      // geometric tail would add d1 r/(1-r); allow 5 times that
      int win = std::max(1, (50 + check_every - 1) / check_every);
      int h = (int)besthist.size();
      bool fire = false;
      if (par.hopeless_gap_ratio > 0) {
        // gap-ratio rule: the gap to the cutoff over the last win checks
        if (h > win && besthist[h - 1 - win] > -HUGE_VAL) {
          double g1 = cutoff - besthist[h - 1], g0 = cutoff - besthist[h - 1 - win];
          if (g0 > 0 && g1 / g0 > par.hopeless_gap_ratio) fire = true;
        }
      } else if (h > 2 * win && besthist[h - 1 - 2 * win] > -HUGE_VAL) {
        double d1 = besthist[h - 1] - besthist[h - 1 - win];
        double d2 = besthist[h - 1 - win] - besthist[h - 1 - 2 * win];
        double r = d2 > 0 ? std::min(d1 / d2, 0.95) : (d1 > 0 ? 0.95 : 0.0);
        if (best_rule + 5 * d1 * r / (1 - r) < cutoff) fire = true;   // best_rule == best unless DNN_CORE_LAZYCERT
      }
      if (fire) {
        // near the cutoff a give-up must be confirmed: run hopeless_delay more
        // iterations and give up only if the rule fires again after them
        // (once per node; the rule is not consulted during the deferral)
        if (par.hopeless_zone > 0 && confirm_at < 0 &&
            cutoff - best_rule <= par.hopeless_zone * std::max(1.0, fabs(cutoff))) {
          confirm_at = it + par.hopeless_delay;
          if (par.verbose) printf("it %5d give-up deferred to %d: %.4f within %.2g of %.4f\n",
                                  it, confirm_at, best_rule, par.hopeless_zone, cutoff);
        } else {
          status = DNN_HOPELESS;
          lz_exit = lazy_this;
          break;
        }
      }
    }
    if (par.stall_window > 0 && (int)lbhist.size() > par.stall_window) {
      // as dnn.py: the last stall_window certified values (not the running
      // best) span less than stall_lb, and the last is near the primal value
      double mx = -HUGE_VAL, mn = HUGE_VAL;
      for (size_t t = lbhist.size() - par.stall_window; t < lbhist.size(); t++) {
        mx = std::max(mx, lbhist[t]);
        mn = std::min(mn, lbhist[t]);
      }
      if (mx - mn < par.stall_lb && fabs(obj - lbhist.back()) < par.stall_gap) {
        status = DNN_STALLED;
        break;
      }
    }
    // The scalar best can still be below the incoming frozen bound when
    // the current pair costs already rule out every improving permutation.
    // Try only after ordinary exits, on the current (not rolled back) state.
    if (par.rc_probe_nodes > 0 && it < par.max_iter &&
        yc && !ex_revert && !w.want_red && !par.elim && !par.L_add && !par.prototype_cert &&
        m <= RCBound::max_free && std::isfinite(cutoff) && par.time_limit <= 0) {
      for (size_t slot = 0; slot < rc_steps.size(); ++slot) {
        if (rc_steps[slot] != it || (slot >= 2) != par.rc_probe_late) continue;
        RCProbe &probe = res.probes[slot];
        probe.iteration = it;
        probe.best = best;
        if (par.rc_probe_late && RCProbePolicy::wide(cutoff, best, par.rc_policy.cp_gap)) {
          probe.skip = "cp";
          break; // reconsider at the next eligible check, without observing a GL value
        }
        const double t = thread_cpu(), delta = w.delta_rel;
        try {
          RCCertificate cert;
          RCBound rc;
          probe.ready = builder.cp_certificate(w, *yc, Zc, scale, beta, shift, (double)sumabsL,
                                               cert, &rc, &probe);
          if (probe.ready) {
            probe.scale = cert.scale;
            probe.gl_loss = rc.gl_loss;
            auto result = rc.direct(par.rc_probe_nodes);
            probe.proved = result.status == RCBound::ChildStatus::Excluded;
            if (par.rc_probe_late && result.status == RCBound::ChildStatus::Solved && par.rc_accept &&
                result.value >= best && par.rc_accept(result.value, result.permutation)) {
              probe.solved = true;
              best = result.value;
            }
          }
          probe.visits = rc.nodes;
          probe.leaves = rc.leaves;
        } catch (const std::bad_alloc &) {
          // A missing matrix is just a missed opportunity.
        }
        // certify uses scratch and adapts its next Cholesky shift. Restore
        // that history even on allocation failure. No lazy snapshot is changed.
        w.delta_rel = delta;
        probe.cpu = thread_cpu() - t;
        if (probe.proved) best = floor(cutoff) + 1;
        if (probe.proved || probe.solved) status = DNN_FATHOMED;
        break;
      }
      if (status == DNN_FATHOMED) break;
    }
    cross_predict();
  }
  if (status < 0) status = DNN_ITER_LIMIT;
  if (lazy_ok && status != DNN_FATHOMED && (lz_exit || lz_have)) {
    // DNN_CORE_LAZYCERT: the checks that skipped Rump's test left no certified value.
    // Certify the multiplier of the check that stopped the run (still in Zc) and the
    // stored one with the best polyhedral estimate, if either can raise the result.
    // On DNN_ERROR too (Nov 26 2026): the stored multiplier is a copy taken at an earlier
    // check, a valid dual point whatever happened to the iterates since, and without it an
    // error exit returned only the last value a check had certified in full (nug25's root on
    // an M2: 1,707 at iteration 2,662 where the checks stood near 3,625). No exit sets lz_exit
    // on an error, so only the stored one is certified there.
    for (int pass = 0; pass < 2; pass++) {
      const double *Zx = pass == 0 ? Zc : lz_Z.data();
      if (pass == 0 && !lz_exit) continue;
      if (pass == 1 && (!lz_have || lz_best_proxy <= best)) continue;
      // CP-ADMM: the cut term of that check's multipliers (DNNYCuts::snapshot), as at
      // a regular check; without it the plain objective's values
      double sh = shift, sab = (double)sumabsL, ea = exact_above, hs = 0;
      bool sw = false;
      if (yc) {
        const size_t nn = (size_t)n1 * n1;
        std::fill(w.VRV.begin(), w.VRV.end(), 0.0);
        double abs_add = 0;
        const int got = yc->cert_term_at(pass, w.VRV.data(), abs_add, hs);
        if (got < 0) continue;   // not available: that check stays uncertified
        if (got > 0) {
          const double add_max = maxabs_of(w.VRV.data(), nn);
          for (size_t t = 0; t < nn; t++) w.VRV[t] += L[t];
          sab += abs_add + add_max;
          w.maxL_cert = maxabs + add_max;
          std::swap(w.L, w.VRV);
          sw = true;
          sh = shift - hs;
          ea = std::isfinite(cutoff) ? cutoff - gap - sh : HUGE_VAL;
        } else hs = 0;
      }
      const double exact_below = cutoff - sh + 1e-6 * (1 + fabs(cutoff));
      CertInfo ci;
      w.want_red = par.child_bounds && par.poly != DNN_POLY_BOX;
      double lbs = certify(w, Zx, scale, sab, par.poly, par.inner_lap, ea, exact_below, ci);
      if (sw) { std::swap(w.L, w.VRV); L = w.L.data(); VRV = w.VRV.data(); w.maxL_cert = maxabs; }
      if (sw && lbs > -HUGE_VAL) lbs = nextafter(lbs - hs, -HUGE_VAL);
      res.certificates++;
      if (!ci.chol_ok) res.cert_failures++;
      if (lbs > -HUGE_VAL) {
        const double lb = nextafter(lbs + shift, -HUGE_VAL);
        if (lb > best) { best = lb; if (w.want_red) { red_best = w.red; lbs_best = lbs; } }
        res.margin = std::max(res.margin, ci.margin);
      }
      if (par.verbose)
        printf("lazycert exit %s: cert %.4f (margin %.2e%s), best %.4f, %d checks skipped Rump's test\n",
               pass == 0 ? "last check" : "stored best", lbs > -HUGE_VAL ? lbs + shift : -HUGE_VAL,
               ci.margin, ci.chol_ok ? "" : ", chol FAILED", best, lz_skipped);
    }
  }
  // After lazy exit checks, Zc still holds the final R-step multiplier.
  // The inherited cuts are already in L. A fresh check must use their
  // constant once, and the original shift for integer leaf evaluation.
  if (par.frozen_rc && par.frozen_rc->visits > 0 && warm_call && par.warm_primal &&
      par.L_add && !yc && !par.elim && !par.prototype_cert && !w.want_red &&
      m <= RCBound::max_free && par.time_limit <= 0 && std::isfinite(cutoff) &&
      res.iterations > 0 && status != DNN_ERROR && status != DNN_FATHOMED && best <= cutoff) {
    const FrozenRC &f = *par.frozen_rc;
    RCProbe &probe = res.frozen_probe;
    probe.iteration = res.iterations;
    probe.best = best;
    const double t = thread_cpu();
    try {
      CertInfo ci;
      const double lb = certify(w, Zc, scale, (double)sumabsL, DNN_POLY_GL, DNN_LAP_EXACT, 0, 0, ci);
      if (ci.chol_ok && std::isfinite(lb) && ci.margin >= 0) {
        LowerSum gl;
        gl.add(lb);
        gl.add(-f.hsum);
        gl.add(f.shift);
        gl.add(-f.assembly_error);
        probe.gl = gl.lower();
        RCCertificate cert;
        RCBound rc;
        probe.ready = builder.pack_rc(w.L, Zc, scale, f.shift, f.hsum, f.assembly_error, m, ci, cert, &rc);
        if (probe.ready) {
          probe.scale = cert.scale;
          probe.gl_loss = rc.gl_loss;
        }
        probe.proved = probe.ready && rc.fathom(f.visits);
        probe.visits = rc.nodes;
      }
    } catch (const std::bad_alloc &) {
      // Keep the ordinary result on failure, just as on a budget miss.
    }
    probe.cpu = thread_cpu() - t;
    if (probe.proved) {
      best = floor(cutoff) + 1;
      status = DNN_FATHOMED;
    }
  }
  if (par.rc_out && yc && m <= RCBound::max_free && !par.elim && !par.L_add && !par.prototype_cert &&
      status != DNN_ERROR && status != DNN_FATHOMED && std::isfinite(cutoff) && best <= cutoff) {
    const double t = thread_cpu();
    try {
      builder.cp_certificate(w, *yc, Zc, scale, beta, shift, (double)sumabsL, *par.rc_out, par.rc_exit);
    } catch (const std::bad_alloc &) {
      // The optional postprocessor cannot prove anything without its matrix.
    }
    par.rc_out->cpu = thread_cpu() - t;
  }
  if (par.verbose && cross_max > 0)
    printf("admm cross: %d extra certificates\n", cross_extra);
  if (par.verbose >= 2)
    printf("profile (s): forward %.3f  eig %.3f  expand %.3f  Y/Z-step %.3f  certify %.3f\n",
           w.prof[0], w.prof[1], w.prof[2], w.prof[3], w.prof[4]);
  if (par.verbose >= 2 && yc) printf("profile (s): cp projection %.3f (inside Y/Z-step)\n", cp_cpu);
  if (par.verbose >= 2 && par.eig_mode == DNN_EIG_SUBSPACE)
    printf("eig split (s): full ssyevd %.3f (%d refreshes, K=%d)  filter+RR %.3f (%d steps, mean kb %.0f, mean nneg %.0f)  form R %.3f\n",
           w.prof[5], w.n_refresh, w.K, w.prof[6], w.n_sub,
           w.n_sub ? (double)w.sum_kb / w.n_sub : 0.0, w.n_sub ? (double)w.sum_nneg / w.n_sub : 0.0,
           w.prof[7]);
  if (par.verbose >= 2 && par.eig_mode == DNN_EIG_SUBSPACE)
    printf("refresh split (s): ssytrd %.3f  sstedc %.3f  sormtr %.3f\n", w.rsp[0], w.rsp[1], w.rsp[2]);
  if (par.verbose >= 2 && par.eig_mode == DNN_EIG_SUBSPACE && w.n_sub > 0) {
    const double ns = w.n_sub, nr = std::max(1, w.n_sub + w.n_refresh);
    printf("step split (ms per subspace step): weyl %.1f  convert %.1f  pack %.1f  W*Y %.1f  cheb %.1f  cholqr %.1f  rr-gemm %.1f  rr-eig %.1f  x-upd %.1f\n",
           w.sp[0] / nr, w.sp[1] / nr, w.sp[2] / ns, w.sp[3] / ns, w.sp[4] / ns, w.sp[5] / ns, w.sp[6] / ns, w.sp[7] / ns, w.sp[8] / ns);
    printf("form R (ms per iteration): F %.1f  syrk %.1f  symmetrize %.1f\n", w.sp[9] / nr, w.sp[10] / nr, w.sp[11] / nr);
  }
  if (par.verbose >= 2 && par.eig_mode == DNN_EIG_SUBSPACE)
    printf("refresh reasons: scheduled %d  weyl bound %d  block too small %d  factorization failed %d  (block grown %d times)\n",
           w.ref_sched, w.ref_weyl, w.ref_small, w.ref_fail, w.n_grow);
  res.status = status;
  res.lb = best;
  res.primal = obj;
  if (par.child_bounds && status != DNN_FATHOMED && !red_best.empty()) {
    res.child_lb.resize((size_t)m * m);
    for (size_t t = 0; t < (size_t)m * m; t++) {
      LowerSum c;   // lbs + r_ij + shift, rounded down
      c.add(lbs_best);
      c.add(red_best[t]);
      c.add(shift);
      res.child_lb[t] = c.lower();
    }
  }
  if (save) {
    save->m = m;
    save->scale = scale;
    save->Z = std::move(w.Z);
    save->Y = std::move(w.Y);
    if (par.save_basis && par.eig_mode == DNN_EIG_SUBSPACE && w.have_basis && w.kb > 0) {
      save->K = w.K;
      save->kb = w.kb;
      save->theta_top = w.theta_top;
      save->lam_hi = w.lam_hi;
      save->eval0 = (double)w.evalsf[0];
      save->Xs.assign(w.Xs.data(), w.Xs.data() + (size_t)w.K * w.kb);
      save->vtop = std::move(w.vtop);
    } else {
      save->K = save->kb = 0;
      save->Xs.clear(); save->Xs.shrink_to_fit();
      save->vtop.clear(); save->vtop.shrink_to_fit();
    }
  }
  res.cpu = thread_cpu() - t0;
  return res;
}
