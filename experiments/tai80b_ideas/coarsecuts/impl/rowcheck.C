// Checks of the unified row (dnncut.C, struct Cut) on a real pool, with the patched solver's own code:
//
//   rowcheck DAT ROOT.state REGIONS STEPS K S [CHILDREN]
//
// continues the saved root's cut phase for STEPS steps with cut.hyper = K:S (as cont.C, but the
// separator is CutProjector's own), then, on every row of the final pool:
//  1. lift: at 25 random permutations, <G,y> - h through the projector's moments is <= 0, and equals
//     -(b.z - k)(b.z - k - 1)/2 computed from the permutation directly (z_i = 1 iff the element at
//     member i is in the region). So the terms cp_cut_terms writes are the row the comment states.
//  2. token: export_pool -> dnn_pool_encode -> dnn_pool_decode -> remap_pool at the root gives the
//     same rows back (region, k, members, signs).
//  3. child rule: for CHILDREN random fixings a0 -> i0 (default 12), each row remapped alone with
//     DNNCutParams::other_at; at 5 random completions of the child, the child's row value at the
//     child's permutation equals the parent's row value at the extended permutation, exactly
//     (integers). A kept row with a different value fails the run. Dropped rows are counted by
//     cause: the region emptied or filled, fewer than 3 members left, or a trivial k; for the last
//     the reduced row is recomputed here and must be trivial (k' >= |P'| - 1 or k' <= -|N'|).
// Build: make -C PRIVATE_LATEST -f .../impl/rowcheck.mk rowcheck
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

// -(s - k)(s - k - 1)/2 with s = sum of sgn over the members whose element is in the region:
// at[i] = the region-side element at other-side local index i, in_region[a] over local region-side indices
static long row_value(const Cut &c, const vector<char> &in_region, const vector<int> &at)
{
  long s = 0;
  for (size_t x = 0; x < c.mem.size(); x++) s += in_region[at[c.mem[x]]] ? c.sgn[x] : 0;
  return -(s - c.k) * (s - c.k - 1) / 2;
}

