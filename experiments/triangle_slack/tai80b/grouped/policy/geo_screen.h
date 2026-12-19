// Research build only. One attempt after branch() and the RC screen.
// Inputs and survivors use original indices. The DNN mask is local.
static void geo_screen(QAP *q, const QAPAssignment &node, WarmStart *warm,
                       QAPAssignment *kid, int &kids, int &kept, double cutoff)
{
  bool row;
  int col;
  branch_last_line(row, col);
  if (row || !warm || !warm->dnn || warm->dnn_pool.empty() || kids < 5) return;
  const int n = node.n, m = n-node.nfix;
  const DNNWarm &start = *static_cast<DNNWarm *>(warm->dnn);
  const size_t dim = size_t(m)*m+1;
  if (col < 0 || col >= n || node.pinv[col] != NONE || start.m != m ||
      start.Y.size()!=dim*dim || start.Z.size()!=dim*dim || !std::isfinite(cutoff)) return;
  const clock_t t = clock();
  std::vector<int> rows, cols, idx(n,-1), component(n);
  double diameter=0;
  for (int i=0; i<n; ++i) {
    if (node.p[i]==NONE) { idx[i]=rows.size(); rows.push_back(i); }
    if (node.pinv[i]==NONE) cols.push_back(i);
    component[i]=i;
    for (int j=0; j<n; ++j) diameter=std::max(diameter,q->A->me[i][j]);
  }
  if (rows.size()!=size_t(m) || cols.size()!=size_t(m) || diameter<=0) return;
  // Retain the original components even when a bridge row is fixed.
  for (int i=0; i<n; ++i) for (int j=0; j<i; ++j)
    if (10*q->A->me[i][j]<=diameter && component[i]!=component[j]) {
      int a=component[i], b=component[j];
      std::replace(component.begin(),component.end(),std::max(a,b),std::min(a,b));
    }
  const int cj=std::find(cols.begin(),cols.end(),col)-cols.begin();
  std::vector<double> mass(n);
  double total=0;
  for (int i:rows) {
    const size_t k=1+idx[i]*m+cj;
    const double y=start.Y[k*dim+k];
    if (!std::isfinite(y)) return;
    mass[component[i]]+=std::max(0.,y);
    total+=std::max(0.,y);
  }
  if (!(total>0)) return;
  int home=std::max_element(mass.begin(),mass.end())-mass.begin();
  std::vector<unsigned char> mask(m*m), outside(kids);
  for (int i=0;i<m;++i) mask[i*m+cj]=1;
  int count=0;
  for (int k=0;k<kids;++k) {
    int i=kid[k].pinv[col];
    if (i<0 || i>=n || idx[i]<0) return;
    if (component[i]!=home) {
      outside[k]=1;
      ++count;
      mask[idx[i]*m+cj]=0;
    }
  }
  const bool try_it = mass[home]>=0.90*total && count>=4 && count<kids;
  int steps=0;
  double bound=0;
  bool hit=false;
  if (try_it) {
    DNNPool pool;
    if (!dnn_pool_decode(warm->dnn_pool,pool) || pool.side!=0 || pool.cuts.empty()) return;
    QAP reduced;
    reduceQAP(q,&reduced,node);
    DNNParams par;
    par.gamma=par.gamma1=1; par.cheb_degree=3; par.tight_lam=2; par.refresh=120;
    par.beta=0.21; par.beta_sched="w=0.36,wc=2.88"; par.cross=2;
    par.cross_first=0; par.warm_primal=1; par.hopeless_after=0;
    par.max_iter=200; par.lazycert=0; par.elim=mask.data();
    DNNCutParams cp;
    cp.side=0; cp.pool_in=&pool; cp.other_orig=&cols;
    int used=0;
    const auto r=dnn_pool_bound(reduced.A,reduced.B,reduced.C,reduced.shift,cutoff,
                                par,rows,n,cp,&start,nullptr,&used);
    steps=r.iterations;
    bound=r.lb;
    hit=used>0 && r.status!=DNN_ERROR && r.certificates>0 &&
        std::isfinite(bound) && std::isfinite(r.margin) && bound>cutoff;
  }
  fprintf(stderr,"geo depth %d col %d kids %d share %.10g outside %d attempted %d steps %d lb %.17g cutoff %.17g hit %d cpu %.6f rows",
          node.nfix,col,kids,mass[home]/total,count,int(try_it),steps,bound,cutoff,
          int(hit),double(clock()-t)/CLOCKS_PER_SEC);
  for (int k=0;k<kids;++k) if (outside[k]) fprintf(stderr," %d",int(kid[k].pinv[col]));
  fprintf(stderr,"\n");
  if (hit) {
    int w=0;
    for (int k=0;k<kids;++k) if (!outside[k]) {
      if (k!=w) kid[w]=kid[k];
      ++w;
    }
    kept-=kids-w;
    kids=w;
  }
}
