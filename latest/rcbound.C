#include "rcbound.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <new>
#include <limits>

namespace {
using I = long long;
using Word = std::uint64_t;
using Wide = unsigned __int128;
constexpr int N = RCBound::max_free;
static_assert(N <= 128, "m and its bit mask must fit");
using Matrix = I[N][N];
constexpr I limit = RCCertificate::limit;
// |target-1|, |offset| <= limit. GL selects (m+1)^2 entries. A forced
// assignment can subtract one further outer reduced cost before testing
// the budget. Every recursive subtraction after that is affordable.
// 2^22 is the largest dyadic scale allowed by this signed budget bound.
static_assert(2 * RCCertificate::max_scale + (N+1)*(N+1) + 4*(N+2)
              <= std::numeric_limits<I>::max() / limit, "RC budget range");
constexpr I inf = 1LL << 60;
// Called only on nonempty masks. A truncating ctz/popcount here could
// silently skip a feasible permutation or reuse an active scratch level.
int first(Word x) { return __builtin_ctzll(x); }
int first(Wide x) {
  const Word lo = static_cast<Word>(x);
  return lo ? first(lo) : 64 + first(static_cast<Word>(x >> 64));
}
int size_of_mask(Word x) { return __builtin_popcountll(x); }
int size_of_mask(Wide x) {
  return size_of_mask(static_cast<Word>(x)) + size_of_mask(static_cast<Word>(x >> 64));
}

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
bool select_scale(const std::vector<double> &objective, const double *Zc,
                  double dnn_scale, bool auto_scale, I &ticks)
{
  if (!Zc || objective.empty() || !std::isfinite(dnn_scale)) return false;
  const size_t count = objective.size();
  ticks = RCCertificate::legacy_scale;
  if (auto_scale) {
    // floor(ticks*x) fits iff -limit <= ticks*x < limit+1. Check both
    // extrema of the actual residual, including the constant and linear
    // terms. Powers of two preserve binary scaling exactly in range.
    double lo = 0, hi = 0;
    for (size_t k = 0; k < count; ++k) {
      const double x = objective[k] + dnn_scale * Zc[k];
      lo = std::min(lo, x);
      hi = std::max(hi, x);
    }
    ticks = RCCertificate::max_scale;
    while (ticks > RCCertificate::legacy_scale && (lo * ticks < -limit || hi * ticks >= limit + 1))
      ticks /= 2;
  }
  return true;
}
} // namespace

bool RCCertificate::pack(const std::vector<double> &objective, const double *Zc,
                         double dnn_scale, bool auto_scale)
{
  matrix.clear();
  I ticks = legacy_scale;
  if (!select_scale(objective, Zc, dnn_scale, auto_scale, ticks)) return false;
  const size_t count = objective.size();
  std::vector<I> a(count);
  for (size_t k = 0; k < count; ++k) {
    const double x = std::floor(ticks * (objective[k] + dnn_scale * Zc[k]));
    if (!std::isfinite(x) || std::fabs(x) > limit) return false;
    a[k] = static_cast<I>(x);
  }
  scale = ticks;
  matrix.swap(a);
  return true;
}

struct RCBound::Impl {
  // Use the inverse permutation: choose a row of A for each column of X
  // (index of B). Transpose the LAPs too, to keep this search order.
  int m, chosen[N], minimizing[N];
  int search_mode = 0, tail_cap = 10, forced_row = -1, forced_col = -1;
  Matrix a2, b2, linear, outer;
  I shift, goal, gl, offset, scale;
  // Saturated at budget(goal)+1 whenever that fits in uint32_t (156.25 MiB
  // instead of 312.5 MiB at m=80), with exact 64-bit fallback otherwise.
  std::vector<std::uint32_t> pair_cost;
  std::vector<I> pair_cost_wide;
  std::unique_ptr<Matrix[]> levels;  // one scratch matrix per recursion depth
  std::unique_ptr<Matrix[]> true_qap_levels;
  bool true_nonneg = false;