int main(int argc, char **argv)
{
  try {
    settings_load(); dnn_set_blas_threads(1);
    setvbuf(stdout, nullptr, _IOLBF, 0);
    check(argc >= 7, "usage: rowcheck DAT ROOT.state REGIONS STEPS K S [CHILDREN]");
    QAP *q = readQAPLIB(argv[1]);
    check(q && symmetrize_QAP(q), "input");
    const int n = q->A->m;
    const int steps = atoi(argv[4]), nchildren = argc > 7 ? atoi(argv[7]) : 12;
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
    std::ifstream rf(argv[3]);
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
    remap_pool(pool, all, n, cp, regions, cuts, dropped);

    DNNParams par;
    par.gamma = par.gamma1 = 1; par.cheb_degree = 3; par.tight_lam = 2; par.beta = .21; par.refresh = 120;
    par.beta_sched = "w=0.36,wc=2.88"; par.cross = 2;
    par.hopeless_after = 0; par.stall_window = 0; par.tol = 0;
    par.inner_lap = DNN_LAP_EXACT; par.lazycert = par.cp_lazycert = 0;
    CutProjector pj(n, regions, cuts, 0);
    pj.init_scale = cp_lifted_scale(q->A, q->B, q->C, n);
    pj.init_mu.assign(pj.cuts.size(), 0.0);
    for (size_t t = 0; t < pj.cuts.size(); t++) pj.init_mu[t] = std::max(0.0, pj.pool[pj.cuts[t].src].mu);
    pj.sep_every = 100; pj.sep_k = 1000;
    pj.hyp_k = atoi(argv[5]); pj.hyp_max = atoi(argv[6]);
    pj.stall_first = -HUGE_VAL;
    par.ycuts = &pj; par.max_iter = steps; par.cut_round = 1; par.warm_primal = 1;
    DNNWarm save;
    auto res = dnn_bound(q->A, q->B, q->C, q->shift, 1e300, par, pw.get(), &save);
    check(res.status != DNN_ERROR && std::isfinite(res.lb), "CP certificate");
    std::map<int, int> by;
    for (const CPCut &c : pj.cuts) by[(int)pj.pool[c.src].mem.size()]++;
    printf("steps %d best %.4f rows %zu, by members:", res.iterations, res.lb, pj.cuts.size());
    for (auto &kv : by) printf(" %d:%d", kv.first, kv.second);
    puts("");

    // 1. lifts
    std::mt19937 rng(7);
    vector<vector<char>> in_reg(pj.R, vector<char>(n, 0));
    for (int sr = 0; sr < pj.R; sr++) for (int a : pj.rloc[sr]) in_reg[sr][a] = 1;
    {
      const int n1 = n * n + 1;
      vector<double> Xp((size_t)n1 * n1), Yp((size_t)n1 * n1);
      vector<double> keep = pj.nu;
      std::fill(pj.nu.begin(), pj.nu.end(), 0.0);
      vector<int> perm(n), inv(n);
      double worst = -HUGE_VAL, err = 0;
      long tight = 0;
      for (int tst = 0; tst < 25; tst++) {
        for (int i = 0; i < n; i++) perm[i] = i;
        std::shuffle(perm.begin(), perm.end(), rng);
        for (int a = 0; a < n; a++) inv[perm[a]] = a;      // inv[i] = the region-side element at i
        vector<double> v(n1, 0.0); v[0] = 1;
        for (int a = 0; a < n; a++) v[1 + (size_t)a * n + perm[a]] = 1;
        for (int r = 0; r < n1; r++) for (int c = 0; c < n1; c++) Xp[(size_t)r * n1 + c] = v[r] * v[c];
        pj.run(Xp.data(), Yp.data(), nullptr, 0, true);
        for (const CPCut &c : pj.cuts) {
          const double val = pj.value(c);
          const long direct = row_value(pj.pool[c.src], in_reg[c.s], inv);
          worst = std::max(worst, val); err = std::max(err, fabs(val - (double)direct)); tight += direct == 0;
        }
      }
      pj.nu = keep;
      printf("1. lifts: 25 permutations x %zu rows: largest <G,y> - h %.3g, largest |<G,y> - h + (b.z-k)(b.z-k-1)/2| %.3g, "
             "tight %.1f rows per permutation\n", pj.cuts.size(), worst, err, tight / 25.0);
      check(worst < 1e-9 && err < 1e-9, "a row is not the stated row, or is violated by a permutation");
    }

    // 2. token round trip (every row at mu = 1)
    vector<Cut> rows;
    for (const CPCut &c : pj.cuts) { rows.push_back(pj.pool[c.src]); rows.back().mu = 1; }
    DNNPool ex, back;
    export_pool(rows, regions, all, all, 0, ex);
    check(dnn_pool_decode(dnn_pool_encode(ex), back) && back.cuts.size() == rows.size(), "token");
    {
      auto regions2 = cut_regions(cp, all, n, n);
      vector<Cut> again;
      int d2 = 0;
      check(remap_pool(back, all, n, cp, regions2, again, d2) == (int)rows.size() && d2 == 0, "round trip dropped rows");
      for (size_t t = 0; t < rows.size(); t++)
        check(regions2[again[t].s].loc == regions[rows[t].s].loc && again[t].k == rows[t].k && again[t].mem == rows[t].mem &&
              again[t].sgn == rows[t].sgn, "round trip changed a row");
      int tri = 0;
      for (auto &c : back.cuts) tri += c.type <= 3;
      printf("2. token: %zu rows exported, encoded, decoded and remapped at the root: identical (%d as triangle types 0-3, %zu as type %d)\n",
             rows.size(), tri, rows.size() - tri, (int)DNN_POOL_ROW);
    }

    // 3. the child rule, one row at a time
    long kept = 0, kept_by[32] = {0}, total_by[32] = {0}, drop_region = 0, drop_small = 0, drop_trivial = 0, compared = 0, in_moved = 0;
    for (int ch = 0; ch < nchildren; ch++) {
      const int a0 = (int)(rng() % n), i0 = (int)(rng() % n);
      vector<int> free_orig, other_orig, at(n, -1);
      for (int t = 0; t < n; t++) { if (t != a0) free_orig.push_back(t); if (t != i0) other_orig.push_back(t); }
      at[i0] = a0;
      DNNCutParams cc = cp;
      cc.other_orig = &other_orig; cc.other_at = &at;
      const auto cregions0 = cut_regions(cc, free_orig, n, n - 1);
      // completions: permutations of the child (local a -> local i) and their extensions
      vector<vector<int>> cinv, pinv;      // region-side element at each other-side index: child local, parent original
      for (int tst = 0; tst < 5; tst++) {
        vector<int> perm(n - 1);
        for (int t = 0; t < n - 1; t++) perm[t] = t;
        std::shuffle(perm.begin(), perm.end(), rng);
        vector<int> ci(n - 1), pi(n);
        for (int a = 0; a < n - 1; a++) { ci[perm[a]] = a; pi[other_orig[perm[a]]] = free_orig[a]; }
        pi[i0] = a0;
        cinv.push_back(ci); pinv.push_back(pi);
      }
      DNNPool one;
      one.side = ex.side; one.regions = ex.regions; one.cuts.resize(1);
      for (size_t t = 0; t < rows.size(); t++) {
        one.cuts[0] = ex.cuts[t];
        auto cregions = cregions0;
        vector<Cut> out;
        int d = 0;
        const int nm = (int)rows[t].mem.size();
        total_by[nm]++;
        const bool has = std::find(rows[t].mem.begin(), rows[t].mem.end(), i0) != rows[t].mem.end();
        if (remap_pool(one, free_orig, n, cc, cregions, out, d) == 1) {
          kept++; kept_by[nm]++;
          in_moved += has && out[0].mem.size() + 1 == rows[t].mem.size();
          vector<char> inr(n - 1, 0);
          for (int a : cregions[out[0].s].loc) inr[a] = 1;
          for (int tst = 0; tst < 5; tst++) {
            const long vc = row_value(out[0], inr, cinv[tst]), vp = row_value(rows[t], in_reg[rows[t].s], pinv[tst]);
            if (vc != vp) {
              fprintf(stderr, "row %zu (region %d, k %d, %d members) child a0 %d i0 %d: child value %ld, parent value %ld\n", t,
                      rows[t].s, rows[t].k, nm, a0, i0, vc, vp);
              check(false, "the child's row is not the parent's row restricted to the child");
            }
            compared++;
          }
        } else {
          // why: the region emptied or filled, too few members, or a trivial k
          int freeS = 0;
          for (int a : regions[rows[t].s].loc) freeS += a != a0;
          if (freeS == 0 || freeS == n - 1) { drop_region++; continue; }
          if (nm - (has ? 1 : 0) < 3) { drop_small++; continue; }
          // the reduced row by hand: it must be trivial (k' >= |P'| - 1 or k' <= -|N'|: implied by Y >= 0)
          int k2 = rows[t].k, P = 0, N = 0;
          for (int x2 = 0; x2 < nm; x2++) {
            if (rows[t].mem[x2] == i0) { if (in_reg[rows[t].s][a0]) k2 -= rows[t].sgn[x2]; }
            else (rows[t].sgn[x2] > 0 ? P : N)++;
          }
          check(k2 >= P - 1 || k2 <= -N, "a nontrivial row was dropped");
          drop_trivial++;
        }
      }
    }
    printf("3. child rule: %d children x %zu rows: %ld kept (%ld of them lost a member), %ld x 5 values equal to the parent's row at the "
           "extended permutation; dropped: region lost %ld, fewer than 3 members %ld, trivial k %ld\n   kept/total by members:",
           nchildren, rows.size(), kept, in_moved, compared / 5, drop_region, drop_small, drop_trivial);
    for (int nm = 3; nm < 32; nm++) if (total_by[nm]) printf(" %d:%ld/%ld", nm, kept_by[nm], total_by[nm]);
    puts("");
    delete q;
  } catch (const std::exception &e) { fprintf(stderr, "FAILED: %s\n", e.what()); return 1; }
}
