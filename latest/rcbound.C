#include "rcbound.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <new>

namespace {
using I = long long;
using Bits = std::uint64_t;
constexpr int N = RCBound::max_free;
static_assert(N < 64, "m and its bit mask must fit");
using Matrix = I[N][N];
constexpr I scale = 256;
constexpr I limit = 1000000000000LL;
constexpr I inf = 1LL << 60;
Bits bit(int i) { return Bits(1) << i; }
int first(Bits x) { return __builtin_ctzll(x); }

// The Hungarian method as in dnn.C, but on signed integers. Return a
// matching dual value and replace the input by nonnegative reduced costs.
// With |c| <= H each u is in [-H,H] (a free column still has v=0),
// matched v is in [-2H,0] and a reduced cost is at most 4H. The largest
// input to any LAP below is (4*(N+2)+8)*limit. Even the sum of N
// reduced costs in that LAP stays below the sentinel.
static_assert(4 * N * (4 * (N + 2) + 8) * limit < inf, "LAP cost range");
bool reduce_lap(int n, Matrix &cost, I &value)
{
  I u[N + 1] = {}, v[N + 1] = {};
  int p[N + 1] = {}, way[N + 1] = {};
  for (int i = 1; i <= n; ++i) {
    I d[N + 1];
    std::fill(d, d + n + 1, inf);
    bool used[N + 1] = {};
    p[0] = i;
    int j = 0;
    do {
      used[j] = true;
      int r = p[j], next = 0;
      I delta = inf;
      for (int h = 1; h <= n; ++h) {
        if (used[h]) continue;
        I x = cost[r - 1][h - 1] - u[r] - v[h];
        if (x < d[h]) { d[h] = x; way[h] = j; }
        if (d[h] < delta) { delta = d[h]; next = h; }
      }
      if (!next) return false;
      for (int h = 0; h <= n; ++h) {
        if (used[h]) { u[p[h]] += delta; v[h] -= delta; }
        else d[h] -= delta;
      }
      j = next;
    } while (p[j]);
    do {
      int h = way[j];
      p[j] = p[h];
      j = h;
    } while (j);
  }

  value = 0;
  for (int j = 1; j <= n; ++j) {
    value += u[j] + v[j];
    for (int i = 1; i <= n; ++i) {
      I &entry = cost[i - 1][j - 1];
      entry -= u[i] + v[j];
      if (entry < 0 || (p[j] == i && entry != 0)) return false;
    }
  }
  return value == -v[0];
}

bool square(const MAT *a, unsigned m)
{
  if (!a || !a->me || a->m != m || a->n != m) return false;
  for (unsigned i = 0; i < m; ++i)
    if (!a->me[i]) return false;
  return true;
}

bool whole(double x, I max_abs)
{
  return std::isfinite(x) && std::fabs(x) <= max_abs && std::trunc(x) == x;
}
} // namespace

struct RCBound::Impl {
  // Use the inverse permutation: choose a row of A for each column of X
  // (index of B). Transpose the LAPs too, to keep this search order.
  int m, chosen[N], minimizing[N];
  Matrix a2, b2, linear, outer;
  I shift, goal, gl, offset;
  std::vector<I> pair_cost;
  std::unique_ptr<Matrix[]> levels;  // one scratch matrix per recursion depth

  bool objective(const MAT *A, const MAT *B, const MAT *C, double s)
  {
    if (!square(A, m) || !square(B, m) || !square(C, m) || !whole(s, limit))
      return false;
    shift = static_cast<I>(s);
    // symmetrize_QAP can introduce halves on one side. Products off
    // the diagonal then occur in equal pairs, so the sum remains integral.
    bool half_a = false, half_b = false, symmetric = true;
    for (int i = 0; i < m; ++i) {
      for (int j = 0; j < m; ++j) {
        double a = 2 * A->me[i][j], b = 2 * B->me[i][j], c = C->me[i][j];
        if (!whole(a, 2000000) || !whole(b, 2000000) || !whole(c, limit)) return false;
        a2[i][j] = static_cast<I>(a);
        b2[i][j] = static_cast<I>(b);
        linear[j][i] = static_cast<I>(c);
        if (i == j && (a2[i][j] % 2 || b2[i][j] % 2)) return false;
        half_a |= a2[i][j] % 2 != 0;
        half_b |= b2[i][j] % 2 != 0;
        if (j < i && (a2[i][j] != a2[j][i] || b2[i][j] != b2[j][i])) symmetric = false;
      }
    }
    return (!half_a && !half_b) || (symmetric && !(half_a && half_b));
  }

