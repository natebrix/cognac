// Local snapshots for paired CP runs. Use only files created by this experiment.
#include "qap.h"
#include "assign.h"
#include "settings.h"
#include "dnn.h"
#include "dnncut.h"
#include "rcbound.h"
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <memory>
#include <sstream>
#include <string>
#include <vector>

static void require(bool ok, const char *what) {
  if (!ok) { fprintf(stderr, "%s\n", what); exit(2); }
}

struct Case {
  std::unique_ptr<QAP> q;
  int n;
  double cutoff;
  DNNParams p;
  DNNCutParams cp;
  std::vector<int> rows, cols;

  Case(const char *instance) : q(readQAPLIB(("qaplib/" + std::string(instance) + ".dat").data())) {
    require(q != nullptr, "cannot read instance");
    symmetrize_QAP(q.get());
    n = q->A->m;
    require(n == 50 || n == 60, "expected tai50b or tai60b");
    cutoff = n == 50 ? 458821517.05 : 608215054.05;
    p.max_iter = 300;
    p.hopeless_after = 0;
    p.gamma = p.gamma1 = 1;
    p.beta = .21;
    p.beta_sched = "w=0.36,wc=2.88";
    p.refresh = 120;
    p.cheb_degree = 3;
    p.tight_lam = 2;
    p.cross = 2;
    p.lazycert = 1;
    p.cp_lazycert = n == 50;
    cp.warm_primal = 1;
    cp.cp_iters = n == 50 ? 2400 : 1000;
    if (n == 50) {
      cp.cp_sweeps = 2;
      cp.cp_extrap = 100;
      cp.cp_wc_gap = 150000;
    }
    std::ifstream file("infra/phase1/recipes/" + std::string(instance) + ".regions");
    for (std::string line; getline(file, line); ) {
      std::istringstream in(line);
      std::vector<int> region;
      for (int i; in >> i; ) region.push_back(i);
      if (!region.empty()) cp.regions.push_back(region);
    }
    require(!cp.regions.empty(), "missing regions");
  }

  void reduce(QAPAssignment &node, QAP &r) {
    reduceQAP(q.get(), &r, node);
    rows.clear(); cols.clear();
    for (int i = 0; i < n; ++i) {
      if (node.p[i] == NONE) rows.push_back(i);
      if (node.pinv[i] == NONE) cols.push_back(i);
    }
    cp.other_orig = &cols;
  }

  void fix(QAPAssignment &node, const std::string &s) const {
    std::istringstream list(s);
    for (std::string token; getline(list, token, ','); ) {
      int i, j;
      require(sscanf(token.c_str(), "%d:%d", &i, &j) == 2 && i >= 0 && j >= 0 &&
              i < n && j < n && node.p[i] == NONE && node.pinv[j] == NONE, "invalid assignment");
      node.fix(i, j);
    }
  }
};