  int base_mode() const { return search_mode >= 8 ? search_mode - 8 : search_mode; }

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
    // Accumulate in integers before the exact division by 4. The maximum
    // absolute partial sum at m=80 is 2.5924e16. The final integer value
    // must also round-trip through the solver's double-valued incumbent.
    static_assert(4 * (N*N + N + 1) * limit < inf, "QAP cost range");
    static_assert((N*N + N + 1) * limit < (1LL << 53), "exact double objective");
    I q = 4 * shift;
    for (int i = 0; i < m; ++i) {
      q += 4 * linear[i][chosen[i]];
      for (int j = 0; j < m; ++j)
        q += b2[i][j] * a2[chosen[i]][chosen[j]];
    }
    return q / 4;  // exact by objective()
  }

  // A completion strictly below integral target K must cost <= K-1.
  I budget(I target) const { return scale * (target - 1 - offset) - gl; }

  // Each selected inner LAP consumes all its row and column potentials
  // once. The same holds for the outer LAP. Thus for EVERY permutation,
  // y' matrix y = gl + sum outer[r] + sum_{r<t} pair_cost[r,t].
  // An unordered pair pays both directed inner reduced costs.
  template<class FetchRow>
  bool reduce_rows(FetchRow &&fetch_row, double poly, bool force64 = false)
  {
    const int count = m * m, n = count + 1;
    auto label = [this](int i, int j) { return 1 + j * m + i; };
    const long double ulp_cushion =
      (std::fabs(static_cast<long double>(poly)) * 4.0L * std::numeric_limits<double>::epsilon() + 2e-4L) *
      static_cast<long double>(scale);
    const long double b_est = static_cast<long double>(scale) *
      (static_cast<long double>(goal - 1 - offset) - static_cast<long double>(poly)) +
      static_cast<long double>((m + 1) * (m + 1)) + ulp_cushion + 16.0L;
    const bool use32 = !force64 &&
      (b_est + 2.0L < static_cast<long double>(std::numeric_limits<std::uint32_t>::max()));
    const std::uint32_t cap32 = (!use32 || b_est < 0)
      ? 1u
      : static_cast<std::uint32_t>(std::ceil(b_est)) + 1u;

    if (use32) {
      pair_cost_wide.clear();
      pair_cost.assign(static_cast<size_t>(count) * count, 0u);
    } else {
      pair_cost.clear();
      pair_cost_wide.assign(static_cast<size_t>(count) * count, 0);
    }
    if (!levels) levels.reset(new Matrix[m]);
    Matrix &sub = levels[0];
    std::vector<I> row0(n), rowr(n);
    if (!fetch_row(0, row0.data())) return false;

    for (int i = 0; i < m; ++i)
      for (int j = 0; j < m; ++j) {
        int r = label(i, j);
        if (!fetch_row(r, rowr.data())) return false;
        for (int k = 0; k < m; ++k) if (k != i)
          for (int l = 0; l < m; ++l) if (l != j)
            sub[k - (k > i)][l - (l > j)] = rowr[label(k, l)];

        I inner;
        if (!reduce_lap(m - 1, sub, inner)) return false;
        outer[i][j] = rowr[0] + row0[r] + rowr[r] + inner;
        if (use32) {
          const I cap = static_cast<I>(cap32);
          for (int k = 0; k < m; ++k) if (k != i)
            for (int l = 0; l < m; ++l) if (l != j) {
              const size_t x = i * m + j, y = k * m + l;
              const I v = std::min(cap, sub[k - (k > i)][l - (l > j)]);
              std::uint32_t &xy = pair_cost[x * count + y];
              std::uint32_t &yx = pair_cost[y * count + x];
              const I s1 = static_cast<I>(xy) + v;
              const I s2 = static_cast<I>(yx) + v;
              xy = static_cast<std::uint32_t>(s1 > cap ? cap : s1);
              yx = static_cast<std::uint32_t>(s2 > cap ? cap : s2);
            }
        } else {
          for (int k = 0; k < m; ++k) if (k != i)
            for (int l = 0; l < m; ++l) if (l != j) {
              const size_t x = i * m + j, y = k * m + l;
              const I v = sub[k - (k > i)][l - (l > j)];
              pair_cost_wide[x * count + y] += v;
              pair_cost_wide[y * count + x] += v;
            }
        }
      }
    if (!reduce_lap(m, outer, gl)) return false;
    gl += row0[0];
    // A sanity check, not used to raise the integer certificate. Downward
    // quantization loses at most (m+1)^2 ticks in the nested assignments.
    double loss = poly - static_cast<double>(gl) / scale;
    if (!(loss >= -1e-4 && loss <= (m + 1) * (m + 1) / double(scale) + 1e-4))
      return false;
    if (use32 && budget(goal) >= static_cast<I>(cap32))
      return reduce_rows(fetch_row, poly, true);
    return true;
  }

  bool reduce(const RCCertificate &cert)
  {
    const auto &a = cert.matrix;
    const size_t n = static_cast<size_t>(m) * m + 1;
    if (a.size() != n * n) return false;
    auto fetch = [&](int r, I *out) {
      const I *src = a.data() + static_cast<size_t>(r) * n;
      for (size_t c = 0; c < n; ++c) {
        const I v = src[c];
        if (v < -limit || v > limit) return false;
        out[c] = v;
      }
      return true;
    };
    return reduce_rows(fetch, cert.poly);
  }

  template<class Bits>
  void fix(int i, int j, Bits rest, Bits cells, const Matrix &cost, Matrix &next)
  {
    chosen[i] = j;
    const size_t base = static_cast<size_t>(i * m + j) * m * m;
    if (!pair_cost_wide.empty()) {
      const I *extra = &pair_cost_wide[base];
      for (Bits f = rest; f; f &= f - 1) {
        int r = first(f);
        for (Bits g = cells; g; g &= g - 1) {
          int c = first(g);
          next[r][c] = cost[r][c] + extra[r * m + c];
        }
      }
      return;
    }
    const std::uint32_t *extra = &pair_cost[base];
    for (Bits f = rest; f; f &= f - 1) {
      int r = first(f);
      for (Bits g = cells; g; g &= g - 1) {
        int c = first(g);
        next[r][c] = cost[r][c] + static_cast<I>(extra[r * m + c]);
      }
    }
  }

  void init_true_qap()
  {
    if (!true_qap_levels) true_qap_levels.reset(new Matrix[m + 1]);
    true_nonneg = true;
    for (int i = 0; i < m; ++i)
      for (int j = 0; j < m; ++j) {
        if (i != j && (a2[i][j] < 0 || b2[i][j] < 0)) true_nonneg = false;
        true_qap_levels[m][i][j] = 4 * linear[i][j] + b2[i][i] * a2[j][j];
      }
  }

  template<class Bits>
  void charge_true(int i, int j, Bits rows, Bits cols, int k)
  {
    for (Bits f = rows; f; f &= f - 1) {
      int r = first(f);
      for (Bits g = cols; g; g &= g - 1) {
        int c = first(g);
        true_qap_levels[k][r][c] = true_qap_levels[k + 1][r][c] +
          b2[i][r] * a2[j][c] + b2[r][i] * a2[c][j];
      }
    }
  }

  template<class Bits>
  void gl_tail_qap(Bits rows, Bits cols, int k, const Bits *domain, Matrix &q)
  {
    constexpr int small = 16;
    I flows[small][small], distances[small][small];
    int ii[N], jj[N], n = 0;
    for (Bits f = rows; f; f &= f - 1) {
      int r = first(f), h = 0;
      ii[r] = n;
      for (Bits g = rows ^ (Bits(1) << r); g; g &= g - 1)
        flows[n][h++] = b2[r][first(g)];
      std::sort(flows[n], flows[n] + h);
      ++n;
    }
    n = 0;
    for (Bits f = cols; f; f &= f - 1) {
      int c = first(f), h = 0;
      jj[c] = n;
      for (Bits g = cols ^ (Bits(1) << c); g; g &= g - 1)
        distances[n][h++] = a2[c][first(g)];
      std::sort(distances[n], distances[n] + h);
      ++n;
    }
    for (Bits f = rows; f; f &= f - 1) {
      int r = first(f);
      for (Bits g = domain[r]; g; g &= g - 1) {
        int c = first(g);
        I v = true_qap_levels[k][r][c];
        for (int t = 0; t < k - 1; ++t)
          v += flows[ii[r]][t] * distances[jj[c]][k - 2 - t];
        q[r][c] = v;
      }
    }
  }

  template<class Bits>
  bool dual_filter(Bits rows, Bits cols, Bits *domain, const Matrix &a, I room)
  {
    I u[N], v[N], sum = 0;
    for (Bits g = cols; g; g &= g - 1) v[first(g)] = inf;
    for (Bits f = rows; f; f &= f - 1) {
      int r = first(f);
      I low = inf;
      for (Bits g = domain[r]; g; g &= g - 1)
        low = std::min(low, a[r][first(g)]);
      if (low == inf) return false;
      u[r] = low;
      sum += low;
      for (Bits g = domain[r]; g; g &= g - 1) {
        int c = first(g);
        v[c] = std::min(v[c], a[r][c] - low);
      }
    }
    if (sum > room) return false;
    for (Bits g = cols; g; g &= g - 1) {
      I z = v[first(g)];
      if (z == inf || (sum += z) > room) return false;
    }
    const I slack = room - sum;
    Bits covered = 0;
    for (Bits f = rows; f; f &= f - 1) {
      int r = first(f);
      Bits ok = 0;
      for (Bits g = domain[r]; g; g &= g - 1) {
        int c = first(g);
        if (a[r][c] - u[r] - v[c] <= slack) ok |= g & -g;
      }
      if (!ok) return false;
      domain[r] = ok;
      covered |= ok;
    }
    return covered == cols;
  }

  template<int mode, class Bits>
  bool visit_joint(Bits rows, Bits cols, I remaining, const Matrix &cost, I fixed,
                   I &best, int &left, RCBound &stats)
  {
    if (!left) return false;
    --left;
    ++stats.nodes;
    if (remaining < 0) return true;
    if (!rows) {
      ++stats.leaves;
      const I q = evaluate();
      if (q < best) {
        best = q;
        for (int r = 0; r < m; ++r) minimizing[chosen[r]] = r;
      }
      return true;
    }
    Bits domain[N];
    const int k = size_of_mask(rows);
    for (Bits f = rows; f; f &= f - 1) domain[first(f)] = cols;
    if (!dual_filter(rows, cols, domain, cost, remaining)) return true;
    if constexpr (mode % 3 != 2) {
      const I room = 4 * (best - 1) - fixed;
      if (true_nonneg && !dual_filter(rows, cols, domain, true_qap_levels[k], room)) return true;
      if (mode % 3 == 1 && k > 1 && k <= 16 && k <= tail_cap) {
        gl_tail_qap(rows, cols, k, domain, levels[0]);
        if (!dual_filter(rows, cols, domain, levels[0], room)) return true;
      }
    }
    int pick = -1, count = m + 1;
    I high = -1;
    bool column = false;
    Bits options = 0;
    for (Bits f = rows; f; f &= f - 1) {
      int r = first(f), n = size_of_mask(domain[r]);
      if (n > count) continue;
      I strength = 0;
      if constexpr (mode >= 5) {
        for (Bits g = rows ^ (Bits(1) << r); g; g &= g - 1) {
          int t = first(g);
          strength += std::abs(b2[r][t]) + std::abs(b2[t][r]);
        }
      }
      if (n < count || strength > high) {
        pick = r; count = n; options = domain[r]; high = strength;
      }
    }
    if (count > 1) {
      Bits inverse[N];
      for (Bits g = cols; g; g &= g - 1) inverse[first(g)] = 0;
      for (Bits f = rows; f; f &= f - 1)
        for (Bits g = domain[first(f)]; g; g &= g - 1)
          inverse[first(g)] |= f & -f;
      for (Bits g = cols; g; g &= g - 1) {
        int c = first(g), n = size_of_mask(inverse[c]);
        if (n < count) { pick = c; count = n; options = inverse[c]; column = true; }
      }
    }
    Matrix &next = levels[k - 1];
    for (Bits g = options; g; g &= g - 1) {
      int i = column ? first(g) : pick, j = column ? pick : first(g);
      Bits rest = rows ^ (Bits(1) << i), free = cols ^ (Bits(1) << j);
      fix(i, j, rest, free, cost, next);
      I next_fixed = fixed;
      if constexpr (mode % 3 != 2) {
        next_fixed += true_qap_levels[k][i][j];
        charge_true(i, j, rest, free, k - 1);
      }
      if (!visit_joint<mode>(rest, free, remaining - cost[i][j], next, next_fixed,
                             best, left, stats)) return false;
    }
    return true;
  }

  template<class Bits>
  bool dispatch_joint(Bits rows, Bits cols, I remaining, const Matrix &cost,
                      I &best, int &left, RCBound &stats)
  {
    const int md = base_mode();
    if (md == 2) return visit_joint<2>(rows, cols, remaining, cost, 0, best, left, stats);
    if (md == 5) return visit_joint<5>(rows, cols, remaining, cost, 0, best, left, stats);
    try {
      init_true_qap();
    } catch (const std::bad_alloc &) {
      return visit_joint<2>(rows, cols, remaining, cost, 0, best, left, stats);
    }
    I fixed = 4 * shift;
    if (forced_row >= 0) {
      fixed += true_qap_levels[m][forced_col][forced_row];
      charge_true(forced_col, forced_row, rows, cols, m - 1);
    }
    if (md == 3) return visit_joint<3>(rows, cols, remaining, cost, fixed, best, left, stats);
    if (md == 6) return visit_joint<6>(rows, cols, remaining, cost, fixed, best, left, stats);
    if (md == 7) return visit_joint<7>(rows, cols, remaining, cost, fixed, best, left, stats);
    return visit_joint<4>(rows, cols, remaining, cost, fixed, best, left, stats);
  }

  // False propagates budget exhaustion. No partial subtree proves a bound.
  template<class Bits>
  bool visit(Bits objects, Bits cells, I remaining, const Matrix &cost,
             I &best, int &left, RCBound &stats)
  {
    if (base_mode() >= 2)
      return dispatch_joint(objects, cells, remaining, cost, best, left, stats);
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
      int n = size_of_mask(ok);
      if (n < count) { count = n; i = r; options = ok; }
    }
    if (covered != cells) return true;
    Bits rest = objects ^ (Bits(1) << i);
    Matrix &next = levels[size_of_mask(rest)];
    for (Bits h = options; h; h &= h - 1) {
      int j = first(h);
      Bits free = cells ^ (Bits(1) << j);
      fix(i, j, rest, free, cost, next);
      if (!visit(rest, free, remaining - cost[i][j], next, best, left, stats)) return false;
    }
    return true;
  }

  // Dispatch once per search. Keep the single-word loop for smaller
  // instances and for descendants of a wide node after enough fixings.
  template<class Bits>
  ChildStatus walk(I &best, int &left, RCBound &stats, int row, int col)
  {
    // A right shift also covers m == 64, without shifting by a word.
    const Bits all = ~Bits(0) >> (8 * sizeof(Bits) - m);
    I remaining = budget(best);
    const I target = best;
    Bits objects = all, cells = all;
    const Matrix *cost = &outer;
    if (row >= 0) {
      remaining -= outer[col][row];
      if (remaining < 0) return ChildStatus::Excluded;

      // Forcing one pair makes its incident costs linear. The LAP drops
      // only nonnegative pair terms among the remaining assignments.
      objects ^= Bits(1) << col;
      cells ^= Bits(1) << row;
      Matrix &next = levels[m - 1], &sub = levels[0];
      fix(col, row, objects, cells, outer, next);
      for (int i = 0; i < m; ++i) if (i != col)
        for (int j = 0; j < m; ++j) if (j != row)
          sub[i - (i > col)][j - (j > row)] = next[i][j];
      I lap;
      if (!reduce_lap(m - 1, sub, lap)) return ChildStatus::Invalid;
      if (lap > remaining) return ChildStatus::Excluded;
      cost = &next;
      if (base_mode() > 0) {
        remaining -= lap;
        for (int i = 0; i < m; ++i) if (i != col)
          for (int j = 0; j < m; ++j) if (j != row)
            next[i][j] = sub[i - (i > col)][j - (j > row)];
      }
    }
    forced_row = row;
    forced_col = col;
    // Reaching a leaf is insufficient. Only a complete walk can prove
    // its minimum or rule out every improvement on the target.
    if (!visit(objects, cells, remaining, *cost, best, left, stats)) return ChildStatus::Limited;
    return best == target ? ChildStatus::Excluded : ChildStatus::Solved;
  }

  ChildStatus search(I &best, int &left, RCBound &stats, int row = -1, int col = -1)
  {
    return m <= 64 ? walk<Word>(best, left, stats, row, col)
                   : walk<Wide>(best, left, stats, row, col);
  }

  ChildResult result(int left, RCBound &stats, int row = -1, int col = -1)
  {
    I best = goal;
    ChildStatus status = search(best, left, stats, row, col);
    if (status != ChildStatus::Solved) return {status};
    return {status, best, {minimizing, minimizing + m}};
  }
};

