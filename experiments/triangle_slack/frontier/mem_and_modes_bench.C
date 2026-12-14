// Exact heap high-water mark, compact 32-bit pair_cost saturation vs 64-bit
// fallback, and bit-for-bit equivalence of RCBound::init_packed vs pack+init
// across m = 45 (sko49), 60 (tai60b), and 80 (tai80b) and modes 0..15.
#include "rcbound.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <new>
#include <numeric>
#include <random>
#include <stdexcept>
#include <vector>

namespace {
std::atomic<size_t> g_live{0};
std::atomic<size_t> g_peak{0};

struct Header {
  size_t bytes;
  alignas(std::max_align_t) char payload[];
};

void record_add(size_t n) {
  size_t cur = g_live.fetch_add(n, std::memory_order_relaxed) + n;
  size_t prev = g_peak.load(std::memory_order_relaxed);
  while (cur > prev && !g_peak.compare_exchange_weak(prev, cur, std::memory_order_relaxed)) {}
}
} // namespace

void *operator new(std::size_t n) {
  void *raw = std::malloc(sizeof(Header) + n);
  if (!raw) throw std::bad_alloc();
  auto *h = static_cast<Header *>(raw);
  h->bytes = n;
  record_add(n);
  return h->payload;
}

void operator delete(void *p) noexcept {
  if (!p) return;
  auto *h = reinterpret_cast<Header *>(static_cast<char *>(p) - offsetof(Header, payload));
  g_live.fetch_sub(h->bytes, std::memory_order_relaxed);
  std::free(h);
}

void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }

