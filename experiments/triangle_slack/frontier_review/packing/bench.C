// One initialization per process. The harness imports the same allocation
// counter and synthetic generator from the pinned frontier branch.
#include <cstddef>
#include <fstream>
#include <iostream>
#include <iomanip>
#include <string>
#include <sys/resource.h>
#include "frontier_bench.inc"

int main(int argc, char **argv) {
  check(argc == 4, "expected input, local row, path");
  const bool synthetic = std::string(argv[1]) == "synthetic";
  const int row = std::stoi(argv[2]);
  const int m = synthetic ? 80 : 57;
  const size_t n = m*m + 1;
  std::vector<double> obj, zc;
  Mat a(m), b(m), c(m);
  I offset;
  double poly = 0, shift = 1, cutoff;
  if (synthetic) {
    std::vector<int> opt;
    build_synthetic_inputs(m, obj, zc, a, b, c, opt);
    double value = shift;
    for (int i = 0; i < m; ++i) {
      value += c[i][opt[i]];
      for (int j = 0; j < m; ++j) value += a[i][j] * b[opt[i]][opt[j]];
    }
    offset = static_cast<I>(value) - 1;
    cutoff = value + 0.05;
  } else {
    std::ifstream input(argv[1], std::ios::binary);
    auto read = [&](auto *dst, size_t count) {
      input.read(reinterpret_cast<char *>(dst), count * sizeof(*dst));
      check(input.good(), "bad input");
    };
    I h[3];
    read(h, 3);
    check(h[0] == m && h[2] == 256, "bad header");
    offset = h[1];
    read(&poly, 1);
    read(&shift, 1);
    read(&cutoff, 1);
    for (auto *mat : {&a, &b, &c}) read(mat->values.data(), m*m);
    // Recreate the exact tick values via a dyadic input and Zc = 0.
    obj.resize(n*n);
    zc.assign(n*n, 0.);
    std::vector<I> ticks(n);
    for (size_t i = 0; i < n; ++i) {
      read(ticks.data(), n);
      for (size_t j = 0; j < n; ++j) obj[i*n+j] = ticks[j] / 256.;
    }
    check(input.peek() == EOF, "trailing data");
  }
  const bool stream = std::string(argv[3]) == "stream";
  const size_t base = g_live.load();
  g_peak.store(base);
  const auto start = std::clock();
  RCCertificate cert;
  RCBound bound;
  if (stream) {
#ifdef FRONTIER
    I scale = 0;
    check(bound.init_packed(m, obj, zc.data(), 2., offset, poly, false, &a.a, &b.a,
                            &c.a, shift, cutoff, &scale) && scale == 256, "stream init");
#else
    throw std::runtime_error("no streaming path");
#endif
  } else {
    check(cert.pack(obj, zc.data(), 2., false), "packing");
    cert.offset = offset;
    cert.poly = poly;
    cert.m = m;
    check(bound.init(cert, &a.a, &b.a, &c.a, shift, cutoff), "dense init");
  }
  const double elapsed = double(std::clock()-start) / CLOCKS_PER_SEC;
  const size_t peak = g_peak.load() - base;
  rusage usage{};
  check(!getrusage(RUSAGE_SELF, &usage), "RSS");
#ifdef FRONTIER
  check(bound.uses_compact_pairs(), "expected 32-bit pairs");
#endif
  std::cout << std::fixed << std::setprecision(6) << elapsed << ',' << peak << ','
            << usage.ru_maxrss << ',' << std::setprecision(17) << bound.gl_loss;
  // Keep validation outside the measured initialization.
  const auto record = [&](RCBound::ChildResult x) {
    using S = RCBound::ChildStatus;
    check(x.status != S::Invalid, "invalid search");
    std::cout << ',' << (x.status == S::Limited ? "limit" : x.status == S::Solved ? "solved" : "closed")
              << '/' << x.value << '/' << bound.nodes << '/' << bound.leaves;
    for (int v : x.permutation) std::cout << '/' << v;
  };
  record(bound.direct(100000));
  for (int j : {0,m/2,m-1}) record(bound.screen(row, j, 20000));
  std::cout << '\n';
}
