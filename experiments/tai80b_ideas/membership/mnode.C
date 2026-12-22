// Mask-node bound server for the membership-tree study (experiments/tai80b_ideas/membership).
// A node is an allowed-assignment mask over the original n x n cells (rows = first matrix,
// columns = second). Lines forced by the mask are fixed and reduced away (reduceQAP and
// dnn_warm_child, as a single-assignment child in bnb.C); the rest of the mask goes to the DNN
// bound as DNNParams::elim. Each node runs the solver's sequence: a first solve with the
// parent's cut pool frozen (dnn_pool_bound), then one CP-ADMM cut phase (dnn_cut_cp), both
// warm from the parent's Y, Z and pool. Only the certified values are reported as bounds.
//
// stdin, one command per line (ids are caller-chosen integers):
//   root ID FIRST CP                cold root: FIRST first-solve iterations, CP cut-phase iterations
//   node ID PARENT FIRST CP KEEP MASK   MASK: n*n characters, row-major, '1' = allowed. KEEP 0: no state kept
//   drop ID
//   save ID PATH / load ID PATH     a node's state (fixes, Y, Z, pool)
//   loadstate ID FILE [LB]          a parent saved by bnbdrv -d 0 -o FILE (QAP_DNN_WARM_DIR set); LB its bound
// stdout, per root/node:
//   res ID m first_lb first_iters cut_lb cut_iters status cpu kept_cuts retried
//   (retried: 1 the first solve was repeated without the pool, 2 cold, 3 both; as bnb.C's dnn.retry)
//   rows r...   cols c...   x m*m values (diagonal of the final Y, the marginals; diagnostic only)
#include "qap.h"
#include "assign.h"
#include "dnn.h"
#include "dnncut.h"
#include "state.h"
#include <algorithm>
#include <cmath>
#include <ctime>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <memory>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

using namespace std;

static void check(bool ok, const char *why) { if (!ok) throw runtime_error(why); }

struct MaskNode {
  vector<int> p;            // p[row] = column, or -1 (original indices)
  vector<int> rows, cols;   // free originals, increasing
  DNNWarm warm;
  DNNPool pool;
  double lb = -HUGE_VAL;    // best certified bound on the path to this node
};

struct Server {
  QAP *q;
  int n;
  double cutoff;
  vector<vector<int>> regions;
  map<int, MaskNode> store;

  static void solver(DNNParams &par) {
    // the small study's settings (grouped/small.zip, NN.par)
    par.gamma = par.gamma1 = 1;
    par.cheb_degree = 3; par.tight_lam = 2; par.refresh = 120; par.beta = 0.21;
    par.beta_sched = "w=0.36,wc=2.88"; par.cross = 2; par.cross_first = 0;
    par.lazycert = 1; par.cp_lazycert = 0;
    par.hopeless_after = 0; par.hopeless_gap_ratio = 0;
  }

  void cutpar(DNNCutParams &cp, int iters) const {
    cp.regions = regions; cp.side = 0;
    cp.warm_primal = 1; cp.rounds = 12; cp.iters = 200; cp.freeze_iters = 0;
    cp.cp_every = 100; cp.cp_k = 1000; cp.cp_iters = iters; cp.stall_rounds = 0;
    cp.kcuts = 1000;
  }

