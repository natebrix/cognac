// Replay trusted inputs from warm/residual.py, with either the archived
// reduced costs or the original, dense integer certificate.
#include "rcbound.C"
#include <ctime>
#include <iostream>
#include <iomanip>
#include <stdexcept>
#include <string>

using Status = RCBound::ChildStatus;

static void check(bool pass) { if (!pass) throw std::runtime_error("bad replay"); }

struct Replay {
  RCBound bound;
  int m = 0;
  I target = 0;

  // Fresh snapshots contain the reduced objective with the exact coefficients
  // passed to production init, including possible halves.
  void fresh() {
    auto read_bytes=[](auto *p, size_t n=1) {
      std::cin.read(reinterpret_cast<char*>(p),n*sizeof(*p));
      check(std::cin.good());
    };
    I size;
    RCCertificate cert;
    double shift, cutoff;
    read_bytes(&size);
    check(size>=2 && size<=N);
    cert.m=m=int(size);
    read_bytes(&cert.offset); read_bytes(&cert.scale); read_bytes(&cert.poly);
    read_bytes(&shift); read_bytes(&cutoff);
    MAT v[3]{};
    std::vector<double> values[3];
    std::vector<double*> pointers[3];
    for (int k=0; k<3; ++k) {
      values[k].resize(m*m);
      read_bytes(values[k].data(),m*m);
      for (int i=0; i<m; ++i) pointers[k].push_back(values[k].data()+i*m);
      v[k].m=v[k].n=m; v[k].me=pointers[k].data();
    }
    cert.matrix.resize((1+m*m)*(1+m*m));
    read_bytes(cert.matrix.data(),cert.matrix.size());
    check(std::cin.peek()==EOF && bound.init(cert,v,v+1,v+2,shift,cutoff));
    target=bound.impl->goal;
  }

  void read(bool cache, double poly) {
    int cuts = 0;
    RCCertificate cert;
    std::cin >> m >> cert.offset >> target >> cuts;
    check(std::cin.good() && m >= 2 && m <= N && cuts == 0);
    check(-limit <= cert.offset && cert.offset <= limit && -limit < target && target <= limit+1);
    cert.m = m;
    cert.poly = poly;
    MAT a{}, b{}, c{};
    double av[N][N], bv[N][N], cv[N][N], *ap[N], *bp[N], *cp[N];
    a.n = a.m = b.n = b.m = c.n = c.m = m;
    a.me = ap; b.me = bp; c.me = cp;
    for (int i = 0; i < m; ++i) { ap[i]=av[i]; bp[i]=bv[i]; cp[i]=cv[i]; }
    for (auto z : {bp,ap})
      for (int i=0; i<m; ++i) for (int j=0; j<m; ++j) std::cin >> z[i][j];
    if (!cache) {
      int n = 1 + m*m;
      cert.matrix.resize(n*n);
      for (auto &x: cert.matrix) std::cin >> x;
    } else {
      I goal, offset;
      bound.impl = std::make_unique<RCBound::Impl>();
      auto &x = *bound.impl;
      x.m=m; x.scale=256; x.goal=target; x.offset=cert.offset;
      std::cin >> goal >> offset >> x.gl;
      check(std::cin.good() && x.goal==goal && offset==x.offset);
      const double loss=poly-x.gl/256.;
      check(loss>=-1.e-4 && loss<=(m+1)*(m+1)/256.+1.e-4);
      const int n=m*m;
      x.levels.reset(new Matrix[m]);
      x.pair_cost.assign(n*n,0);
      I room = x.budget(target);
      for (int i=0; i<n; ++i) {
        std::cin >> x.outer[i/m][i%m];
        check(std::cin.good() && x.outer[i/m][i%m] >= 0 && x.outer[i/m][i%m] <= inf/N);
      }
      for (int i=0; i<n; ++i) for (int j=i+1; j<n; ++j) {
        if (i/m==j/m || i%m==j%m || x.outer[i/m][i%m]+x.outer[j/m][j%m]>room) continue;
        I v;
        std::cin >> v;
        check(std::cin.good() && v>=0 && v<=room+1);
        x.pair_cost[i*n+j]=x.pair_cost[j*n+i]=v;
      }
    }
    I shift;
    std::cin >> shift;
    for (int i=0; i<m; ++i) for (int j=0; j<m; ++j) std::cin >> cv[j][i];
    check(!std::cin.fail() && (std::cin>>std::ws).eof());
    if (cache) check(bound.impl->objective(&a,&b,&c,shift));
    else check(bound.init(cert,&a,&b,&c,shift,target-1.0));
  }