  I evaluate() const
  {
    // At 60 free assignments the absolute partial sums are at most
    // 1.4644e16. Accumulate in integers before the exact division by 4.
    static_assert(4 * (N*N + N + 1) * limit < inf, "QAP cost range");
    I q = 4 * shift;
    for (int i = 0; i < m; ++i) {
      q += 4 * linear[i][chosen[i]];
      for (int j = 0; j < m; ++j)
        q += b2[i][j] * a2[chosen[i]][chosen[j]];
    }
    return q / 4;  // exact by objective()
  }

  // Each selected inner LAP consumes all its row and column potentials
  // once. The same holds for the outer LAP. Thus for EVERY permutation,
  // y' matrix y = gl + sum outer[r] + sum_{r<t} pair_cost[r,t].
  // An unordered pair pays both directed inner reduced costs.
  bool reduce(const RCCertificate &cert)
  {
    const auto &a = cert.matrix;
    const int count = m * m, n = count + 1;
    auto label = [this](int i, int j) { return 1 + j * m + i; };
    if (a.size() != static_cast<size_t>(n * n)) return false;
    for (I v : a)
      if (v < -limit || v > limit) return false;

    pair_cost.assign(count * count, 0);
    levels.reset(new Matrix[m]);
    Matrix &sub = levels[0];
    for (int i = 0; i < m; ++i)
      for (int j = 0; j < m; ++j) {
        int r = label(i, j);
        for (int k = 0; k < m; ++k) if (k != i)
          for (int l = 0; l < m; ++l) if (l != j)
            sub[k - (k > i)][l - (l > j)] = a[r * n + label(k, l)];

        I inner;
        if (!reduce_lap(m - 1, sub, inner)) return false;
        outer[i][j] = a[r * n] + a[r] + a[r * n + r] + inner;
        for (int k = 0; k < m; ++k) if (k != i)
          for (int l = 0; l < m; ++l) if (l != j) {
            int x = i * m + j, y = k * m + l;
            I v = sub[k - (k > i)][l - (l > j)];
            pair_cost[x * count + y] += v;
            pair_cost[y * count + x] += v;
          }
      }
    if (!reduce_lap(m, outer, gl)) return false;
    gl += a[0];
    // A sanity check, not used to raise the integer certificate. Downward
    // quantization loses at most (m+1)^2 ticks in the nested assignments.
    double loss = cert.poly - static_cast<double>(gl) / scale;
    return loss >= -1e-4 && loss <= (m + 1) * (m + 1) / double(scale) + 1e-4;
  }

  // A completion strictly below integral target K must cost <= K-1.
  I budget(I target) const { return scale * (target - 1 - offset) - gl; }

  void fix(int i, int j, Bits rest, Bits cells, const Matrix &cost, Matrix &next)
  {
    chosen[i] = j;
    const I *extra = &pair_cost[(i * m + j) * m * m];
    for (Bits f = rest; f; f &= f - 1) {
      int r = first(f);
      for (Bits g = cells; g; g &= g - 1) {
        int c = first(g);
        next[r][c] = cost[r][c] + extra[r * m + c];
      }
    }
  }

  // False propagates budget exhaustion. No partial subtree proves a bound.
  bool visit(Bits objects, Bits cells, I remaining, const Matrix &cost,
             I &best, int &left, RCBound &stats)
  {
    if (!left) return false;
    --left;
    ++stats.nodes;
    if (remaining < 0) return true;
    if (!objects) {
      ++stats.leaves;
      const I q = evaluate();
      if (q < best) {
        best = q;
        for (int i = 0; i < m; ++i) minimizing[chosen[i]] = i;
      }
      return true;
    }
    I sum = 0, mn[N];
    for (Bits f = objects; f; f &= f - 1) {
      int i = first(f);
      I v = inf;
      for (Bits g = cells; g; g &= g - 1)
        v = std::min(v, cost[i][first(g)]);
      sum += v;
      if (sum > remaining) return true;
      mn[i] = v;
    }
    // Reserve each other row's minimum, then branch on the smallest
    // domain. Every free column must occur in at least one such domain.
    int i = -1, count = m + 1;
    Bits options = 0, covered = 0;
    for (Bits f = objects; f; f &= f - 1) {
      int r = first(f);
      Bits ok = 0;
      for (Bits g = cells; g; g &= g - 1)
        if (cost[r][first(g)] <= remaining - sum + mn[r]) ok |= g & -g;
      if (!ok) return true;
      covered |= ok;
      int n = __builtin_popcountll(ok);
      if (n < count) { count = n; i = r; options = ok; }
    }
    if (covered != cells) return true;
    Bits rest = objects ^ bit(i);
    Matrix &next = levels[__builtin_popcountll(rest)];
    for (Bits h = options; h; h &= h - 1) {
      int j = first(h);
      Bits free = cells ^ bit(j);
      fix(i, j, rest, free, cost, next);
      if (!visit(rest, free, remaining - cost[i][j], next, best, left, stats)) return false;
    }
    return true;
  }
};