  // the bound of one node from a start state; st: the start on entry, the final state on exit
  void bound(int id, MaskNode &nd, QAP *qr, const vector<unsigned char> *elim, bool have_start,
             int first, int cpit, bool keep) {
    const int m = nd.rows.size();
    DNNParams par;
    solver(par);
    par.max_iter = first;
    par.elim = elim ? elim->data() : nullptr;
    DNNPool pool_in = nd.pool, pool_mid, pool_out;
    bool have_pool = have_start && !pool_in.cuts.empty();
    DNNWarm start = move(nd.warm), save;
    DNNResult r;
    int kept = 0, dropped = 0;
    const clock_t t0 = clock();
    if (have_start) par.warm_primal = 1;
    if (have_pool) {
      DNNCutParams pc;
      pc.side = 0; pc.pool_in = &pool_in; pc.pool_out = &pool_mid; pc.other_orig = &nd.cols;
      r = dnn_pool_bound(qr->A, qr->B, qr->C, qr->shift, cutoff, par, nd.rows, n, pc, &start, &save, &kept, &dropped);
      if (kept == 0) have_pool = false;
    } else
      r = dnn_bound(qr->A, qr->B, qr->C, qr->shift, cutoff, par, have_start ? &start : nullptr, &save);
    // bnb.C's dnn.retry: a warm first solve that ends far below the inherited bound (the frozen
    // pool or the parent's state does not fit the child) is repeated without the pool, then cold
    int retried = 0;
    const double floor_lb = nd.lb - 0.01 * fabs(cutoff);
    if (have_pool && r.status != DNN_FATHOMED && !(r.lb >= floor_lb)) {
      const DNNResult failed = r;
      r = dnn_bound(qr->A, qr->B, qr->C, qr->shift, cutoff, par, &start, &save);
      r.iterations += failed.iterations;
      have_pool = false; kept = 0; retried |= 1;
    }
    if (have_start && r.status != DNN_FATHOMED && !(r.lb >= floor_lb)) {
      const DNNResult failed = r;
      par.warm_primal = 0;
      r = dnn_bound(qr->A, qr->B, qr->C, qr->shift, cutoff, par, nullptr, &save);
      r.iterations += failed.iterations;
      have_pool = false; kept = 0; retried |= 2;
    }
    check(r.status != DNN_ERROR, "first solve failed");
    double first_lb = r.lb, cut_lb = -HUGE_VAL;
    int cut_it = 0, status = r.status;
    if (r.status != DNN_FATHOMED && cpit > 0 && save.m == m) {
      par.warm_primal = 0;
      DNNCutParams cp;
      cutpar(cp, cpit);
      cp.pool_in = have_pool ? &pool_in : nullptr;
      cp.pool_out = &pool_out; cp.other_orig = &nd.cols;
      DNNCutResult cr = dnn_cut_cp(qr->A, qr->B, qr->C, qr->shift, cutoff, par, nd.rows, n, cp, &save, r.lb, r.primal);
      cut_lb = cr.best_lb; cut_it = cr.iterations; status = cr.status;
    }
    const double cpu = double(clock() - t0) / CLOCKS_PER_SEC;
    cout << "res " << id << " " << m << " " << first_lb << " " << r.iterations << " " << cut_lb << " " << cut_it
         << " " << dnn_status_name(status) << " " << cpu << " " << kept << " " << retried << "\n";
    cout << "rows"; for (int i : nd.rows) cout << " " << i; cout << "\n";
    cout << "cols"; for (int j : nd.cols) cout << " " << j; cout << "\n";
    cout << "x" << setprecision(5);
    const size_t dim = size_t(m) * m + 1;
    if (save.m == m && save.Y.size() == dim * dim)
      for (int c = 0; c < m * m; c++) cout << " " << save.Y[(1 + c) * (dim + 1)];
    cout << setprecision(17) << endl;
    if (keep) {
      nd.lb = max(nd.lb, max(first_lb, cut_lb));
      nd.warm = move(save);
      nd.pool = !pool_out.cuts.empty() ? pool_out : pool_mid;
      store[id] = move(nd);
    }
  }

  void root(int id, int first, int cpit) {
    MaskNode nd;
    nd.p.assign(n, -1);
    for (int i = 0; i < n; i++) { nd.rows.push_back(i); nd.cols.push_back(i); }
    bound(id, nd, q, nullptr, false, first, cpit, true);
  }