RCBound::RCBound() = default;
RCBound::~RCBound() = default;

void RCBound::set_mode(int mode, int tail)
{
  mode_ = std::max(0, std::min(15, mode));
  tail_ = std::max(0, std::min(16, tail));
  if (impl) {
    impl->search_mode = mode_;
    impl->tail_cap = tail_;
  }
}

bool RCBound::uses_compact_pairs() const
{
  return impl && !impl->pair_cost.empty() && impl->pair_cost_wide.empty();
}

bool RCBound::init(const RCCertificate &cert, const MAT *A, const MAT *B, const MAT *C,
                   double shift, double cutoff)
{
  impl.reset();
  nodes = leaves = 0;
  gl_loss = 0;
  if (cert.m < 2 || cert.m > N || !std::isfinite(cert.poly) ||
      cert.scale < RCCertificate::legacy_scale || cert.scale > RCCertificate::max_scale ||
      (cert.scale & (cert.scale - 1)) != 0 ||
      cert.offset < -limit || cert.offset > limit ||
      !std::isfinite(cutoff) || std::fabs(cutoff) > limit)
    return false;
  try {
    auto p = std::make_unique<Impl>();
    p->m = cert.m;
    p->search_mode = mode_;
    p->tail_cap = tail_;
    p->goal = static_cast<I>(std::floor(cutoff)) + 1;
    p->offset = cert.offset;
    p->scale = cert.scale;
    if (!p->objective(A, B, C, shift) || !p->reduce(cert)) return false;
    gl_loss = cert.poly - static_cast<double>(p->gl) / p->scale;
    impl = std::move(p);
    return true;
  } catch (const std::bad_alloc &) {
    return false;
  }
}

