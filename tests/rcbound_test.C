// Independent enumeration checks for the two-level residual certificate.
#include "rcbound.h"
#include "dnn.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <numeric>
#include <random>
#include <stdexcept>
#include <vector>

namespace {
using I = long long;
constexpr I inf = 1LL << 60;
using Perm = std::vector<int>;
using Status = RCBound::ChildStatus;

void check(bool ok, const char *why)
{
  if (!ok) throw std::runtime_error(why);
}

void no_witness(const RCBound::ChildResult &r, Status expected)
{
  check(r.status == expected, "wrong search status");
  check(r.permutation.empty(), "unexpected search witness");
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
  double *operator[](int i) { return rows[i]; }
};

RCCertificate zero(int m)
{
  RCCertificate c;
  c.m = m;
  c.matrix.resize((m*m+1)*(m*m+1));
  return c;
}

// For the test sizes, enumeration can solve the two levels of GL
// independently of the kernel's Hungarian solver and variable order.
I lap(const std::vector<I> &a, int n)
{
  Perm p(n);
  std::iota(p.begin(), p.end(), 0);
  I best = inf;
  do {
    I v = 0;
    for (int i = 0; i < n; ++i) v += a[i*n+p[i]];
    best = std::min(best, v);
  } while (std::next_permutation(p.begin(), p.end()));
  return best;
}

I gl(const RCCertificate &c)
{
  int m = c.m, n = m*m + 1;
  const auto &a = c.matrix;
  std::vector<I> outer;
  for (int i = 0; i < m; ++i)
    for (int j = 0; j < m; ++j) {
      int r = 1 + i*m + j;
      std::vector<I> inner;
      for (int k = 0; k < m; ++k) if (k != i)
        for (int l = 0; l < m; ++l) if (l != j)
          inner.push_back(a[r*n + 1 + k*m + l]);
      outer.push_back(a[r] + a[r*n] + a[r*n+r] + lap(inner, m-1));
    }
  return a[0] + lap(outer, m);
}

void packing()
{
  constexpr I limit = RCCertificate::limit, cap = RCCertificate::max_scale;
  auto c = zero(2);
  std::vector<double> obj(c.matrix.size()), z(obj.size());
  // The residual can be small even when the objective is large. Scale
  // after combining the terms, and round negative fractions down too.
  obj[0] = 1e10;
  z[0] = -5e9;
  obj[1] = -.5 / cap;
  z[2] = .75 / cap;
  for (I s = 256; s <= cap; s *= 2) {
    for (int sign : {-1, 1}) {
      z.back() = sign * limit / (2.0 * s);
      check(c.pack(obj, z.data(), 2, true), "failed to pack representable residual");
      check(c.scale == s && c.matrix.back() == sign * limit, "wrong automatic scale");
      check(c.matrix[0] == 0 && c.matrix[1] == -1 && c.matrix[2] == (s == cap),
            "residual rounding");
    }
  }
  check(c.pack(obj, z.data(), 2, false) && c.scale == 256 && c.matrix[2] == 0,
        "fixed scale after automatic packing");

  // The positive endpoint has nearly one tick of extra headroom. A
  // negative value of the same magnitude must halve the selected scale.
  z.back() = 0;
  obj[3] = (limit + .5) / cap;
  check(c.pack(obj, z.data(), 2, true) && c.scale == cap && c.matrix[3] == limit,
        "positive fractional endpoint");
  obj[3] = -obj[3];
  check(c.pack(obj, z.data(), 2, true) && c.scale == cap / 2 && c.matrix[3] == -limit / 2 - 1,
        "negative fractional endpoint");
  for (double value : {double(NAN), HUGE_VAL, -HUGE_VAL, (limit + 1.0) / 256, -(limit + 1.0) / 256}) {
    obj[3] = value;
    for (bool automatic : {false, true})
      check(!c.pack(obj, z.data(), 2, automatic) && c.matrix.empty(), "unsafe or stale residual");
  }
}

void exhaustive(I scale, bool nonnegative = false)
{
  std::mt19937 rng(290417);
  RCBound bound;
  int count = 0;
  for (int m = 2; m <= 7; ++m)
    for (int trial = 0; trial < 12; ++trial) {
      int n = m*m + 1;
      auto c = zero(m);
      c.scale = scale;
      for (I &x : c.matrix) x = I(rng() % (16*scale + 1)) - 8*scale;
      Matrix A(m), B(m), C(m);
      for (int i = 0; i < m; ++i)
        for (int j = 0; j < m; ++j) {
          A[i][j] = int(rng() % 11) - (nonnegative ? 0 : 5);
          B[i][j] = int(rng() % 15) - (nonnegative ? 0 : 7);
          C[i][j] = int(rng() % 19) - 9;
          if (trial % 3 && j < i) {
            A[j][i] = A[i][j] += trial % 3 == 1 ? .5 : 0;
            B[j][i] = B[i][j] += trial % 3 == 2 ? .5 : 0;
          }
        }
      int shift = trial * 14 - 105;
      Perm p(m);
      std::iota(p.begin(), p.end(), 0);
      I opt = inf;
      std::vector<I> forced(m*m, inf), residuals;
      c.offset = inf;
      do {
        double q = shift;
        std::vector<int> used = {0};
        for (int i = 0; i < m; ++i) {
          q += C[i][p[i]];
          for (int j = 0; j < m; ++j) q += A[i][j] * B[p[i]][p[j]];
          used.push_back(1 + i*m + p[i]);
        }
        I value = static_cast<I>(q);
        opt = std::min(opt, value);
        for (int i = 0; i < m; ++i) {
          I &f = forced[i*m+p[i]];
          f = std::min(f, value);
        }
        I ticks = 0;
        for (int r : used) for (int t : used) ticks += c.matrix[r*n+t];
        residuals.push_back(ticks);
        // Choose an offset making this a valid pointwise lower bound.
        c.offset = std::min(c.offset, value - static_cast<I>(std::ceil(ticks / double(scale))));
      } while (std::next_permutation(p.begin(), p.end()));
      c.poly = gl(c) / double(scale);
      // Score witnesses in the original row -> column convention, independently
      // of the inverse permutation and doubled matrices in the search.
      auto verify = [&](const Perm &w, I expected) {
        Perm sorted = w;
        std::sort(sorted.begin(), sorted.end());
        check(sorted == p, "invalid permutation");
        double obj = shift;
        for (int i = 0; i < m; ++i) {
          obj += C[i][w[i]];
          for (int j = 0; j < m; ++j) obj += A[i][j] * B[w[i]][w[j]];
        }
        check(obj == expected, "incorrect minimizing permutation");
      };
      for (double cutoff : {opt - .95, double(opt), opt + .05, opt + 60.05}) {
        check(bound.init(c, &A.a, &B.a, &C.a, shift, cutoff), "initialization");
        check(bound.nodes == 0 && bound.leaves == 0, "stale counters");
        Perm completion;
        double result = bound.improve(opt - 1000, 100000, &completion);
        if (opt <= cutoff) {
          verify(completion, opt);
        } else {
          check(completion.empty(), "no permutation expected when cutoff clears");
        }
        check(result == std::min(double(opt), std::floor(cutoff)+1), "parent bound");
        I leaves = 0;
        for (I t : residuals)
          if (c.offset + t / double(scale) <= std::floor(cutoff)) ++leaves;
        check(bound.leaves == leaves, "affordable leaves");
        I before = bound.nodes;
        check(bound.fathom(100000) == (opt > cutoff), "direct cutoff proof");
        I visits = bound.nodes - before;
        before = bound.nodes;
        I previous_leaves = bound.leaves;
        auto direct = bound.direct(100000);
        check(bound.nodes - before == visits && bound.leaves - previous_leaves == leaves,
              "direct search changed traversal");
        if (opt > cutoff) {
          no_witness(direct, Status::Excluded);
        } else {
          check(direct.status == Status::Solved && direct.value == opt, "direct optimum");
          verify(direct.permutation, opt);
        }
        // A deliberately loose base keeps the 4,000-visit prefix below
        // every affordable permutation. The remaining 16,000 visits
        // suffice for the full seven-index tree (13,700 visits). Thus
        // even tiny cases exercise the joint walk at the real cutoff.
        before = bound.nodes;
        completion.assign(1, -1);
        check(bound.improve_split(opt - 250000000., 20000, &completion) == result,
              "split parent bound");
        check(bound.nodes - before > 4000 && bound.nodes - before <= 20000, "split budget");
        if (opt <= cutoff) verify(completion, opt);
        else check(completion.empty(), "split exclusion leaked witness");
        for (int i = 0; i < m; ++i)
          for (int j = 0; j < m; ++j) {
            bool expected = forced[i*m+j] > cutoff;
            check(!bound.exclude(i, j, 0) || expected, "forced LAP excluded optimum");
            check(bound.exclude(i, j, 100000) == expected, "child bound");
            auto verify_child = [&](const RCBound::ChildResult &child) {
              if (expected) {
                no_witness(child, Status::Excluded);
              } else {
                check(child.status == Status::Solved, "missing child proof");
                check(child.value == forced[i*m+j], "incorrect child optimum");
                verify(child.permutation, child.value);
                check(child.permutation[i] == j, "child witness violated forced assignment");
              }
            };
            verify_child(bound.screen(i, j, 100000));
            before = bound.nodes;
            verify_child(bound.retry(i, j, 100000));
            // A forced LAP can exclude at zero visits. Otherwise stop
            // one visit before the proof and check for a stale witness.
            const int used = static_cast<int>(bound.nodes - before);
            if (used) {
              before = bound.nodes;
              no_witness(bound.retry(i, j, used-1), Status::Limited);
              check(bound.nodes - before == used-1, "interrupted retry budget");
            } else check(expected, "retry found witness without visiting a leaf");
          }
        ++count;
      }
    }
  std::printf("scale=%lld %s: %d exhaustive parent bounds, cutoff proofs, leaf counts and child retries passed\n",
              scale, nonnegative ? "nonnegative products" : "signed products", count);
}

void limits()
{
  RCBound bound;
  check(!bound.fathom(100), "uninitialized proof");
  no_witness(bound.direct(5), Status::Invalid);
  no_witness(bound.screen(0, 0, 5), Status::Invalid);
  no_witness(bound.retry(0, 0, 5), Status::Invalid);
  Matrix A(3);
  auto c = zero(3);
  c.matrix[0] = 120000 * 256;
  c.poly = 120000;
  check(bound.init(c, &A.a, &A.a, &A.a, 180000, 149999.05), "cap setup");
  check(bound.improve(0, 0) == 0, "no visits");
  check(bound.improve(0, 2) == 100000 && bound.nodes == 2, "partial second stage");
  check(!bound.exclude(0, 0, 3) && bound.nodes == 5, "interrupted child");
  check(bound.exclude(0, 0, 5) && bound.nodes == 10, "exact child visit cap");
  check(bound.improve(0, 17) == 150000, "shared stage cap");
  check(!bound.exclude(-1, 0, 10) && !bound.exclude(1, 3, 10), "indices");

  // Directly testing the final target takes 1 + 3 + 6 + 6 visits.
  // The staged search above also spends one visit at 100000.
  check(bound.init(c, &A.a, &A.a, &A.a, 180000, 149999.05), "direct cap setup");
  check(!bound.fathom(0) && !bound.fathom(-1) && bound.nodes == 0, "empty proof budget");
  check(!bound.fathom(15) && bound.nodes == 15, "interrupted proof");
  check(bound.fathom(16) && bound.nodes == 31, "exact proof visit cap");
  no_witness(bound.direct(15), Status::Limited);
  no_witness(bound.direct(16), Status::Excluded);

  Perm witness;
  check(bound.init(zero(3), &A.a, &A.a, &A.a, 1, 3.05), "witness setup");
  check(bound.improve(0, 16, &witness) == 1 && witness.size() == 3, "completed witness");
  check(bound.improve(0, 15, &witness) == 0 && witness.empty(), "partial stage leaked witness");

  // Force row 1 to column 0. The first leaf (visit 3) costs 2. The
  // second leaf (visit 5) improves it to 1 on the last permitted visit.
  Matrix C(3);
  C[0][1] = 1;
  check(bound.init(zero(3), &A.a, &A.a, &C.a, 1, 3.05), "child witness setup");
  no_witness(bound.screen(1, 0, 3), Status::Limited);
  check(bound.nodes == 3 && bound.leaves == 1, "expected interruption after first child leaf");
  auto child = bound.screen(1, 0, 5);
  check(bound.nodes == 8 && bound.leaves == 3, "completed on exact child budget");
  check(child.status == Status::Solved && child.value == 1 && child.permutation == Perm{2, 0, 1},
        "child witness on final visit");
  no_witness(bound.screen(1, 0, 4), Status::Limited);
  no_witness(bound.screen(1, 0, 0), Status::Limited);
  no_witness(bound.screen(1, 0, -1), Status::Invalid);
  no_witness(bound.screen(-1, 0, 5), Status::Invalid);
  no_witness(bound.screen(1, 3, 5), Status::Invalid);
  no_witness(bound.retry(1, 0, 3), Status::Limited);
  no_witness(bound.retry(1, 0, 0), Status::Limited);
  no_witness(bound.retry(1, 0, -1), Status::Invalid);
  no_witness(bound.retry(-1, 0, 5), Status::Invalid);
  no_witness(bound.retry(1, 3, 5), Status::Invalid);
  auto retried = bound.retry(1, 0, 5);
  check(retried.status == Status::Solved && retried.value == 1 &&
        retried.permutation == child.permutation, "retry witness on final visit");
  check(bound.init(zero(3), &A.a, &A.a, &C.a, 1, .05), "child exclusion setup");
  no_witness(bound.screen(1, 0, 5), Status::Excluded);
  check(child.permutation == Perm{2, 0, 1}, "later search changed saved child witness");

  // At the final target all six leaves are affordable. Only the last
  // permutation realizes the minimum, despite earlier improving leaves.
  for (int i = 0; i < 3; ++i)
    for (int j = 0; j < 3; ++j) C[i][j] = (i + j != 2);
  check(bound.init(zero(3), &A.a, &A.a, &C.a, 1, 3.05), "direct witness setup");
  no_witness(bound.direct(-1), Status::Invalid);
  no_witness(bound.direct(0), Status::Limited);
  check(!bound.nodes && !bound.leaves, "empty direct search counted visits");
  no_witness(bound.direct(15), Status::Limited);
  check(bound.nodes == 15 && bound.leaves == 5, "direct interruption after five leaves");
  auto direct = bound.direct(16);
  check(bound.nodes == 31 && bound.leaves == 11, "direct exact visit cap");
  check(direct.status == Status::Solved && direct.value == 1 && direct.permutation == Perm{2, 1, 0},
        "direct witness on final visit");
  no_witness(bound.direct(4), Status::Limited);
  no_witness(bound.direct(0), Status::Limited);
  check(direct.permutation == Perm{2, 1, 0}, "later search changed saved direct witness");

  auto rejects = [&](const RCCertificate &bad, double shift = 0, double cutoff = 0) {
    check(!bound.init(bad, &A.a, &A.a, &A.a, shift, cutoff), "failed to reject invalid data");
    check(!bound.fathom(100) && !bound.exclude(0, 0, 100) && bound.improve(-12, 100) == -12, "stale proof");
    no_witness(bound.screen(0, 0, 5), Status::Invalid);
    no_witness(bound.retry(0, 0, 5), Status::Invalid);
    check(bound.improve_split(-12, 100, &witness) == -12 && witness.empty(), "stale split proof");
    no_witness(bound.direct(5), Status::Invalid);
  };
  rejects(c, .1); rejects(c, 0, HUGE_VAL);
  A[1][1] = .5; rejects(c);
  A[1][1] = NAN; rejects(c);
  A[1][1] = 1000001; rejects(c);
  A[1][1] = 0;
  // Use conforming matrices so only the dimension can cause rejection.
  const int over = RCBound::max_free + 1;
  Matrix z(over);
  check(!bound.init(zero(over), &z.a, &z.a, &z.a, 0, 0), "oversize certificate accepted");
  auto bad = c;
  bad.poly = NAN; rejects(bad);
  bad = c; bad.poly += 1; rejects(bad);
  bad = c; bad.matrix[1] = 1000000000001LL; rejects(bad);
  bad = c; bad.matrix.pop_back(); rejects(bad);
  bad = zero(3);
  for (I s : {-256LL, 0LL, 128LL, 768LL, 2 * RCCertificate::max_scale}) {
    bad.scale = s;
    rejects(bad);
  }
  bad.scale = RCCertificate::max_scale;
  bad.poly = .001; // within the old tolerance, too far above GL at this scale
  rejects(bad);

  // Exercise both signs of the largest possible (cutoff - offset)
  // and an opposing GL term, including a forced-child subtraction.
  constexpr I limit = RCCertificate::limit;
  for (I sign : {-1LL, 1LL}) {
    c = zero(3);
    c.scale = RCCertificate::max_scale;
    c.offset = sign * limit;
    std::fill(c.matrix.begin(), c.matrix.end(), sign * limit);
    c.poly = gl(c) / double(c.scale);
    std::fill(C.values.begin(), C.values.end(), limit);
    check(bound.init(c, &A.a, &A.a, &C.a, 0, -c.offset), "extreme cutoff setup");
    no_witness(bound.direct(16), Status::Excluded);
    no_witness(bound.screen(0, 0, 5), Status::Excluded);
    check(bound.leaves == (sign > 0 ? 0 : 8), "extreme budget");
    no_witness(bound.retry(0, 0, 5), Status::Excluded);
  }
}

void forced_dual()
{
  // The certificate is exactly the linear objective. After forcing
  // 0 -> 1 every free B index has a zero-cost option, but row 1 must
  // still pay at least 4. The forced LAP uses up that entire budget.
  Matrix z(4), C(4);
  C[1][0] = 4; C[1][2] = 5; C[1][3] = 6;
  C[2][3] = 2; C[3][0] = 2; C[3][2] = 1;
  auto c = zero(4);
  for (int i = 0; i < 4; ++i)
    for (int j = 0; j < 4; ++j)
      c.matrix[1 + 4*i + j] = static_cast<I>(C[i][j]) * c.scale;
  RCBound bound;
  check(bound.init(c, &z.a, &z.a, &C.a, 0, 4.05), "forced dual setup");
  no_witness(bound.screen(0, 1, 4), Status::Limited);
  auto retry = bound.retry(0, 1, 4);
  check(retry.status == Status::Solved && retry.value == 4 &&
        retry.permutation == Perm{1, 0, 2, 3}, "forced dual retry");
  no_witness(bound.screen(0, 1, 4), Status::Limited);
}

void split_limits()
{
  RCBound bound;
  Matrix A(3), B(3), C(3);
  auto c = zero(3);
  c.matrix[0] = 120000 * 256;
  c.poly = 120000;
  Perm witness{9};
  check(bound.init(c, &A.a, &B.a, &C.a, 180000, 149999.05), "joint cutoff setup");
  check(bound.improve_split(0, 0, &witness) == 0 && witness.empty() && !bound.nodes,
        "empty split budget");
  check(bound.improve_split(0, -1) == 0 && !bound.nodes, "negative split budget");
  // The certificate alone cannot clear the final target. The true
  // objective's constant does so in one visit, even with zero prefix.
  check(bound.improve_split(0, 1) == 150000 && bound.nodes == 1, "joint shortcut");
  check(bound.improve_split(0, 10) == 150000 && bound.nodes == 4, "split capped prefix");

  // Signed free products disable the nonnegative shortcut. The prefix
  // clears 100000 in one visit, interrupts the next stage after two visits,
  // then the final walk needs 16 visits. A partial minimum is inadmissible.
  A[0][1] = -1;
  std::fill(B.values.begin(), B.values.end(), 1);
  check(bound.init(c, &A.a, &B.a, &C.a, 120002, 149999.05), "split witness setup");
  witness.assign(1, -1);
  check(bound.improve_split(0, 18, &witness) == 100000 && witness.empty() &&
        bound.nodes == 18 && bound.leaves == 5, "lost first stage or leaked partial result");
  check(bound.improve_split(0, 19, &witness) == 120001 && bound.nodes == 37,
        "split last available visit");
  std::sort(witness.begin(), witness.end());
  check(witness == Perm{0, 1, 2}, "split completion missing");
  // With enough visits to finish the prefix, skip the joint walk even
  // for a caller that did not request a witness.
  check(bound.improve_split(0, 85) == 120001 && bound.nodes == 54, "duplicated finished prefix");
}

void boundary(int m, I scale = 256)
{
  // Only an m-cycle and its last-two swap are cheap at the outer
  // level. The cycle pays exactly one unit and the swap one tick more.
  const int n = m*m + 1, last = m - 1, prev = m - 2;
  Matrix z(m), C(m);
  auto c = zero(m);
  c.scale = scale;
  auto label = [m](int i, int j) { return 1 + j*m + i; };
  for (int i = 0; i < m; ++i)
    for (int j = 0; j < m; ++j) {
      C[j][i] = 1000;
      c.matrix[label(i, j)] = scale + 1;
    }
  for (int i = 0; i < m; ++i) {
    int j = (i+1)%m;
    C[j][i] = 0;
    c.matrix[label(i, j)] = 0;
  }
  C[last][prev] = 1;
  C[0][prev] = C[last][last] = 1;
  c.matrix[label(prev,0)] = c.matrix[label(last,last)] = 0;
  for (int swap = 0; swap < 2; ++swap) {
    int x = label(prev, swap ? 0 : last), y = label(last, swap ? last : 0);
    c.matrix[x*n+y] = scale / 2;
    c.matrix[y*n+x] = scale / 2 + swap;
  }
  RCBound bound;
  check(bound.init(c, &z.a, &z.a, &C.a, 0, 1.05), "cycle setup");
  Perm witness;
  check(bound.improve(-5, 1000, &witness) == 1 && bound.leaves == 1, "cycle tie");
  check(witness.size() == static_cast<size_t>(m), "cycle witness missing");
  for (int i = 0; i < m; ++i) check(witness[(i+1)%m] == i, "cycle witness");
  check(bound.exclude(0, prev, 0), "directed inner costs");
  no_witness(bound.retry(0, prev, 0), Status::Excluded);
  check(!bound.exclude(last, prev, 1000), "cycle retained");
  check(!bound.exclude(0, last, 1000), "highest column retained");
  auto child = bound.screen(0, last, 1000);
  check(child.status == Status::Solved && child.value == 1 && child.permutation == witness,
        "highest column child witness");

  // Extremal signed data. Large products cancel even at full size.
  for (int i = 0; i < m; ++i)
    for (int j = 0; j < m; ++j) {
      C[i][j] = i < m/2 ? 1000000000000LL : -1000000000000LL;
      z[i][j] = 1000000;
    }
  std::fill(c.matrix.begin(), c.matrix.end(), -1000000000000LL);
  c.poly = -(m+1LL)*(m+1)*1000000000000LL / double(scale);
  check(bound.init(c, &z.a, &z.a, &C.a, -1e12, 1e12), "large products");
  check(bound.improve(0, 100) == 0 && bound.leaves > 0, "interrupted enumeration");
  std::printf("m=%d cycle, witness, pair costs and large products passed\n", m);
}

void mixed_domains(int m)
{
  // Only {0, mid, last} can move. At 65 and above the six affordable
  // permutations branch across both mask words, including bits 63 and 64
  // at m=65. The unique optimum is a non-self-inverse three-cycle.
  const int n = m*m + 1, mid = std::min(63, m-2), last = m-1;
  auto moves = [=](int i) { return i == 0 || i == mid || i == last; };
  auto label = [=](int i, int j) { return 1 + i*m + j; };
  Perm opt(m);
  std::iota(opt.begin(), opt.end(), 0);
  opt[0] = mid; opt[mid] = last; opt[last] = 0;
  Matrix A(m), B(m), C(m);
  auto c = zero(m);
  for (int i = 0; i < m; ++i)
    for (int j = 0; j < m; ++j) {
      // The quadratic sum cancels for every permutation. At 80 the
      // absolute partial sum before division by four exceeds 2^53.
      A[i][j] = 1000000;
      B[i][j] = (i < m/2 ? 1000000 : i >= m-m/2 ? -1000000 : 0);
      const bool allowed = i == j || (moves(i) && moves(j));
      C[i][j] = allowed ? (j != opt[i]) : 1000;
      const int r = label(i, j);
      c.matrix[r] = allowed ? 0 : 257;
      // Every inner LAP has a zero matching (identity with i,j swapped).
      // Positive off-diagonals avoid cubic work on all-zero inner LAPs.
      I *row = &c.matrix[r*n];
      std::fill(row + 1, row + n, 1);
      row[r] = row[label(j, i)] = 0;
      for (int k = 0; k < m; ++k) row[label(k, k)] = 0;
      for (int k : {0, mid, last})
        for (int l : {0, mid, last}) row[label(k, l)] = 0;
    }
  // The winning pair pays exactly one unit. Its two inner LAPs can
  // avoid that pair by interchanging the other two moving indices.
  int x = label(last, 0), y = label(mid, last);
  c.matrix[x*n+y] = 129;
  c.matrix[y*n+x] = 127;
  RCBound bound;
  check(bound.init(c, &A.a, &B.a, &C.a, 1, 1.05), "mixed setup");
  // m-3 singleton choices, followed by 1+3+6+6 visits on the block.
  const int visits = m-3 + 16;
  no_witness(bound.direct(visits-1), Status::Limited);
  check(bound.nodes == visits-1 && bound.leaves == 5, "mixed interruption");
  auto direct = bound.direct(visits);
  check(direct.status == Status::Solved && direct.value == 1 && direct.permutation == opt &&
        bound.nodes == 2*visits-1 && bound.leaves == 11, "mixed direct witness");
  check(!bound.fathom(visits), "wrong mixed cutoff proof");
  Perm witness;
  check(bound.improve(0, visits, &witness) == 1 && witness == opt, "mixed parent witness");
  check(bound.improve(0, visits-1, &witness) == 0 && witness.empty(), "mixed partial parent");
  // The staged prefix is too short even to clear the singleton rows.
  check(bound.improve_split(0, 2*visits, &witness) == 1 && witness == opt,
        "mixed split parent witness");
  const int forced = m-3 + 5;
  for (int i : {0, mid, last}) {
    no_witness(bound.screen(i, opt[i], forced-1), Status::Limited);
    auto child = bound.screen(i, opt[i], forced);
    check(child.status == Status::Solved && child.value == 1 && child.permutation == opt,
          "mixed forced witness");
    no_witness(bound.screen(i, i, forced), Status::Excluded);
    auto retry = bound.retry(i, opt[i], forced);
    check(retry.status == Status::Solved && retry.value == 1 && retry.permutation == opt,
          "mixed retry witness");
    no_witness(bound.retry(i, i, forced), Status::Excluded);
    no_witness(bound.retry(i, opt[i], m-1), Status::Limited);
  }
  if (m == RCBound::max_free) {
    check(bound.init(c, &A.a, &B.a, &C.a, 2, 1.05), "mixed exclusion setup");
    check(!bound.fathom(visits-1) && bound.fathom(visits), "mixed exact proof cap");
    no_witness(bound.direct(visits), Status::Excluded);
  }
  std::printf("m=%d six permutations, exact budgets and forced witnesses passed\n", m);
}

void probe_policy()
{
  RCProbePolicy p{.00125, .001, true};
  check(!p.wide(8000, 7990, p.cp_gap) && p.wide(8000, 7989, p.cp_gap), "CP threshold");
  check(p.wide(-8000, -8011, p.cp_gap) && !p.wide(0, -.001, p.cp_gap), "signed gap");
  check(!p.wide(1, -HUGE_VAL, 0), "disabled gate");
  double high = -HUGE_VAL;
  check(!p.after_gl(8000, -HUGE_VAL, high) && high == -HUGE_VAL, "no GL value");
  auto skipped = [&](double gl, const char *reason) {
    const char *why = p.after_gl(8000, gl, high);
    return why && std::string(why) == reason;
  };
  check(skipped(7991, "gl") && high == 7991, "observe a wide GL");
  check(!p.after_gl(8000, 7992, high), "GL threshold");
  check(skipped(7992, "record"), "strict record");
  check(!p.after_gl(8000, 7995, high) && skipped(7994, "record") && high == 7995,
        "compare to high, not last");
  check(!RCProbePolicy{}.after_gl(8000, 7980, high), "all gates off");
}
} // namespace

int main()
{
  probe_policy();
  packing();
  for (I scale : {256LL, 1024LL, RCCertificate::max_scale}) exhaustive(scale);
  exhaustive(RCCertificate::max_scale, true);
  limits();
  forced_dual();
  split_limits();
  for (int m : {50, 57}) boundary(m);
  boundary(60, RCCertificate::max_scale);
  for (int m : {60, 61, 63, 64, 65, 79, 80}) mixed_domains(m);
  std::puts("visit limits and invalid inputs passed");
}