  void node(int id, int parent, int first, int cpit, bool keep, const string &mask) {
    auto it = store.find(parent);
    check(it != store.end(), "unknown parent");
    check((int)mask.size() == n * n, "mask length");
    MaskNode nd;
    nd.p = it->second.p; nd.rows = it->second.rows; nd.cols = it->second.cols;
    nd.pool = it->second.pool; nd.lb = it->second.lb;
    DNNWarm cur = it->second.warm;   // a copy: the parent stays for its other children
    // fix the lines the mask forces, one at a time, contracting the start state as bnb.C does
    for (;;) {
      const int m = nd.rows.size();
      int fi = -1, fj = -1;
      for (int a = 0; a < m && fi < 0; a++) {
        int cnt = 0, last = -1;
        for (int b = 0; b < m; b++) if (mask[nd.rows[a] * n + nd.cols[b]] == '1') { cnt++; last = b; }
        check(cnt > 0, "a row has no allowed column");
        if (cnt == 1) { fi = a; fj = last; }
      }
      for (int b = 0; b < m && fi < 0; b++) {
        int cnt = 0, last = -1;
        for (int a = 0; a < m; a++) if (mask[nd.rows[a] * n + nd.cols[b]] == '1') { cnt++; last = a; }
        check(cnt > 0, "a column has no allowed row");
        if (cnt == 1) { fi = last; fj = b; }
      }
      if (fi < 0) break;
      check(m > 2, "the mask leaves fewer than two free lines: enumerate instead");
      DNNWarm child;
      check(dnn_warm_child(cur, fi, fj, child, 2), "cannot contract the state");
      cur = move(child);
      nd.p[nd.rows[fi]] = nd.cols[fj];
      nd.rows.erase(nd.rows.begin() + fi);
      nd.cols.erase(nd.cols.begin() + fj);
    }
    const int m = nd.rows.size();
    QAP reduced;
    QAP *qr = q;
    if (m != n) {
      QAPAssignment a(n);
      for (int i = 0; i < n; i++) if (nd.p[i] >= 0) a.fix(i, nd.p[i]);
      reduceQAP(q, &reduced, a);
      qr = &reduced;
    }
    vector<unsigned char> elim(m * m);
    bool any = false;
    for (int a = 0; a < m; a++)
      for (int b = 0; b < m; b++)
        any |= (elim[a * m + b] = mask[nd.rows[a] * n + nd.cols[b]] != '1');
    nd.warm = move(cur);
    bound(id, nd, qr, any ? &elim : nullptr, true, first, cpit, keep);
  }

  void save(int id, const string &path) {
    auto it = store.find(id);
    check(it != store.end(), "unknown node");
    const MaskNode &nd = it->second;
    check(dnn_warm_write_bin((path + ".warm").c_str(), nd.warm, 64), "cannot write the state");
    ofstream f(path);
    for (int i = 0; i < n; i++) f << nd.p[i] << " ";
    f << "\n" << dnn_pool_encode(nd.pool) << "\n";
    cout << "saved " << id << endl;
  }

  void load(int id, const string &path) {
    MaskNode nd;
    nd.p.resize(n);
    ifstream f(path);
    check(bool(f), "cannot read the node file");
    vector<char> used(n);
    for (int i = 0; i < n; i++) {
      f >> nd.p[i];
      if (nd.p[i] < 0) nd.rows.push_back(i); else used[nd.p[i]] = 1;
    }
    for (int j = 0; j < n; j++) if (!used[j]) nd.cols.push_back(j);
    string tok;
    f >> tok;
    check(tok == "-" || dnn_pool_decode(tok, nd.pool), "bad pool");
    check(dnn_warm_read_bin((path + ".warm").c_str(), nd.warm) && nd.warm.m == (int)nd.rows.size(), "bad state");
    store[id] = move(nd);
    cout << "loaded " << id << endl;
  }

