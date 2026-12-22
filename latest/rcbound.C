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
// After reusing the forced LAP duals, each edge costs at most four
// times the LAP input ceiling plus at most N additional pair charges.
// This also bounds the sum of row and column prices under any matching.
static_assert(N * (4 * (4 * (N + 2) + 8) + 8 * N) * limit < inf, "retry cost range");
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

// Both paths select one scale for the entire iterate and quantize every
// entry, including positions that cannot be selected by a permutation.
I select_scale(const std::vector<double> &objective, const double *Zc,
               double dnn_scale, bool auto_scale)
{
  I ticks = RCCertificate::legacy_scale;
  if (auto_scale) {
    // floor(ticks*x) fits iff -limit <= ticks*x < limit+1. Check both
    // extrema of the actual residual, including the constant and linear
    // terms. Powers of two preserve binary scaling exactly in range.
    double lo = 0, hi = 0;
    for (size_t k = 0; k < objective.size(); ++k) {
      const double x = objective[k] + dnn_scale * Zc[k];
      lo = std::min(lo, x);
      hi = std::max(hi, x);
    }
    ticks = RCCertificate::max_scale;
    while (ticks > RCCertificate::legacy_scale && (lo * ticks < -limit || hi * ticks >= limit + 1))
      ticks /= 2;
  }
  return ticks;
}

bool quantize(const double *objective, const double *Zc, double dnn_scale,
              I ticks, size_t count, I *a)
{
  for (size_t k = 0; k < count; ++k) {
    const double x = std::floor(ticks * (objective[k] + dnn_scale * Zc[k]));
    if (!std::isfinite(x) || std::fabs(x) > limit) return false;
    a[k] = static_cast<I>(x);
  }
  return true;
}
} // namespace

bool RCCertificate::pack(const std::vector<double> &objective, const double *Zc,
                         double dnn_scale, bool auto_scale)
{
  matrix.clear();
  if (!Zc || objective.empty()) return false;
  const I ticks = select_scale(objective, Zc, dnn_scale, auto_scale);
  std::vector<I> a(objective.size());
  if (!quantize(objective.data(), Zc, dnn_scale, ticks, a.size(), a.data())) return false;
  scale = ticks;
  matrix.swap(a);
  return true;
}

struct RCBound::Impl {
  // Use the inverse permutation: choose a row of A for each column of X
  // (index of B). Transpose the LAPs too, to keep this search order.
  int m, chosen[N], minimizing[N];
  Matrix a2, b2, linear, outer;
  I shift, goal, gl, offset, scale;
  std::vector<I> pair_cost;
  std::vector<std::uint32_t> compact;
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

  // Both entries of an unordered pair always agree. Each inner reduced
  // cost is in [0,4*limit], so the sum of the two directions fits in I.
  // Add in I *before* narrowing. If even one sum does not fit, widen all
  // previous entries exactly and finish this same reduction in 64 bits.
  // Clipping even an unaffordable edge could change the forced LAP duals
  // and hence the result of a visit-limited retry.
  void add_pair(int xy, int yx, I v)
  {
    if (!compact.empty()) {
      const I sum = static_cast<I>(compact[xy]) + v;
      if (sum <= std::numeric_limits<std::uint32_t>::max()) {
        compact[xy] = compact[yx] = static_cast<std::uint32_t>(sum);
        return;
      }
      pair_cost.assign(compact.begin(), compact.end());
      std::vector<std::uint32_t>().swap(compact);
    }
    pair_cost[xy] = pair_cost[yx] = pair_cost[xy] + v;
  }

  // Each selected inner LAP consumes all its row and column potentials
  // once. The same holds for the outer LAP. Thus for EVERY permutation,
  // y' matrix y = gl + sum outer[r] + sum_{r<t} pair_cost[r,t].
  // An unordered pair pays both directed inner reduced costs.
  template<class FetchRow>
  bool reduce_rows(double poly, FetchRow row)
  {
    const int count = m * m;
    auto label = [this](int i, int j) { return 1 + j * m + i; };
    const I *constant = row(0);
    if (!constant) return false;
    levels.reset(new Matrix[m]);
    Matrix &sub = levels[0];
    for (int i = 0; i < m; ++i)
      for (int j = 0; j < m; ++j) {
        int r = label(i, j);
        const I *a = row(r);
        if (!a) return false;
        for (int k = 0; k < m; ++k) if (k != i)
          for (int l = 0; l < m; ++l) if (l != j)
            sub[k - (k > i)][l - (l > j)] = a[label(k, l)];

        I inner;
        if (!reduce_lap(m - 1, sub, inner)) return false;
        outer[i][j] = a[0] + constant[r] + a[r] + inner;
        for (int k = 0; k < m; ++k) if (k != i)
          for (int l = 0; l < m; ++l) if (l != j) {
            int x = i * m + j, y = k * m + l;
            I v = sub[k - (k > i)][l - (l > j)];
            add_pair(x * count + y, y * count + x, v);
          }
      }
    if (!reduce_lap(m, outer, gl)) return false;
    gl += constant[0];
    // A sanity check, not used to raise the integer certificate. Downward
    // quantization loses at most (m+1)^2 ticks in the nested assignments.
    double loss = poly - static_cast<double>(gl) / scale;
    return loss >= -1e-4 && loss <= (m + 1) * (m + 1) / double(scale) + 1e-4;
  }