bool RCBound::init_packed(int m, const std::vector<double> &objective, const double *Zc,
                          double dnn_scale, long long offset, double poly, bool auto_scale,
                          const MAT *A, const MAT *B, const MAT *C, double shift, double cutoff,
                          long long *chosen_scale)
{
  impl.reset();
  nodes = leaves = 0;
  gl_loss = 0;
  if (chosen_scale) *chosen_scale = 0;
  if (m < 2 || m > N || !std::isfinite(poly) ||
      offset < -limit || offset > limit ||
      !std::isfinite(cutoff) || std::fabs(cutoff) > limit)
    return false;
  const size_t n = static_cast<size_t>(m) * m + 1;
  if (objective.size() != n * n) return false;
  I ticks = RCCertificate::legacy_scale;
  if (!select_scale(objective, Zc, dnn_scale, auto_scale, ticks)) return false;
  try {
    auto p = std::make_unique<Impl>();
    p->m = m;
    p->search_mode = mode_;
    p->tail_cap = tail_;
    p->goal = static_cast<I>(std::floor(cutoff)) + 1;
    p->offset = offset;
    p->scale = ticks;
    if (!p->objective(A, B, C, shift)) return false;
    auto fetch = [&](int r, I *out) {
      const size_t base = static_cast<size_t>(r) * n;
      for (size_t c = 0; c < n; ++c) {
        const double x = std::floor(ticks * (objective[base + c] + dnn_scale * Zc[base + c]));
        if (!std::isfinite(x) || std::fabs(x) > limit) return false;
        out[c] = static_cast<I>(x);
      }
      return true;
    };
    if (!p->reduce_rows(fetch, poly)) return false;
    gl_loss = poly - static_cast<double>(p->gl) / p->scale;
    if (chosen_scale) *chosen_scale = ticks;
    impl = std::move(p);
    return true;
  } catch (const std::bad_alloc &) {
    return false;
  }
}