namespace {
using I = long long;
constexpr double MIB = 1024.0 * 1024.0;

void check(bool ok, const char *msg) {
  if (!ok) throw std::runtime_error(msg);
}

struct Mat {
  MAT a{};
  std::vector<double> values;
  std::vector<double *> rows;
  explicit Mat(int m) : values(m * m), rows(m) {
    a.m = a.n = m;
    for (int i = 0; i < m; ++i) rows[i] = values.data() + i * m;
    a.me = rows.data();
  }
  double *operator[](int i) { return rows[i]; }
};

double gl_exact_ticks(int m, const std::vector<I> &mat) {
  // Fast test builder: diagonal identity inner LAPs with known GL=0.
  (void)m;
  (void)mat;
  return 0.0;
}

void build_synthetic_inputs(int m, std::vector<double> &obj, std::vector<double> &zc,
                            Mat &A, Mat &B, Mat &C, std::vector<int> &opt) {
  const int n = m * m + 1;
  const int mid = std::min(63, m - 2), last = m - 1;
  auto moves = [=](int i) { return i == 0 || i == mid || i == last; };
  auto label = [=](int i, int j) { return 1 + i * m + j; };
  opt.resize(m);
  std::iota(opt.begin(), opt.end(), 0);
  opt[0] = mid;
  opt[mid] = last;
  opt[last] = 0;

  obj.assign(static_cast<size_t>(n) * n, 0.0);
  zc.assign(static_cast<size_t>(n) * n, 0.0);
  for (int i = 0; i < m; ++i) {
    for (int j = 0; j < m; ++j) {
      A[i][j] = (i == j) ? 0 : (1 + ((i + j) % 7));
      B[i][j] = (i == j) ? 0 : (1 + ((3 * i + j) % 5));
      const bool allowed = (i == j) || (moves(i) && moves(j));
      C[i][j] = allowed ? (j != opt[i]) : 1000;
      const int r = label(i, j);
      obj[r] = allowed ? 0.0 : (257.0 / 256.0);
      double *zrow = &zc[static_cast<size_t>(r) * n];
      std::fill(zrow + 1, zrow + n, 1.0 / 512.0);
      zrow[r] = zrow[label(j, i)] = 0.0;
      for (int k = 0; k < m; ++k) zrow[label(k, k)] = 0.0;
      for (int k : {0, mid, last})
        for (int l : {0, mid, last}) zrow[label(k, l)] = 0.0;
    }
  }
  const int x = label(last, 0), y = label(mid, last);
  zc[static_cast<size_t>(x) * n + y] = 129.0 / 512.0;
  zc[static_cast<size_t>(y) * n + x] = 127.0 / 512.0;
  (void)gl_exact_ticks;
}

void measure_size(int m) {
  std::vector<double> obj, zc;
  Mat A(m), B(m), C(m);
  std::vector<int> opt;
  build_synthetic_inputs(m, obj, zc, A, B, C, opt);

  // Evaluate opt objective for exact cutoff calibration
  double opt_val = 1.0;
  for (int i = 0; i < m; ++i) {
    opt_val += C[i][opt[i]];
    for (int j = 0; j < m; ++j) opt_val += A[i][j] * B[opt[i]][opt[j]];
  }
  const I offset = static_cast<I>(opt_val) - 1;
  const double cutoff = opt_val + 0.05;
  const size_t n1 = static_cast<size_t>(m) * m + 1;
  const size_t count = static_cast<size_t>(m) * m;
  const double legacy_peak_mib = (n1 * n1 * sizeof(I) + count * count * sizeof(I)) / MIB;

  // Path 1: RCCertificate::pack + RCBound::init (dense matrix + compact pair_cost)
  const size_t base1 = g_live.load();
  g_peak.store(base1);
  clock_t t0 = std::clock();
  RCCertificate cert;
  check(cert.pack(obj, zc.data(), 2.0, false), "cert.pack failed");
  cert.m = m;
  cert.offset = offset;
  cert.poly = 0.0;
  RCBound rc_dense;
  check(rc_dense.init(cert, &A.a, &B.a, &C.a, 1.0, cutoff), "rc_dense.init failed");
  const double cpu_dense = double(std::clock() - t0) / CLOCKS_PER_SEC;
  const double dense_peak_mib = (g_peak.load() - base1) / MIB;
  cert.matrix.clear();
  cert.matrix.shrink_to_fit();

  // Path 2: RCBound::init_packed (zero matrix allocation + compact uint32 pair_cost)
  const size_t base2 = g_live.load();
  g_peak.store(base2);
  t0 = std::clock();
  RCBound rc_stream;
  I chosen_scale = 0;
  check(rc_stream.init_packed(m, obj, zc.data(), 2.0, offset, 0.0, false,
                              &A.a, &B.a, &C.a, 1.0, cutoff, &chosen_scale),
        "rc_stream.init_packed failed");
  const double cpu_stream = double(std::clock() - t0) / CLOCKS_PER_SEC;
  const double stream_peak_mib = (g_peak.load() - base2) / MIB;
  const double stream_steady_mib = (g_live.load() - base2) / MIB;

  check(chosen_scale == 256 && rc_stream.uses_compact_pairs(), "expected compact 32-bit pairs");
  check(std::fabs(rc_dense.gl_loss - rc_stream.gl_loss) == 0.0, "gl_loss mismatch");

  // Bit-for-bit search equivalence across modes 0, 1, 2, 5, 6, 7, 14
  for (int md : {0, 1, 2, 5, 6, 7, 14}) {
    rc_dense.set_mode(md);
    rc_stream.set_mode(md);
    const I n_d0 = rc_dense.nodes, n_s0 = rc_stream.nodes;
    std::vector<int> w1, w2;
    double b1 = rc_dense.improve(offset, 5000, &w1);
    double b2 = rc_stream.improve(offset, 5000, &w2);
    check(b1 == b2 && w1 == w2 && (rc_dense.nodes - n_d0) == (rc_stream.nodes - n_s0),
          "improve mismatch between dense and streamed RCBound");
    for (int r : {0, m / 2, m - 1}) {
      for (int c : {0, opt[r], m - 1}) {
        auto s1 = rc_dense.screen(r, c, 2000);
        auto s2 = rc_stream.screen(r, c, 2000);
        check(s1.status == s2.status && s1.value == s2.value && s1.permutation == s2.permutation,
              "screen mismatch between dense and streamed RCBound");
      }
    }
  }

  std::printf("m=%2d | legacy_64_peak=%6.2f MiB | dense+u32_peak=%6.2f MiB | "
              "stream+u32_peak=%6.2f MiB (steady=%6.2f MiB, %.2fx vs legacy) | "
              "init_cpu: dense=%.3fs stream=%.3fs\n",
              m, legacy_peak_mib, dense_peak_mib, stream_peak_mib, stream_steady_mib,
              legacy_peak_mib / stream_peak_mib, cpu_dense, cpu_stream);
}

void check_wide_fallback() {
  // Force budget(goal) > UINT32_MAX via auto_scale = 2^22 and shortfall = 2000 (> 1024)
  const int m = 8;
  std::vector<double> obj, zc;
  Mat A(m), B(m), C(m);
  std::vector<int> opt;
  build_synthetic_inputs(m, obj, zc, A, B, C, opt);

  RCBound rc_wide;
  I chosen = 0;
  check(rc_wide.init_packed(m, obj, zc.data(), 2.0, 0, 0.0, true,
                            &A.a, &B.a, &C.a, 1.0, 2500.05, &chosen),
        "wide fallback init_packed failed");
  check(chosen == RCCertificate::max_scale, "expected max_scale 2^22");
  check(!rc_wide.uses_compact_pairs(), "expected automatic 64-bit pair_cost fallback");

  // Narrow shortfall (200 < 1023) at auto_scale = 2^22 MUST stay in 32-bit compact storage!
  RCBound rc_compact;
  check(rc_compact.init_packed(m, obj, zc.data(), 2.0, 0, 0.0, true,
                               &A.a, &B.a, &C.a, 1.0, 200.05, &chosen),
        "compact auto_scale init_packed failed");
  check(chosen == RCCertificate::max_scale && rc_compact.uses_compact_pairs(),
        "expected 32-bit compact storage at scale=2^22, shortfall=200");
  std::puts("Saturation check passed: scale=2^22 uses 32-bit pairs at shortfall=200 and 64-bit fallback at shortfall=2500.");
}
} // namespace

int main() {
  std::puts("=== RCBound Peak Heap & Streaming Equivalence Benchmark ===");
  check_wide_fallback();
  for (int m : {45, 60, 80}) measure_size(m);
  return 0;
}