  // A completion strictly below integral target K must cost <= K-1.
  I budget(I target) const { return scale * (target - 1 - offset) - gl; }

  template<class Bits, class Pair>
  void charge(Bits rest, Bits cells, const Matrix &cost, Matrix &next, const Pair *extra)
  {
    for (Bits f = rest; f; f &= f - 1) {
      int r = first(f);
      for (Bits g = cells; g; g &= g - 1) {
        int c = first(g);
        next[r][c] = cost[r][c] + static_cast<I>(extra[r * m + c]);
      }
    }
  }

  template<class Bits>
  void fix(int i, int j, Bits rest, Bits cells, const Matrix &cost, Matrix &next)
  {
    chosen[i] = j;
    const int start = (i * m + j) * m * m;
    if (compact.empty()) charge(rest, cells, cost, next, &pair_cost[start]);
    else charge(rest, cells, cost, next, &compact[start]);
  }

  void record_leaf(I &best, RCBound &stats)
  {
    ++stats.leaves;
    const I q = evaluate();
    if (q < best) {
      best = q;
      for (int i = 0; i < m; ++i) minimizing[chosen[i]] = i;
    }
  }

  // False propagates budget exhaustion. No partial subtree proves a bound.
  template<class Bits>
  bool visit(Bits objects, Bits cells, I remaining, const Matrix &cost,
             I &best, int &left, RCBound &stats)
  {
    if (!left) return false;
    --left;
    ++stats.nodes;
    if (remaining < 0) return true;
    if (!objects) {
      record_leaf(best, stats);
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

  // Price each row, then each column net of the row prices. A feasible
  // assignment must pay their sum, plus the reduced cost of each selected
  // edge. Restrict the domains without changing the costs used in fix().
  template<class Bits>
  static bool affordable(Bits rows, Bits cols, Bits *domain, const Matrix &cost, I room)
  {
    I u[N], v[N], sum = 0;
    for (Bits g = cols; g; g &= g - 1) v[first(g)] = inf;
    for (Bits f = rows; f; f &= f - 1) {
      const int r = first(f);
      I low = inf;
      for (Bits g = domain[r]; g; g &= g - 1)
        low = std::min(low, cost[r][first(g)]);
      if (low == inf) return false;
      u[r] = low;
      sum += low;
      for (Bits g = domain[r]; g; g &= g - 1) {
        const int c = first(g);
        v[c] = std::min(v[c], cost[r][c] - low);
      }
    }
    // Row prices can be signed. Column prices are nonnegative.
    if (sum > room) return false;
    for (Bits g = cols; g; g &= g - 1) {
      const I price = v[first(g)];
      if (price == inf || (sum += price) > room) return false;
    }
    Bits covered = 0;
    for (Bits f = rows; f; f &= f - 1) {
      const int r = first(f);
      Bits ok = 0;
      for (Bits g = domain[r]; g; g &= g - 1) {
        const int c = first(g);
        if (cost[r][c] - u[r] - v[c] <= room - sum) ok |= g & -g;
      }
      if (!ok) return false;
      domain[r] = ok;
      covered |= ok;
    }
    return covered == cols;
  }

  // Both retry searches price and branch on either side. The split
  // parent search also breaks B-side ties by remaining flow and tests
  // a separate lower bound on the true QAP, in quarter units.
  template<bool parent, class Bits>
  bool visit_both(Bits rows, Bits cols, I remaining, const Matrix &cost,
                  I &best, int &left, RCBound &stats, Matrix *qcost, I fixed)
  {
    if (!left) return false;
    --left;
    ++stats.nodes;
    if (remaining < 0) return true;
    if (!rows) {
      record_leaf(best, stats);
      return true;
    }

    Bits domain[N];
    const int k = size_of_mask(rows);
    for (Bits f = rows; f; f &= f - 1) domain[first(f)] = cols;
    if (!affordable(rows, cols, domain, cost, remaining)) return true;
    if constexpr (parent) {
      if (qcost && !affordable(rows, cols, domain, qcost[k], 4 * (best - 1) - fixed))
        return true;
    }

    int pick = -1, count = m + 1;
    I high = -1;
    bool column = false;
    Bits options = 0;
    for (Bits f = rows; f; f &= f - 1) {
      const int r = first(f), n = size_of_mask(domain[r]);
      if (n > count) continue;
      I flow = 0;
      if constexpr (parent) {
        for (Bits g = rows ^ (Bits(1) << r); g; g &= g - 1) {
          const int t = first(g);
          flow += std::abs(b2[r][t]) + std::abs(b2[t][r]);
        }
      }
      if (n < count || flow > high) {
        pick = r; count = n; options = domain[r]; high = flow;
      }
    }
    if (count > 1) {
      Bits inverse[N];
      for (Bits g = cols; g; g &= g - 1) inverse[first(g)] = 0;
      for (Bits f = rows; f; f &= f - 1)
        for (Bits g = domain[first(f)]; g; g &= g - 1)
          inverse[first(g)] |= f & -f;
      for (Bits g = cols; g; g &= g - 1) {
        const int c = first(g), n = size_of_mask(inverse[c]);
        if (n < count) { pick = c; count = n; options = inverse[c]; column = true; }
      }
    }
    Matrix &next = levels[k - 1];
    for (Bits g = options; g; g &= g - 1) {
      const int i = column ? first(g) : pick, j = column ? pick : first(g);
      const Bits rest = rows ^ (Bits(1) << i), free = cols ^ (Bits(1) << j);
      fix(i, j, rest, free, cost, next);
      I next_fixed = fixed;
      if constexpr (parent) {
        if (qcost) {
          next_fixed += qcost[k][i][j];
          // Charge both directions between the new fixed pair and each
          // future choice. Pairs already fixed were included in qcost[k].
          for (Bits a = rest; a; a &= a - 1) {
            const int r = first(a);
            for (Bits b = free; b; b &= b - 1) {
              const int c = first(b);
              qcost[k-1][r][c] = qcost[k][r][c] +
                b2[i][r] * a2[j][c] + b2[r][i] * a2[c][j];
            }
          }
        }
      }
      if (!visit_both<parent>(rest, free, remaining - cost[i][j], next,
                              best, left, stats, qcost, next_fixed)) return false;
    }
    return true;
  }

  template<class Bits>
  bool finish_split(I &best, int &left, RCBound &stats)
  {
    // Dropping free-free terms is safe when their products are nonnegative.
    // With signed data or insufficient scratch, keep only certificate pruning.
    bool nonnegative = true;
    for (int i = 0; i < m; ++i)
      for (int j = 0; j < m; ++j)
        if (i != j && (a2[i][j] < 0 || b2[i][j] < 0)) nonnegative = false;
    std::unique_ptr<Matrix[]> qcost;
    if (nonnegative) {
      qcost.reset(new (std::nothrow) Matrix[m + 1]);
      if (qcost)
        for (int i = 0; i < m; ++i)
          for (int j = 0; j < m; ++j)
            qcost[m][i][j] = 4 * linear[i][j] + b2[i][i] * a2[j][j];
    }
    const Bits all = ~Bits(0) >> (8 * sizeof(Bits) - m);
    return visit_both<true>(all, all, budget(best), outer, best, left, stats,
                            qcost.get(), 4 * shift);
  }

  // Dispatch once per search. Keep the single-word loop for smaller
  // instances and for descendants of a wide node after enough fixings.
  template<class Bits, bool retry>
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
      if constexpr (retry) {
        // Every completion pays the LAP value exactly once, then the
        // reduced costs of its selected edges. Restore the original indices.
        remaining -= lap;
        for (int i = 0; i < m; ++i) if (i != col)
          for (int j = 0; j < m; ++j) if (j != row)
            next[i][j] = sub[i - (i > col)][j - (j > row)];
      }
      cost = &next;
    }
    // Reaching a leaf is insufficient. Only a complete walk can prove
    // its minimum or rule out every improvement on the target.
    if constexpr (retry) {
      if (!visit_both<false>(objects, cells, remaining, *cost, best, left, stats, nullptr, 0))
        return ChildStatus::Limited;
    } else if (!visit(objects, cells, remaining, *cost, best, left, stats)) return ChildStatus::Limited;
    return best == target ? ChildStatus::Excluded : ChildStatus::Solved;
  }

