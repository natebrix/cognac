// Single-node CP experiment, run from the repository root. No search,
// incumbent updates, RC packing or shipping of the experimental cut.
#include "dnncut.C"
#include "settings.h"
#include "qap.h"
#include "assign.h"
#include <fstream>
#include <climits>
#include <numeric>
#include <random>
#include <sstream>
#include <stdexcept>

using std::vector;
constexpr int N = 80, K = 6, KEY = 49, LOW = 185318, HIGH = 199859;
static void check(bool ok, const char *why) { if (!ok) throw std::runtime_error(why); }

// F = d'z - 2 sum_{a<b} W_ab M_ab. All six sites are free. Even
// facilities fixed outside S contribute to d. A fixed-out KEY has z=0.
struct Flow {
  int m;
  vector<int> degree;
  vector<vector<int>> W;
  int key = -1;
  Flow(const QAP &q, const vector<int>& free): m(free.size()), degree(m), W(m, vector<int>(m)) {
    for (int i=0; i<m; ++i) {
      if (free[i] == KEY) key=i;
      for (int j=0; j<N; ++j) degree[i] += 2*q.B->me[free[i]][j];
      for (int j=0; j<m; ++j) W[i][j] = 2*q.B->me[free[i]][free[j]];
    }
    // Independent integer check on every possible membership set here.
    int best=INT_MAX, out=INT_MAX;
    auto visit = [&](auto &&self, int first, int left, int cost, unsigned mask) -> void {
      if (!left) {
        best=std::min(best,cost);
        if (key<0 || !(mask & (1u<<key))) out=std::min(out,cost);
        return;
      }
      for (int i=first; i<=m-left; ++i) {
        int next=cost+degree[i];
        for (int j=0; j<i; ++j) if (mask & (1u<<j)) next-=2*W[i][j];
        self(self,i+1,left-1,next,mask | (1u<<i));
      }
    };
    check(m<=30,"subset mask");
    visit(visit,0,K,0,0);
    check(best==(key<0 ? HIGH : LOW) && out==HIGH,"unexpected minima");
  }

  // Same G, h, norm and rounding accounting as CutProjector::add_cut.
  // src=-1 is local to this experiment. Never pass it to pool export.
  void append(CutProjector &pj, int s, bool center) const {
    CPCut row{s, (int)pj.terms.size(), 0, -1, -HIGH, 0, 0};
    auto add = [&](int i, int j, double c) {
      if (!c) return;
      pj.terms.push_back({i,j,c});
      row.g2 += (j<0 ? K : K*(K-1)/2)*c*c;
      row.absrow += (j<0 ? K : K*(K-1))*fabs(c);
    };
    vector<int> g(m),R(m),t(m);
    for (int i=0;i<m;++i) {
      g[i]=-degree[i]-(i==key ? HIGH-LOW : 0);
      R[i]=2*std::accumulate(W[i].begin(),W[i].end(),0);
    }
    int b=0;
    if (center) {
      // Minimize ||G||^2 in the affine family below. Rounding the
      // parameters keeps the coefficients exact and the row valid.
      double T=-std::accumulate(R.begin(),R.end(),0.)/(2*(m-1));
      double shift=((K-1)*T-std::accumulate(g.begin(),g.end(),0.))/m;
      b=std::lround(shift);
      for (int i=0;i<m;++i)
        t[i]=std::lround((2*(g[i]+shift)-R[i]-T)/(m+2*K-4));
    }
    // Add b (sum z - K) + sum t_i (sum_{j!=i} M_ij - (K-1) z_i).
    row.h+=K*b;
    for (int i=0;i<m;++i) {
      add(i,-1,g[i]+b-(K-1)*t[i]);
      for (int j=i+1;j<m;++j) add(i,j,2*W[i][j]+t[i]+t[j]);
    }
    row.t1=pj.terms.size();
    pj.cuts.push_back(row);
    pj.nu.push_back(0);
  }

  // Check the actual symmetric dense term and h correction at price one.
  // Only this row is active. Validate the factors of two on rank-one lifts.
  void verify(CutProjector &pj) const {
    const int n=pj.n1;
    vector<double> L((size_t)n*n), test(pj.nu.size());
    test.back()=1;
    double ab, hs;
    check(pj.dense_term(1,test,L.data(),ab,hs),"no dense term");
    auto &row=pj.cuts.back();
    check(hs>=row.h && hs-row.h<1e-7,"rhs");
    double l1=0, l2=0;
    for (double v:L) { l1+=fabs(v); l2+=v*v; }
    check(l1==row.absrow && ab>=l1 && l2==row.g2,"magnitudes");
    std::mt19937 rng(42);
    vector<int> p(m);
    std::iota(p.begin(),p.end(),0);
    for (int test=0;test<100;++test) {
      std::shuffle(p.begin(),p.end(),rng);
      int F=0; bool in=false;
      for (int i=m-K;i<m;++i) {
        in|=p[i]==key;
        F+=degree[p[i]];
        for (int j=m-K;j<m;++j) F-=W[p[i]][p[j]];
      }
      double cost=-row.h;
      for (int i=0;i<m;++i) for (int j=0;j<m;++j)
        cost+=L[(size_t)(1+i*m+p[i])*n+1+j*m+p[j]];
      check(cost==(in ? LOW : HIGH)-F && cost<=0,"dense cut on permutation");
    }
  }
};