RCBound::RCBound() = default;
RCBound::~RCBound() = default;

bool RCBound::init(const RCCertificate &cert, const MAT *A, const MAT *B, const MAT *C,
                   double shift, double cutoff)
{
  impl.reset();
  nodes = leaves = 0;
  if (cert.m < 2 || cert.m > N || !std::isfinite(cert.poly) ||
      cert.offset < -limit || cert.offset > limit ||
      !std::isfinite(cutoff) || std::fabs(cutoff) > limit)
    return false;
  try {
    auto p = std::make_unique<Impl>();
    p->m = cert.m;
    p->goal = static_cast<I>(std::floor(cutoff)) + 1;
    p->offset = cert.offset;
    if (!p->objective(A, B, C, shift) || !p->reduce(cert)) return false;
    impl = std::move(p);
    return true;
  } catch (const std::bad_alloc &) {
    return false;
  }
}

double RCBound::improve(double base, int max_nodes, std::vector<int> *completion)
{
  if (completion) completion->clear();
  if (!impl || max_nodes <= 0 || !std::isfinite(base) ||
      std::fabs(base) > limit || base >= impl->goal) return base;
  // One shared visit budget. Retain each finished stage before increasing
  // the target. Only integral improvements are returned (exact in double).
  I stage = std::min(impl->goal, static_cast<I>(std::ceil(base)) + 100000);
  Bits all = bit(impl->m) - 1;
  while (max_nodes > 0) {
    I best = stage;
    if (!impl->visit(all, all, impl->budget(stage), impl->outer, best, max_nodes, *this)) break;
    base = std::max(base, static_cast<double>(best));
    if (best < stage && completion)
      completion->assign(impl->minimizing, impl->minimizing + impl->m);
    if (best < stage || stage == impl->goal) break;
    stage = std::min(impl->goal, stage + 50000);
  }
  return base;
}

bool RCBound::fathom(int max_nodes)
{
  return direct(max_nodes).status == ChildStatus::Excluded;
}

RCBound::ChildResult RCBound::direct(int max_nodes)
{
  if (!impl || max_nodes < 0) return {};
  Impl &p = *impl;
  Bits all = bit(p.m) - 1;
  I best = p.goal;
  if (!p.visit(all, all, p.budget(p.goal), p.outer, best, max_nodes, *this))
    return {ChildStatus::Limited};
  if (best == p.goal) return {ChildStatus::Excluded};
  return {ChildStatus::Solved, best, {p.minimizing, p.minimizing + p.m}};
}

RCBound::ChildResult RCBound::screen(int row, int col, int max_nodes)
{
  if (!impl || max_nodes < 0) return {};
  Impl &p = *impl;
  int m = p.m;
  if (row < 0 || row >= m || col < 0 || col >= m) return {};
  I remaining = p.budget(p.goal) - p.outer[col][row];
  if (remaining < 0) return {ChildStatus::Excluded};

  // Forcing one pair makes its incident costs linear. The LAP on the
  // remaining entries drops only nonnegative pair terms among them.
  Bits all = bit(m) - 1, objects = all ^ bit(col), cells = all ^ bit(row);
  Matrix &next = p.levels[m - 1], &sub = p.levels[0];
  p.fix(col, row, objects, cells, p.outer, next);
  for (int i = 0; i < m; ++i) if (i != col)
    for (int j = 0; j < m; ++j) if (j != row)
      sub[i - (i > col)][j - (j > row)] = next[i][j];
  I lap;
  if (!reduce_lap(m - 1, sub, lap)) return {};
  if (lap > remaining) return {ChildStatus::Excluded};
  I best = p.goal;
  // Completion on the last permitted visit is a proof. A partial
  // traversal can also reach a leaf, but cannot certify its minimum.
  if (!p.visit(objects, cells, remaining, next, best, max_nodes, *this))
    return {ChildStatus::Limited};
  if (best == p.goal) return {ChildStatus::Excluded};
  return {ChildStatus::Solved, best, {p.minimizing, p.minimizing + m}};
}