  template<bool retry = false>
  ChildStatus search(I &best, int &left, RCBound &stats, int row = -1, int col = -1)
  {
    return m <= 64 ? walk<Word, retry>(best, left, stats, row, col)
                   : walk<Wide, retry>(best, left, stats, row, col);
  }

  template<bool retry = false>
  ChildResult result(int left, RCBound &stats, int row = -1, int col = -1)
  {
    I best = goal;
    const ChildStatus status = search<retry>(best, left, stats, row, col);
    if (status != ChildStatus::Solved) return {status, 0, {}};
    return {status, best, {minimizing, minimizing + m}};
  }
};

RCBound::RCBound() = default;
RCBound::~RCBound() = default;

bool RCBound::init(const RCCertificate &cert, const MAT *A, const MAT *B, const MAT *C,
                   double shift, double cutoff)
{
  return init_impl(cert, A, B, C, shift, cutoff, nullptr, nullptr, 0, false);
}

bool RCBound::init_packed(int m, const std::vector<double> &objective, const double *Zc,
                          double dnn_scale, I offset, double poly, bool auto_scale,
                          const MAT *A, const MAT *B, const MAT *C, double shift, double cutoff,
                          I *chosen_scale)
{
  RCCertificate header;
  header.m = m;
  header.offset = offset;
  header.poly = poly;
  const bool ok = init_impl(header, A, B, C, shift, cutoff, &objective, Zc, dnn_scale, auto_scale);
  if (chosen_scale) *chosen_scale = ok ? impl->scale : 0;
  return ok;
}

