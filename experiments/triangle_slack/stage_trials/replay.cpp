// Search-only benchmark. Expose RCBound internals in this translation unit
// for loading compact checkpoints and setting an intermediate integer goal.
#include <algorithm>
#include <cassert>
#include <cmath>
#include <ctime>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <memory>
#include <vector>
#include "mat.h"
#define private public
#include "rcbound.h"
#undef private
#include "rcbound.C"

using Status = RCBound::ChildStatus;

struct Input {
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

double cpu() { return double(std::clock()) / CLOCKS_PER_SEC; }

struct Trial {
  double bound;
  std::vector<int> witness;
  int left;

  // One stage, exploiting the production direct() result contract.
  bool stage(RCBound &rc, I target, int cap) {
    auto &goal = rc.impl->goal;
    const I original = goal;
    assert(target <= goal && target > bound && cap > 0 && cap <= left);
    goal = target;
    I start = rc.nodes;
    auto r = rc.direct(cap);
    goal = original;
    left -= int(rc.nodes - start);
    assert(left >= 0 && r.status != Status::Invalid);
    if (r.status == Status::Limited) {
      assert(rc.nodes-start == cap && r.permutation.empty());
      return false;
    }
    if (r.status == Status::Solved) {
      assert(r.value >= bound && r.value < target && !r.permutation.empty());
      bound = r.value;
      witness = r.permutation;
      return false;
    }
    bound = target;
    return true;
  }

  void run(RCBound &rc, std::string policy) {
    const I goal = rc.impl->goal, low = std::ceil(bound);
    if (policy == "legacy") {
      bound = rc.improve(bound, left, &witness);
    } else if (policy == "direct") {
      stage(rc, goal, left);
    } else if (policy == "half") {
      // One scale-free intermediate bound, then use every remaining visit.
      const I mid = low + (goal-low)/2;
      if (mid > low && !stage(rc, mid, left)) return;
      if (left) stage(rc, goal, left);
    } else {
      assert(policy == "reserve");
      // A capped miss yields no proof. Spend the reserved quarter of
      // visits on a sequence of increasingly strong, lower targets.
      if (stage(rc, goal, left-left/4) || !witness.empty()) return;
      I floor = low;
      while (left && goal-floor > 1) {
        floor += (goal-floor)/2;
        if (!stage(rc, floor, left)) return;
      }
    }
  }
};

int main(int argc, char **argv) {
  std::ios::sync_with_stdio(false);
  std::cin.tie(nullptr);
  int m, cap, repeat;
  I goal, offset, gl;
  double base, poly, shift;
  std::cin >> m >> offset >> goal >> base >> poly >> cap >> repeat;
  assert(m >= 2 && m <= 50 && cap > 0 && repeat > 0 && base < goal);
  Input a,b,c;
  b.read(m);
  a.read(m);
  std::cin >> shift;
  c.read(m, true);
  RCBound rc;
  double setup = 0;
  if (argc == 2) {
    RCCertificate cert;
    cert.m = m;
    cert.offset = offset;
    cert.poly = poly;
    const size_t n = m*m+1;
    cert.matrix.resize(n*n);
    std::ifstream in(argv[1], std::ios::binary);
    in.read(reinterpret_cast<char *>(cert.matrix.data()), n*n*sizeof(I));
    assert(in && in.peek() == EOF);
    setup = cpu();
    if (!rc.init(cert, &a.mat, &b.mat, &c.mat, shift, goal-0.5)) return 2;
    setup = cpu() - setup;
  } else {
    assert(argc == 1);
    I recorded, k;
    std::cin >> recorded >> k >> gl;
    assert(recorded == goal && k == offset);
    auto &p = *(rc.impl = std::make_unique<RCBound::Impl>());
    p.m = m;
    p.goal = goal;
    p.offset = offset;
    p.gl = gl;
    p.scale = 256;
    if (!p.objective(&a.mat, &b.mat, &c.mat, shift)) return 2;
    const double loss = poly - double(gl)/p.scale;
    assert(loss >= -1e-4 && loss <= (m+1)*(m+1)/256. + 1e-4);
    const I budget = p.budget(goal);
    p.levels.reset(new Matrix[m]);
    p.pair_cost.assign(m*m*m*m, 0);
    // Same triangular encoding and omissions as warm/residual.cpp.
    for (int i = 0; i < m; ++i)
      for (int j = 0; j < m; ++j) {
        std::cin >> p.outer[i][j];
        assert(p.outer[i][j] >= 0);
      }
    for (int x = 0; x < m*m; ++x)
      for (int y = x+1; y < m*m; ++y) {
        if (x/m == y/m || x%m == y%m ||
            p.outer[x/m][x%m] + p.outer[y/m][y%m] > budget) continue;
        I z;
        std::cin >> z;
        assert(z >= 0 && z <= budget+1);
        p.pair_cost[x*m*m+y] = p.pair_cost[y*m*m+x] = z;
      }
  }
  assert(std::cin && (std::cin >> std::ws).eof());
  std::vector<std::string> policies = {"legacy","direct","half","reserve"};
  std::cout << std::setprecision(17);
  for (int round = 0; round < repeat; ++round) {
    for (const auto &policy : policies) {
      rc.nodes = rc.leaves = 0;
      Trial t{base, {}, cap};
      const double start = cpu();
      t.run(rc,policy);
      const double elapsed = cpu() - start;
      assert(rc.nodes <= cap && rc.impl->goal == goal);
      std::cout << policy << " " << round << " " << t.bound << " " << rc.nodes
                << " " << rc.leaves << " " << setup << " " << elapsed;
      for (int j : t.witness) std::cout << ' ' << j;
      std::cout << std::endl;
    }
    std::rotate(policies.begin(), policies.begin()+1, policies.end());
  }
}
