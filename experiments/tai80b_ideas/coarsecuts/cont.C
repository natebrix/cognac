// Continue a saved root's cut phase, with or without larger-support cuts on the regional
// membership moments. Single node, no search, no pool export. Every "best" is a certified bound.
//
//   cont DAT ROOT.state CUTOFF REGIONS STEPS MODE [HYP_K [PRICE]]
//   (environment: CONT_SAVE_Y=file dumps the final Y; CONT_HYP_MAX=s keeps the hypermetric supports <= s)
//   (CONT_HYP_STARTS=N: the row search from N starts a region, default 40; CONT_SEP_EVERY=N: separate every N steps, default 100)
//
// MODE 0: the production phase continued (regional triangles, 1000 separated every 100 steps).
// MODE 1: the same plus hypermetric rows (b.z - k)(b.z - k - 1) >= 0, b in {-1,0,1}^m with
//         |support| >= 4, separated by local search on each region's moments every 100 steps
//         (at most HYP_K new rows a time, default 300). Valid for every 0/1 membership vector,
//         so no combinatorial minimum is needed.
// PRICE (optional file: t h K, then the cluster of each location, then the K x K matrix Delta): the
//         coarse QAP cut g(pi) = sum_ab B_ab Delta[c(a),c(b)] >= h priced into the objective at t:
//         A <- A - t Delta[cluster(i),cluster(j)] (still a Koopmans-Beckmann QAP), shift += t h.
//         The printed bounds are bounds on the ORIGINAL problem only if h <= min g.
// The rows go through CutProjector exactly as experiments/triangle_slack/regional_flow/pilot.C's.
#include "dnncut.C"
#include "settings.h"
#include "qap.h"
#include "assign.h"
#include "state.h"
#include <fstream>
#include <sstream>
#include <random>
#include <stdexcept>
#include <memory>

using std::vector;
static void check(bool ok, const char *why) { if (!ok) throw std::runtime_error(why); }

struct Hyper : CutProjector {
  int hyp_k = 0, hyp_added = 0, hyp_max = 1 << 30;   // hyp_max: largest support separated (CONT_HYP_MAX)
  int hyp_starts = 40;                               // descents a region (CONT_HYP_STARTS)
  double hyp_worst = 0;
  std::set<vector<int>> hkeys;
  std::mt19937 rng{12345};
  vector<int> hyp_rows;     // indices in cuts
  using CutProjector::CutProjector;

  // most negative q(b) = b'Cov b - f(1-f), f = frac(b.p), by greedy +-1 moves from a random sparse start
  void search(int s, int starts, vector<std::pair<double, vector<int>>> &found)
  {
    const size_t mm = (size_t)m * m;
    const double *p = &Pag[(size_t)s * m], *w = &Wag[s * mm];
    vector<double> C(mm);
    for (int i = 0; i < m; i++) {
      C[(size_t)i * m + i] = p[i] - p[i] * p[i];
      for (int j = i + 1; j < m; j++) C[(size_t)i * m + j] = C[(size_t)j * m + i] = w[(size_t)i * m + j] - p[i] * p[j];
    }
    vector<int> amb;
    for (int i = 0; i < m; i++) if (p[i] > 0.02 && p[i] < 0.98) amb.push_back(i);
    if ((int)amb.size() < 4) return;
    auto val = [](double bq, double sum) { const double f = sum - floor(sum); return bq - f * (1 - f); };
    vector<int> b(m);
    vector<double> Cb(m);
    for (int st = 0; st < starts; st++) {
      std::fill(b.begin(), b.end(), 0);
      const int sz = 3 + (int)(rng() % 4);
      for (int t = 0; t < sz; t++) b[amb[rng() % amb.size()]] = (rng() & 1) ? 1 : -1;
      double cur;
      for (;;) {
        double bq = 0, sum = 0;
        int nz = 0;
        for (int v : b) nz += v != 0;
        for (int i = 0; i < m; i++) {
          double v = 0;
          for (int j = 0; j < m; j++) if (b[j]) v += C[(size_t)i * m + j] * b[j];
          Cb[i] = v; bq += b[i] * v; sum += b[i] * p[i];
        }
        cur = val(bq, sum);
        double best = cur - 1e-12; int bi = -1, bd = 0;
        for (int i = 0; i < m; i++)
          for (int d = -1; d <= 1; d += 2) {
            if (abs(b[i] + d) > 1 || (!b[i] && nz >= hyp_max)) continue;
            const double q = val(bq + 2 * d * Cb[i] + C[(size_t)i * m + i], sum + d * p[i]);
            if (q < best) { best = q; bi = i; bd = d; }
          }
        if (bi < 0) break;
        b[bi] += bd;
      }
      int size = 0; for (int v : b) size += abs(v);
      if (size >= 4 && size <= hyp_max && cur < -2e-4) {
        vector<int> key = b; key.push_back(s);
        // sign symmetry: b and -b give different rows only through k; keep both
        found.push_back({cur, key});
      }
    }
  }