long long RCBound::zero_visit_bound() const
{
  if (!impl) return 0;
  const I g = impl->gl, s = impl->scale;
  const I q = g >= 0 ? (g + s - 1) / s : g / s;
  return impl->offset + q;
}

bool RCBound::transfer(const RCBound &src, const MAT *A, const MAT *B, const MAT *C,
                       double shift, double cutoff)
{
  if (&src == this) return false;
  impl.reset();
  nodes = leaves = 0;
  gl_loss = 0;
  if (!src.impl || !std::isfinite(cutoff) || std::fabs(cutoff) > limit)
    return false;
  const Impl &s = *src.impl;
  try {
    auto p = std::make_unique<Impl>();
    p->m = s.m;
    p->search_mode = mode_;
    p->tail_cap = tail_;
    p->goal = static_cast<I>(std::floor(cutoff)) + 1;
    p->scale = s.scale;
    if (!p->objective(A, B, C, shift)) return false;
    for (int i = 0; i < s.m; ++i)
      for (int j = 0; j < s.m; ++j)
        if (p->a2[i][j] != s.a2[i][j] || p->b2[i][j] != s.b2[i][j])
          return false;

    const __int128 new_off = static_cast<__int128>(s.offset) + (p->shift - s.shift);
    if (new_off < -static_cast<__int128>(limit) || new_off > static_cast<__int128>(limit))
      return false;
    p->offset = static_cast<I>(new_off);

    constexpr __int128 max_lap_entry = static_cast<__int128>(4 * (N + 2) + 8) * limit;
    for (int i = 0; i < s.m; ++i) {
      for (int j = 0; j < s.m; ++j) {
        const __int128 w = static_cast<__int128>(s.outer[i][j]) +
          static_cast<__int128>(p->scale) *
          (static_cast<__int128>(p->linear[i][j]) - static_cast<__int128>(s.linear[i][j]));
        if (w < -max_lap_entry || w > max_lap_entry) return false;
        p->outer[i][j] = static_cast<I>(w);
      }
    }
    I delta_g = 0;
    if (!reduce_lap(s.m, p->outer, delta_g)) return false;

    const __int128 new_gl = static_cast<__int128>(s.gl) + delta_g;
    const __int128 max_i = std::numeric_limits<I>::max() / 2;
    if (new_gl < -max_i || new_gl > max_i) return false;
    const __int128 b_goal = static_cast<__int128>(p->scale) *
      (static_cast<__int128>(p->goal) - 1 - p->offset) - new_gl;
    if (b_goal < -max_i || b_goal > max_i) return false;
    p->gl = static_cast<I>(new_gl);

    p->levels.reset(new Matrix[s.m]);
    p->pair_cost = s.pair_cost;
    p->pair_cost_wide = s.pair_cost_wide;
    gl_loss = src.gl_loss;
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
  auto run_staged = [&](double b, int cap, std::vector<int> &found) {
    I stage = std::min(impl->goal, static_cast<I>(std::ceil(b)) + 100000);
    while (cap > 0) {
      I best = stage;
      const ChildStatus status = impl->search(best, cap, *this);
      if (status == ChildStatus::Limited || status == ChildStatus::Invalid) break;
      b = std::max(b, static_cast<double>(best));
      if (best < stage)
        found.assign(impl->minimizing, impl->minimizing + impl->m);
      if (best < stage || stage == impl->goal) break;
      stage = std::min(impl->goal, stage + 50000);
    }
    return b;
  };

  std::vector<int> found;
  if (impl->search_mode < 8) {
    base = run_staged(base, max_nodes, found);
    if (completion && !found.empty()) *completion = std::move(found);
    return base;
  }

  // Split schedule (modes 8..15): spend up to 1/5 of the visit budget on
  // mode-0 staged improvements, then spend the balance directly at goal
  // using kernel (mode - 8).
  const int saved = impl->search_mode;
  const I start_nodes = nodes;
  const int stage_cap = max_nodes / 5;
  if (stage_cap > 0) {
    impl->search_mode = 0;
    base = run_staged(base, stage_cap, found);
  }
  const int left = max_nodes - static_cast<int>(nodes - start_nodes);
  if (found.empty() && base < impl->goal && left > 0) {
    impl->search_mode = saved - 8;
    ChildResult final_res = impl->result(left, *this);
    if (final_res.status == ChildStatus::Excluded) {
      base = std::max(base, static_cast<double>(impl->goal));
    } else if (final_res.status == ChildStatus::Solved) {
      base = std::max(base, static_cast<double>(final_res.value));
      found = std::move(final_res.permutation);
    }
  }
  impl->search_mode = saved;
  if (completion && !found.empty()) *completion = std::move(found);
  return base;
}

bool RCBound::fathom(int max_nodes)
{
  return direct(max_nodes).status == ChildStatus::Excluded;
}

RCBound::ChildResult RCBound::direct(int max_nodes)
{
  if (!impl || max_nodes < 0) return {};
  return impl->result(max_nodes, *this);
}

RCBound::ChildResult RCBound::screen(int row, int col, int max_nodes)
{
  if (!impl || max_nodes < 0 || row < 0 || row >= impl->m || col < 0 || col >= impl->m)
    return {};
  return impl->result(max_nodes, *this, row, col);
}
