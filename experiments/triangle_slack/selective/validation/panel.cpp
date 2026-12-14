// Exercise the public production API on one original dense CP certificate.
// The warm residual exporter uses B rows for its linear objective.
#include "rcbound.h"
#include <algorithm>
#include <cmath>
#include <ctime>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string_view>
#include <utility>

namespace {
using Status = RCBound::ChildStatus;
constexpr int N = RCBound::max_free;
constexpr int parent_cap = 5000000, child_cap = 20000, retry_cap = 500000;

void check(bool ok) {
  if (!ok) throw std::runtime_error("inconsistent RC replay");
}

double cpu() { return double(std::clock()) / CLOCKS_PER_SEC; }

struct Matrix {
  MAT mat{};
  double *rows[N], data[N][N];
  void read(int m, bool transpose = false) {
    mat.m = mat.n = m;
    mat.me = rows;
    for (int i = 0; i < m; ++i) {
      rows[i] = data[i];
      for (int j = 0; j < m; ++j)
        std::cin >> (transpose ? data[j][i] : data[i][j]);
    }
  }
};

struct Measure {
  RCBound &rc;
  long long nodes = rc.nodes, leaves = rc.leaves;
  double start = cpu();

  void record(const char *which, int row, int col, int cap, Status status,
              double value, const std::vector<int> &perm) const {
    const double seconds = cpu() - start;
    check(status != Status::Invalid && rc.nodes - nodes <= cap);
    check(status != Status::Limited || rc.nodes - nodes == cap);
    check((status == Status::Solved) == !perm.empty());
    const char *outcome = status == Status::Solved ? "solved" :
                          status == Status::Limited ? "limit" : "closed";
    std::cout << which << ' ' << row << ' ' << col << ' ' << outcome << ' '
              << std::defaultfloat << std::setprecision(17) << value << ' '
              << rc.nodes - nodes << ' ' << rc.leaves - leaves << ' '
              << std::fixed << std::setprecision(6) << seconds;
    for (int p : perm) std::cout << ' ' << p;
    std::cout << '\n';
  }
};
}

int main(int argc, char **argv) {
  const bool all = argc == 2 && std::string_view(argv[1]) == "--all-screens";
  check(argc == 1 || all);
  std::ios::sync_with_stdio(false);
  std::cin.tie(nullptr);
  std::cout << std::fixed << std::setprecision(6);
  RCCertificate cert;
  int m, cuts, index;
  long long goal;
  double base, shift;
  char side;
  std::cin >> base >> cert.poly >> side >> index >> m >> cert.offset >> goal >> cuts;
  check(std::cin && m >= 2 && m <= N && base < goal && cuts == 0);
  check((side == 'r' || side == 'c') && index >= 0 && index < m);
  cert.m = m;
  Matrix a, b, c;
  b.read(m);
  a.read(m);
  cert.matrix.resize((m*m + 1)*(m*m + 1));
  for (auto &x : cert.matrix) std::cin >> x;
  std::cin >> shift;
  c.read(m, true);
  check(std::cin && (std::cin >> std::ws).eof());

  RCBound rc;
  const double start = cpu();
  check(rc.init(cert, &a.mat, &b.mat, &c.mat, shift, goal - 0.5));
  std::cout << cpu() - start << '\n';
  if (!all) for (bool split : {false, true}) {
    std::vector<int> perm;
    const Measure t{rc};
    const double lb = split ? rc.improve_split(base, parent_cap, &perm)
                            : rc.improve(base, parent_cap, &perm);
    check(base <= lb && lb <= goal);
    const auto status = !perm.empty() ? Status::Solved :
                        lb == goal ? Status::Excluded : Status::Limited;
    t.record(split ? "split" : "staged", -1, -1, parent_cap, status, lb, perm);
  }

  // For direct comparison, also check each line independently of parent
  // success. Aggregate results charge only lines actually needed by each arm.
  std::vector<std::pair<int, int>> limited;
  auto run = [&](int row, int col, bool retry) {
    const Measure t{rc};
    auto result = retry ? rc.retry(row, col, retry_cap) : rc.screen(row, col, child_cap);
    t.record(retry ? "retry" : "screen", row, col, retry ? retry_cap : child_cap,
             result.status, result.value, result.permutation);
    return result.status;
  };
  for (int i = 0; i < m; ++i) {
    int row = side == 'r' ? index : i, col = side == 'c' ? index : i;
    if (run(row, col, false) == Status::Limited) limited.emplace_back(row, col);
  }
  if (all || limited.size() <= static_cast<size_t>(std::min(10, m/4)))
    for (auto [r, c_] : limited) run(r, c_, true);
}
