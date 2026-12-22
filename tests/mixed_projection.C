// A small dense reference for the grouped cut projection, including both
// directions of a mixed pair. Compile this translation unit instead of
// dnncut.o to keep the projector private to the solver.
// Linux: c++ -std=c++17 -O1 -ffunction-sections -Ilatest tests/mixed_projection.C latest/mat.C -Wl,--gc-sections -o mixed_projection
#include "dnncut.C"
#ifdef NDEBUG
#error These checks require assertions.
#endif
#include <cassert>
#include <numeric>

namespace {
using Vec = std::vector<double>;
constexpr int m = 7, n = m*m + 1;
const std::vector<Region> sets = {
  {"A", {0,1,2,5}}, {"B", {1,2,3}}, {"C", {0,2,4}}, {"D", {1,5}}, {"E", {3}}
};

double dot(const Vec &u, const Vec &v)
{
  return std::inner_product(u.begin(), u.end(), v.begin(), 0.0);
}

void compare(const Vec &u, const Vec &v)
{
  assert(u.size() == v.size());
  for (size_t i = 0; i < u.size(); ++i)
    assert(std::abs(u[i] - v[i]) <= 1e-10 * (1 + std::abs(v[i])));
}

// Recover the linear and pair coefficients by finite differences of the
// signed count polynomial. Scatter each pair to both ordered lifted cells.
Vec matrix(const Cut &t, int side)
{
  Vec G(n*n);
  auto f = [&](int z) { return -0.5 * (z-t.k) * (z-t.k-1); };
  auto at = [&](int a, int i) { return 1 + (side ? i*m+a : a*m+i); };
  for (size_t x = 0; x < t.mem.size(); ++x)
    for (int a : sets[t.region(x)].loc) {
      const int r = at(a, t.mem[x]);
      G[r*n+r] += f(t.sgn[x]) - f(0);
      for (size_t y = 0; y < x; ++y)
        for (int b : sets[t.region(y)].loc) if (a != b) {
          const int c = at(b, t.mem[y]);
          G[r*n+c] = G[c*n+r] = 0.5 * (f(t.sgn[x]+t.sgn[y]) - f(t.sgn[x]) - f(t.sgn[y]) + f(0));
        }
    }
  return G;
}

void check(int side, bool mask, bool swaps)
{
  std::mt19937 rng(3849);
  auto sample = [&]() { return rng() * 0x1p-32; };
  std::vector<Cut> pool = {{0, 0, {0,1,4,5}, {1,1,-1,-1}, 1}};
  for (int k = 0; k < 4; ++k) {
    pool.push_back(tri_cut(k, 0, 1, 4, 1, 1));
    Cut c = tri_cut(k, 0, 1, 4, 3, 1);
    c.cls = {3,2,4}; c.tag = 30+k;
    pool.push_back(c);
  }
  for (int k = 0; k < 16; ++k) {
    pool.push_back(pent_cut(k, {0,1,3,4,6}, 0, 1));
    Cut c = pent_cut(k, {0,1,2,4,6}, 2, 1);
    c.cls = {2,3,4,2,3}; c.tag = 40+k;
    pool.push_back(c);
  }

  CutProjector p(m, sets, 2, {2,3,4}, pool, side);
  assert(p.cuts.size() == pool.size());
  std::vector<Vec> G;
  for (const auto &t : pool) G.push_back(matrix(t, side));
  if (swaps) {
    // One fixed pair, two cells in distinct lifted rows and two rows
    // sharing a cell. These corrections touch both the row and its mirror.
    MAT *a = m_get(m+2,m+2), *b = m_get(m+2,m+2);
    for (int i = 0; i < m+2; ++i)
      for (int j = 0; j < m+2; ++j) { a->me[i][j] = rng()%7; b->me[i][j] = rng()%7; }
    DNNSwapData data = {a, b, nullptr, std::vector<int>(m+2, -1)};
    data.p[m] = m+1; data.p[m+1] = m;
    SwapNode node;
    assert(node.init(&data, m));
    p.swap_setup(node, 0, 0);
    p.add_swap({m,m+1,m+1,m}); p.add_swap({m,m+1,0,1});
    p.add_swap({m,m+1,3,4}); p.add_swap({m+1,m,3,4});
    assert(p.swaps.size() == 4);
    for (const auto &s : p.swaps) {
      G.emplace_back(n*n, 0.0);
      for (int j = 0; j < n; ++j) {
        G.back()[n*s.q+j] += 0.5*s.g[j];
        G.back()[n*j+s.q] += 0.5*s.g[j];
      }
    }
    p.snode = SwapNode();
    m_free(a); m_free(b);
  }

  Vec X(n*n), nu(G.size()), L(n*n);
  for (int i = 0; i < n; ++i)
    for (int j = i; j < n; ++j) X[i*n+j] = X[j*n+i] = 1.8*sample() - 0.4;
  unsigned char elim[m*m] = {};
  if (mask) elim[1] = elim[8] = elim[5*m+4] = 1;
  double h = 0;
  for (size_t t = 0; t < G.size(); ++t) {
    assert(dot(G[t], G[t]) == p.cuts[t].g2);
    nu[t] = 0.1 * sample();
    h += nu[t]*p.cuts[t].h;
    for (int k = 0; k < n*n; ++k) L[k] += nu[t]*G[t][k];
  }
  p.nu = nu;
  Vec dense(n*n);
  double abs_add, hsum;
  assert(p.cert_term(1, 1, dense.data(), abs_add, hsum));
  compare(dense, L);
  assert(std::abs(hsum - h) < 1e-10);

  if (!swaps) {
    // The separate warm-pool assembler works in original indices.
    // Remap through different gaps on each axis and verify every term.
    for (size_t t = 0; t < pool.size(); ++t) pool[t].mu = nu[t];
    const std::vector<int> orig = {1,2,4,5,7,8,9}, other = {0,2,3,4,5,6,9};
    DNNPool exported, restored;
    export_pool(pool, sets, orig, other, side, exported);
    assert(dnn_pool_decode(dnn_pool_encode(exported), restored));
    DNNCutParams cp;
    cp.side = side;
    cp.other_orig = &other;
    std::vector<Region> regions;
    std::vector<Cut> rows;
    int dropped;
    assert(remap_pool(restored, orig, 10, cp, regions, rows, dropped) == (int)pool.size());
    dense.assign(n*n, 0);
    abs_add = hsum = 0;
    assemble(rows, regions, {m, side}, n, dense, abs_add, hsum);
    compare(dense, L);
    assert(std::abs(hsum - h) < 1e-10);
  }

  // Swaps and membership rows see one another's corrections only at
  // the next box projection, so keep their two working copies separate.
  const int sweeps = 2;
  Vec Y(n*n);
  p.passes = 2;
  for (int k = 0; k <= sweeps; ++k) {
    Y = X;
    for (size_t t = 0; t < G.size(); ++t)
      for (int q = 0; q < n*n; ++q) Y[q] -= nu[t]*G[t][q];
    for (int i = 0; i < n; ++i) for (int j = 0; j < n; ++j) {
      const int u = i-1, v = j-1;
      const bool zero = (i && elim[u]) || (j && elim[v]) ||
                        (i && j && ((u/m == v/m) != (u%m == v%m)));
      Y[i*n+j] = zero ? 0.0 : std::clamp(Y[i*n+j], 0.0, 1.0);
    }
    Y[0] = 1;
    if (k == sweeps) break;
    Vec tracked = Y;
    for (int pass = 0; pass < p.passes; ++pass)
      for (size_t t = 0; t < G.size(); ++t) {
        Vec &z = t < pool.size() ? Y : tracked;
        const double d = std::max(-nu[t], (dot(z, G[t]) - p.cuts[t].h) / dot(G[t], G[t]));
        nu[t] += d;
        for (int q = 0; q < n*n; ++q) z[q] -= d*G[t][q];
      }
  }
  const Vec initial = p.nu;
  for (bool inplace : {false, true}) {
    p.nu = initial;
    Vec result = X;
    p.run(inplace ? result.data() : X.data(), result.data(), mask ? elim : nullptr, sweeps);
    compare(p.nu, nu);
    compare(result, Y);
  }
}
} // namespace

int main()
{
  for (int side : {0,1}) for (bool mask : {false,true}) for (bool swaps : {false,true})
    check(side, mask, swaps);
  puts("ok   mixed projection and dense certificate, both sides, masks, swaps and in-place writes");
}
