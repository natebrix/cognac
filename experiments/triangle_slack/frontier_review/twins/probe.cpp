// Single-hop research replay against rc-frontier at 40133b4d.
// Target input supplies only the reduced objective. Never inspect its CP certificate.
#include "rcbound.h"
#include <cmath>
#include <ctime>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>

namespace {
using I = long long;
using Status = RCBound::ChildStatus;
constexpr int m = 56;
constexpr int n = m*m + 1;
static_assert(sizeof(I) == 8 && sizeof(double) == 8);

void check(bool ok) {
  if (!ok) throw std::runtime_error("invalid twin replay");
}

struct Matrix {
  MAT mat{};
  double values[m][m], *rows[m];
  void read(std::ifstream &f) {
    f.read(reinterpret_cast<char *>(values), sizeof values);
    mat.m = mat.n = m;
    mat.me = rows;
    for (int i = 0; i < m; ++i) rows[i] = values[i];
  }
};

struct Snapshot {
  Matrix a, b, c;
  double shift, cutoff;
  RCCertificate cert;
  Snapshot(const char *file, bool source) {
    std::ifstream f(file, std::ios::binary);
    I meta[3];
    double info[3];
    f.read(reinterpret_cast<char *>(meta), sizeof meta);
    f.read(reinterpret_cast<char *>(info), sizeof info);
    check(f.good() && meta[0] == m && meta[2] == 256 && info[2] == 608215054.05);
    shift = info[1];
    cutoff = info[2];
    for (auto x : {&a,&b,&c}) x->read(f);
    check(f.good());
    if (!source) return;
    cert.m = m;
    cert.offset = meta[1];
    cert.scale = meta[2];
    cert.poly = info[0];
    cert.matrix.resize(n*n);
    f.read(reinterpret_cast<char *>(cert.matrix.data()), n*n*sizeof(I));
    check(f.good() && f.peek() == EOF);
  }
};

double cpu() { return double(std::clock()) / CLOCKS_PER_SEC; }

#ifndef REPLAY_CURRENT
void run(const char *side, RCBound &bound, int mode, int cap, double setup) {
  const I nodes = bound.nodes, leaves = bound.leaves;
  bound.set_mode(mode);
  const double start = cpu();
  const auto r = bound.direct(cap);
  const double cost = cpu() - start;
  // Both test paths are off the optimum. A witness needs independent review.
  check(r.status == Status::Excluded || r.status == Status::Limited);
  const bool closed = r.status == Status::Excluded;
  check(r.permutation.empty() && bound.nodes-nodes <= cap && (closed || bound.nodes-nodes == cap));
  std::cout << side << ',' << bound.zero_visit_bound() << ',' << bound.uses_compact_pairs()
            << ',' << mode << ',' << cap << ',' << (closed ? "excluded" : "limited")
            << ',' << bound.nodes-nodes << ',' << bound.leaves-leaves
            << ',' << std::fixed << std::setprecision(6) << setup << ',' << cost << std::endl;
}
#endif
}

#ifdef REPLAY_CURRENT
// Recheck the source directly with the unmodified triangle-slack kernel.
// argv[1] is the only snapshot and neither a second bound nor a new CP phase is needed.
int main(int argc, char **argv) {
  if (argc != 2) return 2;
  Snapshot src(argv[1], true);
  RCBound p;
  check(p.init(src.cert, &src.a.mat, &src.b.mat, &src.c.mat, src.shift, src.cutoff));
  for (int cap : {200000,400000,1000000}) {
    const I start = p.nodes;
    const double t = cpu();
    const auto r = p.direct(cap);
    const double cost = cpu()-t;
    check(r.status == Status::Excluded || r.status == Status::Limited);
    std::cout << cap << ',' << (r.status == Status::Excluded ? "excluded" : "limited")
              << ',' << p.nodes-start << ',' << std::fixed << std::setprecision(6) << cost << std::endl;
  }
}
#else
int main(int argc, char **argv) {
  if (argc != 4) return 2;
  Snapshot src(argv[1], true), dst(argv[2], false);
  int cap = std::stoi(argv[3]);
  check(cap == 200000 || cap == 5000000);
  RCBound p, q;
  double start = cpu();
  check(p.init(src.cert, &src.a.mat, &src.b.mat, &src.c.mat, src.shift, src.cutoff));
  double init = cpu() - start;
  start = cpu();
  check(q.transfer(p, &dst.a.mat, &dst.b.mat, &dst.c.mat, dst.shift, dst.cutoff));
  double transfer = cpu() - start;
  for (int mode : {0, 6}) {
    run("own", p, mode, cap, init);
    run("twin", q, mode, cap, transfer);
  }
}
#endif