struct Trial : CutProjector {
  int active=0, flow=-1;
  double peak=0;
  using CutProjector::CutProjector;
  void project(const double *X,double *Y,double beta,const unsigned char *elim,int it) override {
    CutProjector::project(X,Y,beta,elim,it);
    if (flow>=0 && nu[flow]>0) {
      ++active;
      peak=std::max(peak,beta*nu[flow]);
    }
  }
};

static void experiment(QAP &q, vector<int> ref, std::string name, int steps, int price) {
  const bool synthetic=name=="flow";
  const bool outside=name!="path";
  if (outside) std::swap(ref[6],ref[75]);  // force 6:49, keeping all of S free
  // Include the fractional witness support, then the lowest-degree
  // remaining facilities. All other assignments follow the reference.
  std::set<int> keep{0,7,19,29,33,37,42,45,51,58,59,63,67,79};
  if (!outside) keep.insert(KEY);
  vector<std::pair<double,int>> order;
  for (int i=0;i<N;++i) if (i!=KEY)
    order.push_back({std::accumulate(q.B->me[i],q.B->me[i]+N,0.),i});
  std::sort(order.begin(),order.end());
  for (auto [d,i]:order) if (keep.size() < (synthetic ? 14u : 24u)) keep.insert(i);
  vector<int> rows, cols(keep.begin(),keep.end());
  int m=cols.size();
  QAPAssignment fixes(N);
  for (int i=0;i<N;++i) {
    if (keep.count(ref[i])) rows.push_back(i);
    else fixes.fix(i,ref[i]);
  }
  check(rows.size()==cols.size() && rows[m-K]==N-K,"region not intact");
  QAP r;
  reduceQAP(&q,&r,fixes);
  Flow flow(q,cols);
  if (synthetic) {
    // Mechanism check: minimize only F with 49 out, on the 14 support
    // facilities. Each distance across S is one, all others zero.
    r.shift=0;
    for (int i=0;i<m;++i) for (int j=0;j<m;++j) {
      r.A->me[i][j]=(i>=m-K)!=(j>=m-K);
      int ext=flow.degree[j]-std::accumulate(flow.W[j].begin(),flow.W[j].end(),0);
      r.C->me[i][j]=(i>=m-K ? ext : 0);
    }
  }
  if (price) {
    // Same crossing objective as price.py, reduced through all the
    // outside fixes. Keep the constant separate from ADMM scaling.
    r.shift+=price*(flow.key<0 ? HIGH : LOW);
    for (int i=0;i<m;++i) for (int j=0;j<m;++j) {
      if ((i>=m-K)!=(j>=m-K)) r.A->me[i][j]-=price;
      int ext=flow.degree[j]-std::accumulate(flow.W[j].begin(),flow.W[j].end(),0);
      if (i>=m-K) r.C->me[i][j]-=price*ext;
      else if (j==flow.key) r.C->me[i][j]+=price*(HIGH-LOW);
    }
  }
  vector<int> p;
  for (int i:rows) p.push_back(std::lower_bound(cols.begin(),cols.end(),ref[i])-cols.begin());
  std::mt19937 rng(42);
  double upper=HUGE_VAL;
  for (int test=0;test<=100;++test) {
    if (test) std::shuffle(p.begin(),p.end(),rng);
    vector<int> perm=ref;
    double reduced=r.shift, raw=0;
    for (int i=0;i<m;++i) {
      perm[rows[i]]=cols[p[i]];
      reduced+=r.C->me[i][p[i]];
      for (int j=0;j<m;++j) reduced+=r.A->me[i][j]*r.B->me[p[i]][p[j]];
    }
    for (int i=0;i<N;++i) for (int j=0;j<N;++j)
      raw+=q.A->me[i][j]*q.B->me[perm[i]][perm[j]];
    int F=0; bool in=false;
    for (int i=N-K;i<N;++i) {
      in|=perm[i]==KEY;
      for (int j=0;j<N-K;++j) F+=2*q.B->me[perm[i]][perm[j]];
    }
    int rhs=in ? LOW : HIGH;
    check(F>=rhs && reduced==(synthetic ? F : raw)+price*(rhs-F),"reduction mismatch");
    upper=std::min(upper,reduced);
  }
  if (synthetic) upper=HIGH;
  printf("%s free %d price %d feasible %.0f  facilities",name.c_str(),m,price,upper);
  for (int j:cols) printf(" %d",j);
  puts("");

  DNNCutParams cp;
  std::ifstream file("experiments/triangle_slack/tai80b/tai80b.comb7.txt");
  std::string line;
  while (std::getline(file,line)) {
    std::istringstream in(line);
    vector<int> v;
    for (int i; in>>i;) v.push_back(i);
    if (!v.empty()) cp.regions.push_back(v);
  }
  auto regions=cut_regions(cp,rows,N,m);
  vector<int> sites(K);
  std::iota(sites.begin(),sites.end(),m-K);
  int s=0;
  while (s<(int)regions.size() && regions[s].loc!=sites) ++s;
  check(s<(int)regions.size(),"S not present");
  DNNParams par;
  par.gamma=par.gamma1=1; par.cheb_degree=3; par.tight_lam=2; par.beta=.21; par.refresh=120;
  par.beta_sched="w=0.36,wc=2.88"; par.cross=2;
  par.hopeless_after=0; par.stall_window=0; par.tol=0;
  par.inner_lap=DNN_LAP_EXACT; par.lazycert=par.cp_lazycert=0;
  par.max_iter=100;
  DNNWarm initial;
  auto first=dnn_bound(r.A,r.B,r.C,r.shift,HUGE_VAL,par,nullptr,&initial);
  check(first.status!=DNN_ERROR && first.lb<=upper,"first certificate");
  printf("first %d LB %.4f CPU %.3f s\n",first.iterations,first.lb,first.cpu);
  vector<vector<double>> P,M;
  aggregate_all(regions,initial.Y,Lift{m,0},m*m+1,P,M);
  vector<double> lin,pairs;
  for (auto &v:P) lin.insert(lin.end(),v.begin(),v.end());
  for (auto &v:M) pairs.insert(pairs.end(),v.begin(),v.end());
  for (int add:{0,1,2}) {
    if (price && add) break;
    Trial pj(m,regions,{},0);
    pj.sep_k=1000; pj.sep_every=100;
    pj.separate(lin,pairs);
    if (add) {
      pj.flow=pj.cuts.size();
      flow.append(pj,s,add==2);
      flow.verify(pj);
    } else {
      // separate() partial-sorts sep_k + cuts.size() rows. Reserve the
      // same slot in every arm to avoid changing the order of ties. This
      // empty row is strictly slack and its correction stays zero.
      pj.cuts.push_back({s,0,0,-1,1,1,0});
      pj.nu.push_back(0);
    }
    pj.trace_hist=true; pj.stall_first=first.lb;
    par.ycuts=&pj; par.max_iter=steps; par.cut_round=1; par.warm_primal=1;
    DNNWarm save;
    auto res=dnn_bound(r.A,r.B,r.C,r.shift,HUGE_VAL,par,&initial,&save);
    check(res.status!=DNN_ERROR && res.iterations==steps && std::isfinite(res.lb) &&
          res.lb<=upper,"CP certificate");
    printf("%s %d CP %.4f best %.4f CPU %.3f s  flow active %d peak_price %.6g final_price %.6g\n",
           add==0?"triangles":add==1?"plus_flow":"centered",steps,res.lb,std::max(first.lb,res.lb),res.cpu,
           pj.active,pj.peak*save.scale,add ? pj.beta_last*pj.nu[pj.flow]*save.scale : 0);
    printf("checks");
    for (auto [it,b]:pj.best_hist) if (it==100 || it==250 || it==500 || it%1000==0)
      printf(" %d=%.4f",it,b);
    puts("");
  }
}

int main(int argc,char **argv) {
  try {
    settings_load(); dnn_set_blas_threads(1);
    setvbuf(stdout,nullptr,_IOLBF,0);
    check(argc==3 || argc==4,"usage: flow path|outside|flow CP_steps [price]");
    std::string name=argv[1];
    check(name=="path" || name=="outside" || name=="flow","unknown case");
    char dat[]="qaplib/tai80b.dat";
    QAP *q=readQAPLIB(dat);
    check(q && q->A->m==N && symmetrize_QAP(q),"input");
    std::ifstream f("QAPSOLN/tai80b.sln");
    int n,v;
    check((f>>n>>v) && n==N && v==818415043,"reference");
    vector<int> p(N);
    for (int &x:p) { check(bool(f>>x),"reference length"); --x; }
    check(p[6]==0 && p[75]==KEY,"reference orientation");
    int price=argc==4 ? std::stoi(argv[3]) : 0;
    check(price>=0 && price<=(name=="flow" ? 1 : 402) && std::stoi(argv[2])>0,"bad price/steps");
    experiment(*q,p,name,std::stoi(argv[2]),price);
    delete q;
  } catch (const std::exception &e) { fprintf(stderr,"%s\n",e.what()); return 1; }
}
