#include "rcbound.h"

#include <ctime>
#include <iomanip>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
using I = long long;
using Status = RCBound::ChildStatus;
static_assert(sizeof(I) == 8 && sizeof(double) == 8);
void check(bool ok) { if (!ok) throw std::runtime_error("bad snapshot"); }
struct Matrix {
  MAT mat{};
  std::vector<double> a;
  std::vector<double*> r;
  void read(int m, std::ifstream &f) {
    a.resize(m*m); r.resize(m);
    f.read(reinterpret_cast<char *>(a.data()), sizeof(double)*m*m);
    mat.m=mat.n=m; mat.me=r.data();
    for(int i=0;i<m;++i) r[i]=a.data()+i*m;
  }
};
}

int main(int argc, char **argv) {
  if(argc<3) return 2;
  std::ifstream f(argv[1], std::ios::binary);
  I meta[3];
  double info[3];
  f.read(reinterpret_cast<char *>(meta), sizeof meta);
  f.read(reinterpret_cast<char *>(info), sizeof info);
  check(f.good() && meta[0]>=2 && meta[0]<=RCBound::max_free);
  RCCertificate cert;
  int m=cert.m=meta[0], n=m*m+1; cert.offset=meta[1]; cert.scale=meta[2]; cert.poly=info[0];
  Matrix a,b,c; for(auto x:{&a,&b,&c})x->read(m,f);
  cert.matrix.resize(n*n); f.read(reinterpret_cast<char *>(cert.matrix.data()), n*n*sizeof(I));
  check(f.good() && f.peek()==EOF);
  RCBound rc; check(rc.init(cert,&a.mat,&b.mat,&c.mat,info[1],info[2]));
  for (int j=2; j<argc; ++j) {
    const auto start = rc.nodes;
    const auto begin = std::clock();
    const int limit = std::stoi(argv[j]);
    const auto res = rc.direct(limit);
    const double cpu = double(std::clock()-begin)/CLOCKS_PER_SEC;
    check(res.status != Status::Invalid);
    if (argc > 3) {
      check(res.status != Status::Solved);
      std::cout << limit << "," << rc.nodes-start << ","
                << (res.status==Status::Excluded) << "," << std::fixed << std::setprecision(6)
                << cpu << std::endl;
    }
  }
}