bool RCBound::uses_compact_pairs() const
{
  return impl && !impl->compact.empty();
}

bool RCBound::init_impl(const RCCertificate &cert, const MAT *A, const MAT *B, const MAT *C,
                        double shift, double cutoff, const std::vector<double> *objective,
                        const double *Zc, double dnn_scale, bool auto_scale)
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
    p->goal = static_cast<I>(std::floor(cutoff)) + 1;
    p->offset = cert.offset;
    if (!p->objective(A, B, C, shift)) return false;
    const size_t count = cert.m * cert.m, n = count + 1;
    if (objective) {
      if (!Zc || objective->size() != n * n) return false;
      p->scale = select_scale(*objective, Zc, dnn_scale, auto_scale);
      p->compact.resize(count * count);
      // Each inner LAP needs just its own row and the constant row.
      std::vector<I> constant(n), current(n);
      if (!p->reduce_rows(cert.poly, [&](size_t r) -> const I * {
        I *out = r == 0 ? constant.data() : current.data();
        if (!quantize(objective->data() + r * n, Zc + r * n, dnn_scale, p->scale, n, out))
          return nullptr;
        return out;
      })) return false;
    } else {
      if (cert.matrix.size() != n * n) return false;
      for (I v : cert.matrix)
        if (v < -limit || v > limit) return false;
      p->scale = cert.scale;
      p->pair_cost.resize(count * count);
      if (!p->reduce_rows(cert.poly, [&](size_t r) { return cert.matrix.data() + r * n; }))
        return false;
    }
    gl_loss = cert.poly - static_cast<double>(p->gl) / p->scale;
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
  while (max_nodes > 0) {
    I best = stage;
    const ChildStatus status = impl->search(best, max_nodes, *this);
    if (status == ChildStatus::Limited || status == ChildStatus::Invalid) break;
    base = std::max(base, static_cast<double>(best));
    if (best < stage && completion)
      completion->assign(impl->minimizing, impl->minimizing + impl->m);
    if (best < stage || stage == impl->goal) break;
    stage = std::min(impl->goal, stage + 50000);
  }
  return base;
}

double RCBound::improve_split(double base, int max_nodes, std::vector<int> *completion)
{
  if (completion) completion->clear();
  if (!impl || max_nodes <= 0 || !std::isfinite(base) ||
      std::fabs(base) > limit || base >= impl->goal) return base;
  // Detect an exact minimum even when the caller only requested a bound.
  std::vector<int> local;
  if (!completion) completion = &local;
  const I start = nodes;
  base = improve(base, max_nodes / 5, completion);
  if (!completion->empty() || base >= impl->goal) return base;
  int left = max_nodes - static_cast<int>(nodes - start);
  I best = impl->goal;
  const bool finished = impl->m <= 64 ? impl->finish_split<Word>(best, left, *this)
                                     : impl->finish_split<Wide>(best, left, *this);
  if (!finished) return base;
  if (best < impl->goal)
    completion->assign(impl->minimizing, impl->minimizing + impl->m);
  return std::max(base, static_cast<double>(best));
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

RCBound::ChildResult RCBound::retry(int row, int col, int max_nodes)
{
  if (!impl || max_nodes < 0 || row < 0 || row >= impl->m || col < 0 || col >= impl->m)
    return {};
  return impl->result<true>(max_nodes, *this, row, col);
}