  void append(int s, const vector<int> &b)
  {
    const double *p = &Pag[(size_t)s * m];
    double sum = 0;
    for (int i = 0; i < m; i++) sum += b[i] * p[i];
    const int k = (int)floor(sum);
    CPCut row{s, (int)terms.size(), 0, -1, (double)k * (k + 1), 0, 0};
    const double sz = (double)rloc[s].size();
    for (int i = 0; i < m; i++) {
      if (!b[i]) continue;
      const double c = (2 * k + 1) * b[i] - b[i] * b[i];
      if (c != 0) { terms.push_back({i, -1, c}); row.g2 += sz * c * c; row.absrow += sz * fabs(c); }
      for (int j = i + 1; j < m; j++) {
        if (!b[j]) continue;
        const double c2 = -2.0 * b[i] * b[j];
        terms.push_back({i, j, c2}); row.g2 += 0.5 * sz * (sz - 1) * c2 * c2; row.absrow += sz * (sz - 1) * fabs(c2);
      }
    }
    row.t1 = (int)terms.size();
    if (!(row.g2 > 0)) { terms.resize(row.t0); return; }
    hyp_rows.push_back((int)cuts.size());
    cuts.push_back(row);
    nu.push_back(0);
    hyp_added++;
  }

  // The bound at each 100 steps as it is found: a tai80b run takes hours and may not reach its end.
  bool stop(int it, double best) override
  {
    const bool r = CutProjector::stop(it, best);
    if (it % 100 == 0) { printf("check %d best %.1f\n", it, best); fflush(stdout); }
    return r;
  }

  void project(const double *X, double *Y, double beta, const unsigned char *elim, int it) override
  {
    CutProjector::project(X, Y, beta, elim, it);
    if (hyp_k > 0 && sep_every > 0 && it % sep_every == 0) {
      vector<std::pair<double, vector<int>>> found;
      for (int s = 0; s < R; s++) search(s, hyp_starts, found);
      std::sort(found.begin(), found.end());
      int added = 0;
      hyp_worst = found.empty() ? 0 : found[0].first;
      for (auto &f : found) {
        if (added >= hyp_k) break;
        if (!hkeys.insert(f.second).second) continue;
        vector<int> b(f.second.begin(), f.second.end() - 1);
        append(f.second.back(), b);
        added++;
      }
      int act = 0;
      for (int t : hyp_rows) act += nu[t] > 0;
      printf("hyper it %d found %zu worst %.5f added %d total %d active %d\n", it, found.size(), hyp_worst, added, hyp_added, act);
    }
  }
};