  // a parent written by bnbdrv -d 0 -o FILE with QAP_DNN_WARM_DIR set (the shared warm start of
  // its children: fixes, the external Y/Z token, the cut pool), read as grouped/group_probe.C does
  void loadstate(int id, const string &state, double lb) {
    ifstream f(state);
    string s;
    while (getline(f, s) && s.rfind("warm_starts ", 0) != 0) {}
    check(s == "warm_starts 1" && getline(f, s), "expected one shared parent");
    istringstream line(s);
    int m, fixed, ext;
    string tag, cuts, token;
    check((line >> tag >> m) && tag == "warm" && m > 0 && m <= n, "bad warm start");
    MaskNode nd;
    nd.p.assign(n, -1);
    vector<char> used(n);
    for (int i = 0; i < n; i++) {
      check((line >> fixed) && fixed >= -1 && fixed < n, "invalid fix");
      nd.p[i] = fixed;
      if (fixed < 0) nd.rows.push_back(i); else used[fixed] = 1;
    }
    for (int j = 0; j < n; j++) if (!used[j]) nd.cols.push_back(j);
    check((int)nd.rows.size() == m && (int)nd.cols.size() == m, "inconsistent fixes");
    double x;
    for (int i = 0; i < m * m; i++) line >> x;
    check((line >> ext >> cuts >> token) && token[0] == '@', "expected an external token");
    check(cuts == "-" || (dnn_pool_decode(cuts, nd.pool) && nd.pool.side == 0), "expected a row cut pool");
    string path = token.substr(1);
    if (path[0] != '/') path = state.substr(0, state.find_last_of('/') + 1) + path;
    ifstream payload(path);
    check(bool(getline(payload, token)), "missing DNN token");
    unique_ptr<DNNWarm> pw(static_cast<DNNWarm *>(dnn_state_decode(token)));
    const size_t dim = size_t(m) * m + 1;
    check(pw && pw->m == m && pw->Y.size() == dim * dim && pw->Z.size() == dim * dim, "bad parent dimensions");
    nd.warm = move(*pw);
    nd.lb = lb;
    store[id] = move(nd);
    cout << "loaded " << id << endl;
  }
};

int main(int argc, char **argv)
{
  try {
    check(argc == 4, "usage: mnode problem.dat cutoff regions.txt");
    dnn_set_blas_threads(1);
    unique_ptr<QAP> q(readQAPLIB(argv[1]));
    check(q != nullptr, "problem missing");
    symmetrize_QAP(q.get());
    Server s;
    s.q = q.get(); s.n = q->A->m; s.cutoff = stod(argv[2]);
    {
      ifstream f(argv[3]);
      check(bool(f), "regions missing");
      string line;
      while (getline(f, line)) {
        istringstream ls(line);
        vector<int> r; int x;
        while (ls >> x) r.push_back(x);
        if (!r.empty()) s.regions.push_back(r);
      }
      check(!s.regions.empty(), "no regions");
    }
    cout << setprecision(17);
    string line;
    while (getline(cin, line)) {
      istringstream ls(line);
      string cmd; int id;
      if (!(ls >> cmd >> id)) continue;
      try {
        if (cmd == "root") { int f, c; check(bool(ls >> f >> c), "root ID FIRST CP"); s.root(id, f, c); }
        else if (cmd == "node") {
          int par, f, c, keep; string mask;
          check(bool(ls >> par >> f >> c >> keep >> mask), "node ID PARENT FIRST CP KEEP MASK");
          s.node(id, par, f, c, keep != 0, mask);
        }
        else if (cmd == "drop") { s.store.erase(id); cout << "dropped " << id << endl; }
        else if (cmd == "save") { string p; ls >> p; s.save(id, p); }
        else if (cmd == "load") { string p; ls >> p; s.load(id, p); }
        else if (cmd == "loadstate") { string p; double lb = -HUGE_VAL; ls >> p >> lb; s.loadstate(id, p, lb); }
        else check(false, "unknown command");
      } catch (const exception &e) {
        cout << "error " << id << " " << e.what() << endl;
      }
    }
  } catch (const exception &e) {
    cerr << e.what() << endl;
    return 1;
  }
}
