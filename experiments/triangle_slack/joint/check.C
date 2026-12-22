// Independent small QAP oracle, including signed/asymmetric products,
// symmetric half entries, nonzero diagonals, and every forced assignment.
#include "rcbound.C"
#include <iostream>
#include <numeric>
#include <random>
#include <stdexcept>

using Status = RCBound::ChildStatus;

#define require(x) check_at((x), __LINE__)
void check_at(bool ok, int line) {
  if (!ok) throw std::runtime_error("joint search mismatch at " + std::to_string(line) + " mode " + std::to_string(trial_mode));
}

struct Mat {
  int m;
  MAT x{};
  std::vector<double> data;
  std::vector<double*> rows;
  explicit Mat(int n) : m(n), data(n*n), rows(n) {
    x.n=x.m=n;
    for (int i=0; i<n; ++i) rows[i]=data.data()+i*n;
    x.me=rows.data();
  }
  double *operator[](int i) { return rows[i]; }
};

I score(Mat &a, Mat &b, Mat &c, I shift, const std::vector<int> &p) {
  double q=shift;
  for (int i=0; i<a.m; ++i) {
    q+=c[i][p[i]];
    for (int j=0; j<a.m; ++j) q+=a[i][j]*b[p[i]][p[j]];
  }
  require(std::trunc(q)==q);
  return I(q);
}

void verify(int m, int sample, std::mt19937 &rng) {
  Mat a(m), b(m), c(m);
  const I shift=I(rng()%201)-100;
  const int n=m*m+1;
  RCCertificate cert;
  cert.m=m;
  cert.scale=1LL<<(8+rng()%15);
  cert.matrix.assign(n*n,0);
  for (int i=0; i<m; ++i) for (int j=0; j<m; ++j) {
    int subtract=sample%2 ? 7 : 0;
    a[i][j]=int(rng()%15)-subtract;
    b[i][j]=int(rng()%15)-subtract;
    c[i][j]=int(rng()%31)-15;
    if (i>j && sample%3) {
      a[j][i]=a[i][j]+=sample%3==1?.5:0;
      b[j][i]=b[i][j]+=sample%3==2?.5:0;
    }
    // Nonnegative, with identity zero, hence GL=0. Off-diagonal pair
    // terms deliberately differ in the two directions.
    const int r=1+i*m+j;
    if (i!=j) for (int t=0; t<n; ++t)
      cert.matrix[r*n+t]=rng()%(cert.scale+1);
  }
  std::vector<int> p(m);
  std::iota(p.begin(),p.end(),0);
  I opt=inf;
  cert.offset=inf;
  std::vector<I> forced(m*m,inf);
  do {
    I value=score(a,b,c,shift,p);
    opt=std::min(opt,value);
    std::vector<int> used{0};
    for (int i=0; i<m; ++i) {
      used.push_back(1+i*m+p[i]);
      auto &v=forced[i*m+p[i]];
      v=std::min(v,value);
    }
    I ticks=0;
    for (int u:used) for (int v:used) ticks+=cert.matrix[u*n+v];
    cert.offset=std::min(cert.offset,value-(ticks+cert.scale-1)/cert.scale);
  } while (std::next_permutation(p.begin(),p.end()));

  for (I target:{opt,opt+1,opt+25}) {
    RCBound rc;
    require(rc.init(cert,&a.x,&b.x,&c.x,shift,target-.95));
    auto test=[&](const RCBound::ChildResult &result, int i, int j, bool full) {
      I value=i<0?opt:forced[i*m+j];
      auto w=result.permutation;
      if (result.status==Status::Limited) {
        require(!full && w.empty());
      } else if (value>=target) {
        require(result.status==Status::Excluded && w.empty());
      } else {
        require(result.status==Status::Solved && value==result.value);
        auto sorted=w;
        std::sort(sorted.begin(),sorted.end());
        require(sorted==p && (i<0 || w[i]==j) && score(a,b,c,shift,w)==value);
      }
    };
    for (trial_mode=0; trial_mode<=7; ++trial_mode) {
      trial_tail=sample%2==0?10:4;
      test(rc.direct(1),-1,-1,false);
      test(rc.direct(100000),-1,-1,true);
      std::vector<int> witness;
      require(rc.improve(opt-50,100000,&witness)==std::min(target,opt));
      if (target>opt) require(witness.size()==p.size() && score(a,b,c,shift,witness)==opt);
      else require(witness.empty());
      for (int i=0; i<m; ++i) for (int j=0; j<m; ++j) {
        test(rc.screen(i,j,rng()%5),i,j,false);
        test(rc.screen(i,j,100000),i,j,true);
      }
    }
  }
}

void wide(int m) {
  Mat a(m), b(m), c(m);
  const int n=m*m+1;
  RCCertificate cert;
  cert.m=m;
  cert.matrix.resize(n*n);
  for (int i=0; i<m; ++i) for (int j=0; j<m; ++j) {
    int r=1+i*m+j;
    if (i!=j) cert.matrix[r]=1000;
    c[i][j]=i==j?0:10;
    I *line=&cert.matrix[r*n];
    std::fill(line+1,line+n,1);
    for (int k=0;k<m;++k) line[1+k*m+k]=0;
    line[1+j*m+i]=0;
  }
  RCBound rc;
  require(rc.init(cert,&a.x,&b.x,&c.x,0,.05));
  for (trial_mode=0;trial_mode<=7;++trial_mode) {
    require(rc.direct(m).status==Status::Limited);
    auto result=rc.direct(m+1);
    require(result.status==Status::Solved && result.value==0 && result.permutation[m-1]==m-1);
    require(rc.screen(m-1,0,100).status==Status::Excluded);
    require(rc.screen(m-1,m-1,m).status==Status::Solved);
  }
}
int main() {
  std::mt19937 rng(471990);
  for (int m=2; m<=7; ++m) for (int trial=0; trial<12; ++trial) verify(m,trial,rng);
  std::cout<<"72 enumerated QAPs x 3 cutoffs x 8 modes. All parent, forced and interruption checks passed.\n";
  for (int m:{64,65,80}) wide(m);
  std::cout<<"64, 65 and 80 free, highest-bit forced assignments and caps passed.\n";
}