  void once(int pos, int cap, int row=-1, int col=-1, const double *base=nullptr) {
    auto &x = *bound.impl;
    const I visits=bound.nodes, leaves=bound.leaves;
    auto start = std::clock();
    RCBound::ChildResult r;
    double earned = 0;
    if (base) {
      // Mixed modes spend at most a fifth of the allowance on the
      // production schedule. Keep its finished stages on a failed retry.
      const int mode = trial_mode;
      const bool mixed = mode >= 10;
      if (mixed) trial_mode = 0;
      earned = bound.improve(*base, mixed ? cap/5 : cap, &r.permutation);
      if (mixed && earned < target && r.permutation.empty()) {
        trial_mode = mode - 10;
        const int left = cap - int(bound.nodes - visits);
        check(left > 0);
        auto final = bound.direct(left);
        check(final.status != Status::Invalid);
        if (final.status == Status::Excluded) earned = target;
        if (final.status == Status::Solved) {
          check(final.value >= earned);
          earned = final.value;
          r.permutation = std::move(final.permutation);
        }
      }
      trial_mode = mode;
      check(*base <= earned && earned <= target);
      if (r.permutation.empty()) {
        r.status = earned == target ? Status::Excluded : Status::Limited;
      } else {
        check(std::floor(earned) == earned);
        r.status = Status::Solved;
        r.value = static_cast<I>(earned);
      }
    } else r = row < 0 ? bound.direct(cap) : bound.screen(row,col,cap);
    double cpu = double(std::clock()-start)/CLOCKS_PER_SEC;
    check(r.status!=Status::Invalid);
    std::string witness="-", status="limit";
    if (r.status==Status::Excluded) status="closed";
    if (r.status==Status::Solved) {
      status="solved"; witness.clear();
      std::vector<int> used(m);
      for (int i=0; i<m; ++i) {
        int j=r.permutation.at(i);
        check(j>=0 && j<m && !used[j]++);
        x.chosen[j]=i;
        if (i) witness+=":";
        witness+=std::to_string(j);
      }
      check(x.evaluate()==r.value && r.value<target && (row<0 || r.permutation[row]==col));
    } else check(r.permutation.empty());
    std::cout << pos << ',' << row << ',' << col << ',' << status << ',' << r.value << ','
              << bound.nodes-visits << ',' << bound.leaves-leaves << ',' << cpu << ',' << witness;
    if (base) std::cout << ',' << std::setprecision(17) << earned << std::setprecision(6);
    std::cout << '\n';
  }
};

int main(int argc, char **argv) {
  check(argc>=8);
  std::ios::sync_with_stdio(false);
  std::cin.tie(nullptr);
  int cap=std::stoi(argv[1]), repeat=std::stoi(argv[2]);
  trial_tail=std::stoi(argv[3]);
  check(cap>0 && repeat>0 && trial_tail>=0 && trial_tail<=16);
  std::string line=argv[4];
  Replay r;
  if (std::stoi(argv[5])==2) r.fresh();
  else r.read(std::stoi(argv[5]), std::stod(argv[6]));
  for (int k=0; k<repeat; ++k) {
    // Alternate order to reduce timing bias.
    for (int a=7; a<argc; ++a) {
      trial_mode=std::stoi(argv[k%2 ? argc-1-(a-7) : a]);
      check((trial_mode>=0 && trial_mode<=7) ||
            (line.rfind("staged:",0)==0 && trial_mode>=10 && trial_mode<=17));
      if (line=="-") r.once(k,cap);
      else if (line.rfind("staged:", 0) == 0) {
        const double base = std::stod(line.substr(7));
        r.once(k, cap, -1, -1, &base);
      } else if (line=="all") {
        for (int i=0; i<r.m; ++i)
          for (int j=0; j<r.m; ++j) r.once(k,cap,i,j);
      } else {
        int pos=std::stoi(line.substr(1));
        for (int i=0; i<r.m; ++i)
          r.once(k,cap,line[0]=='r'?pos:i,line[0]=='r'?i:pos);
      }
      std::cout << "end," << trial_mode << std::endl;
    }
  }
}