int main(int argc, char **argv)
{
  try {
    settings_load(); dnn_set_blas_threads(1);
    setvbuf(stdout, nullptr, _IOLBF, 0);
    check(argc >= 7, "usage: cont DAT ROOT.state CUTOFF REGIONS STEPS MODE [HYP_K]");
    QAP *q = readQAPLIB(argv[1]);
    check(q && symmetrize_QAP(q), "input");
    const int n = q->A->m;
    double cutoff = atof(argv[3]);
    if (argc > 8) {
      std::ifstream pf(argv[8]);
      double t, h; int K;
      check(bool(pf >> t >> h >> K) && K >= 2 && K <= n, "price file");
      vector<int> lab(n);
      for (int &v : lab) check(bool(pf >> v) && v >= 0 && v < K, "price labels");
      vector<double> D((size_t)K * K);
      for (double &v : D) check(bool(pf >> v), "price Delta");
      // algebra on random permutations before the change: g(pi) computed directly
      std::mt19937 rng(7);
      vector<int> p(n);
      for (int i = 0; i < n; i++) p[i] = i;
      vector<double> orig(20), gval(20);
      vector<vector<int>> perms;
      for (int tst = 0; tst < 20; tst++) {
        std::shuffle(p.begin(), p.end(), rng); perms.push_back(p);
        double f0 = 0, g = 0;
        for (int i = 0; i < n; i++) for (int j = 0; j < n; j++) if (i != j) {
          f0 += q->A->me[i][j] * q->B->me[p[i]][p[j]];
          g += D[(size_t)lab[i] * K + lab[j]] * q->B->me[p[i]][p[j]];
        }
        orig[tst] = f0; gval[tst] = g;
        check(g >= h, "h is above g at a random permutation");
      }
      for (int i = 0; i < n; i++) for (int j = 0; j < n; j++) if (i != j) q->A->me[i][j] -= t * D[(size_t)lab[i] * K + lab[j]];
      q->shift += t * h;
      for (int tst = 0; tst < 20; tst++) {
        double f1 = q->shift;
        for (int i = 0; i < n; i++) for (int j = 0; j < n; j++) f1 += q->A->me[i][j] * q->B->me[perms[tst][i]][perms[tst][j]];
        check(fabs(f1 - (orig[tst] + t * (h - gval[tst]))) < 1e-6 * fabs(orig[tst]) && f1 <= orig[tst] + 1e-6 * fabs(orig[tst]), "priced objective");
      }
      printf("priced: t %g h %.1f K %d (bounds below are for the original problem if h <= min g)\n", t, h, K);
    }
    const int steps = atoi(argv[5]), mode = atoi(argv[6]);
    // the root's pool and state (as experiments/triangle_slack/tai80b/grouped/group_probe.C)
    std::string state = argv[2], s;
    std::ifstream f(state);
    while (std::getline(f, s) && s.rfind("warm_starts ", 0) != 0) {}
    check(s == "warm_starts 1" && std::getline(f, s), "Expected one shared parent");
    std::istringstream line(s);
    std::string tag, cutstr, token;
    int m, fixed, ext;
    check((line >> tag >> m) && tag == "warm" && m == n, "Expected the root");
    for (int i = 0; i < n; i++) check((line >> fixed) && fixed == -1, "Expected no fixes");
    double x;
    for (int i = 0; i < n * n; i++) line >> x;
    check((line >> ext >> cutstr >> token) && token[0] == '@', "Expected an external token");
    DNNPool pool;
    check(dnn_pool_decode(cutstr, pool) && pool.side == 0 && !pool.cuts.empty(), "Expected a row cut pool");
    std::string path = token.substr(1);
    if (path[0] != '/') path = state.substr(0, state.find_last_of('/') + 1) + path;
    std::ifstream payload(path);
    check(bool(std::getline(payload, token)), "Missing DNN token");
    std::unique_ptr<DNNWarm> pw(static_cast<DNNWarm *>(dnn_state_decode(token)));
    const size_t dim = (size_t)n * n + 1;
    check(pw && pw->m == n && pw->Y.size() == dim * dim && pw->Z.size() == dim * dim, "Bad root state");

    DNNCutParams cp;
    std::ifstream rf(argv[4]);
    while (std::getline(rf, s)) {
      if (s.empty() || s[0] == '#') continue;
      std::istringstream in(s);
      vector<int> v;
      for (int i; in >> i;) v.push_back(i);
      if (!v.empty()) cp.regions.push_back(v);
    }
    vector<int> all(n);
    for (int i = 0; i < n; i++) all[i] = i;
    cp.side = 0; cp.other_orig = &all;
    auto regions = cut_regions(cp, all, n, n);
    vector<Cut> cuts;
    int dropped = 0;
    const int kept = remap_pool(pool, all, n, cp, regions, cuts, dropped);
    printf("root pool: %d cuts kept, %d dropped, %zu regions\n", kept, dropped, regions.size());

    DNNParams par;
    par.gamma = par.gamma1 = 1; par.cheb_degree = 3; par.tight_lam = 2; par.beta = .21; par.refresh = 120;
    par.beta_sched = "w=0.36,wc=2.88"; par.cross = 2;
    par.hopeless_after = 0; par.stall_window = 0; par.tol = 0;
    par.inner_lap = DNN_LAP_EXACT; par.lazycert = par.cp_lazycert = 0;

    Hyper pj(n, regions, cuts, 0);
    pj.init_scale = cp_lifted_scale(q->A, q->B, q->C, n);
    pj.init_mu.assign(pj.cuts.size(), 0.0);
    for (size_t t = 0; t < pj.cuts.size(); t++) pj.init_mu[t] = std::max(0.0, pj.pool[pj.cuts[t].src].mu);
    pj.sep_every = 100; pj.sep_k = 1000;
    pj.hyp_k = mode == 1 ? (argc > 7 ? atoi(argv[7]) : 300) : 0;
    if (const char *hm = getenv("CONT_HYP_MAX")) pj.hyp_max = atoi(hm);
    if (const char *hs = getenv("CONT_HYP_STARTS")) pj.hyp_starts = atoi(hs);
    if (const char *se = getenv("CONT_SEP_EVERY")) pj.sep_every = atoi(se);
    pj.trace_hist = true; pj.stall_first = -HUGE_VAL;
    par.ycuts = &pj; par.max_iter = steps; par.cut_round = 1; par.warm_primal = 1;
    DNNWarm save;
    auto res = dnn_bound(q->A, q->B, q->C, q->shift, cutoff, par, pw.get(), &save);
    check(res.status != DNN_ERROR && std::isfinite(res.lb), "CP certificate");
    int act = 0, hact = 0;
    for (double v : pj.nu) act += v > 0;
    for (int t : pj.hyp_rows) hact += pj.nu[t] > 0;
    printf("mode %d steps %d best %.4f primal %.1f status %s cpu %.1f  rows %zu active %d  hyper rows %d active %d\n", mode, res.iterations,
           res.lb, res.primal, dnn_status_name(res.status), res.cpu, pj.cuts.size(), act, pj.hyp_added, hact);
    if (const char *out = getenv("CONT_SAVE_Y")) {     // the final Y (raw doubles, n1 x n1) for analyze.py
      FILE *fo = fopen(out, "wb");
      check(fo && fwrite(save.Y.data(), sizeof(double), save.Y.size(), fo) == save.Y.size(), "save Y");
      fclose(fo);
    }
    {   // every row of the pool at permutation lifts, through the projector's own moments (nu = 0: no correction)
      const int n1 = n * n + 1;
      vector<double> Xp((size_t)n1 * n1), Yp((size_t)n1 * n1);
      vector<double> keep = pj.nu;
      std::fill(pj.nu.begin(), pj.nu.end(), 0.0);
      std::mt19937 rng(7);
      vector<int> perm(n);
      double worst = -HUGE_VAL, worst_h = -HUGE_VAL, tight = 0;
      const int tests = 25;
      for (int tst = 0; tst < tests; tst++) {
        for (int i = 0; i < n; i++) perm[i] = i;
        std::shuffle(perm.begin(), perm.end(), rng);
        vector<double> v(n1, 0.0); v[0] = 1;
        for (int i = 0; i < n; i++) v[1 + (size_t)i * n + perm[i]] = 1;
        for (int r = 0; r < n1; r++) for (int c = 0; c < n1; c++) Xp[(size_t)r * n1 + c] = v[r] * v[c];
        pj.run(Xp.data(), Yp.data(), nullptr, 0, true);
        for (int sreg = 0; sreg < pj.R; sreg++) {      // the moments are those of a 0/1 membership vector
          double sum = 0;
          for (int i = 0; i < n; i++) sum += pj.Pag[(size_t)sreg * n + i];
          check(fabs(sum - (double)pj.rloc[sreg].size()) < 1e-9, "moments of a permutation lift");
        }
        vector<char> is_h(pj.cuts.size(), 0);
        for (int t : pj.hyp_rows) is_h[t] = 1;
        for (size_t t = 0; t < pj.cuts.size(); t++) {
          const double val = pj.value(pj.cuts[t]);
          worst = std::max(worst, val);
          if (is_h[t]) { worst_h = std::max(worst_h, val); tight += val > -1e-9; }
        }
      }
      pj.nu = keep;
      printf("validity at %d random permutations: largest <G,y> - h over all %zu rows %.3g, over the %zu hypermetric rows %.3g "
             "(positive = an invalid row); hypermetric rows tight per permutation %.1f\n", tests, pj.cuts.size(), worst,
             pj.hyp_rows.size(), worst_h, tight / tests);
      check(worst < 1e-9, "a row is violated by a permutation: the bound is NOT certified");
    }
    if (!pj.hyp_rows.empty()) {     // which supports carry the multipliers
      std::map<int, std::pair<int, int>> by;      // support size -> rows, active rows
      for (int t : pj.hyp_rows) {
        int sz = 0;
        for (int q2 = pj.cuts[t].t0; q2 < pj.cuts[t].t1; q2++) sz += pj.terms[q2].j >= 0;
        const int supp = (int)lround((1 + sqrt(1.0 + 8.0 * sz)) / 2);     // sz = supp (supp - 1) / 2 pair terms
        by[supp].first++; by[supp].second += pj.nu[t] > 0;
      }
      printf("hypermetric rows by support (rows/active):");
      for (auto &kv : by) printf(" %d:%d/%d", kv.first, kv.second.first, kv.second.second);
      puts("");
    }
    printf("checks");
    for (auto [it, b] : pj.best_hist) if (it % 100 == 0) printf(" %d=%.1f", it, b);
    puts("");
    delete q;
  } catch (const std::exception &e) { fprintf(stderr, "%s\n", e.what()); return 1; }
}
