// Node bounds with the interchange rows of cut.swap (swaprows.patch), as bnb.C bounds a child.
//
//   rows_probe problem.dat root.state cutoff params.par < requests
//
// A request is one line:
//   TAG FIXES FIRST CP K [KA]
// FIXES   i:a,i:a,... in the order of the tree (A index i gets B index a, 0-based)
// FIRST   iterations of the node's first (pooled) solve; CP: of its cut phase (0: none)
// K       cut.swap at this node (0: the triangles only); KA: at its ancestors (default 0), which
//         are bounded at the tree's own budgets (dnn.giveup, cut.cp_iters) and cached per KA
// ROWS_VERBOSE=1 prints the solves' check lines, the projector's trace among them. ROWS_EFF=E
// replaces the params file's cut.swap_eff.
//
// Each node starts from its parent's final Y, Z and cut pool (dnn_pool_bound, then dnn_cut_cp).
// Only certified values are reported. With K or KA > 0 a value bounds the cost of the global
// optima inside the node, not the node's minimum (dnncut.h, DNNSwapData).
#include "qap.h"
#include "assign.h"
#include "dnn.h"
#include "dnncut.h"
#include "state.h"
#include "params.h"
#include "settings.h"
#include <cmath>
#include <cstdio>
#include <cstring>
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
static void check(bool ok, const char *why) {
    if (!ok) throw runtime_error(why);
}

// bnb.C's static helpers, copied: a block's values into the solve's parameters.
static void dnn_solver_params(const DNNBlock &db, DNNParams &dp) {
    const SettingValues &v = db.v;
    dp.gamma1 = v.d("dnn.gamma1");
    dp.gamma = v.d("dnn.gamma");
    dp.cheb_degree = (int)v.i("dnn.cheb");
    dp.tight_lam = (int)v.i("dnn.tight_lam");
    dp.beta = v.d("dnn.beta");
    dp.refresh = (int)v.i("dnn.refresh");
    dp.beta_sched = v.s("dnn.beta_sched");
    dp.cross = (int)v.i("dnn.cross");
    dp.cross_first = (int)v.i("dnn.cross_first");
    dp.lazycert = (int)v.i("dnn.lazycert");
    dp.cp_lazycert = (int)v.i("cut.cp_lazycert");
}

static void dnn_cut_params(const DNNBlock &db, DNNCutParams &cp) {
    const SettingValues &v = db.v;
    cp.rounds = (int)v.i("cut.rounds");
    cp.iters = (int)v.i("cut.iters");
    cp.freeze_iters = (int)v.i("cut.freeze");
    cp.stall_rounds = (int)v.i("cut.stall");
    cp.kcuts = (int)v.i("cut.k");
    cp.warm_primal = v.i("cut.warmy") ? 1 : 0;
    check(sscanf(v.s("cut.cp"), "%d:%d", &cp.cp_every, &cp.cp_k) == 2, "cut.cp");
    const char *f = v.s("cut.cp_sweeps");
    cp.cp_sweeps = atoi(f);
    if (const char *c = strchr(f, ':')) cp.cp_passes = atoi(c + 1);
    cp.cp_wc_gap = v.d("cut.cp_wc_gap");
    cp.cp_wc_deficit = v.d("cut.cp_wc_deficit");
    check(!*v.s("cut.handover") && !*v.s("cut.cp_extrap"), "handover and extrapolation are not replayed");
}

struct State {
    bool open = false;      // bounded and not fathomed
    DNNWarm warm;           // final state (after the cut phase when it ran)
    DNNPool pool;
    bool have_pool = false;
};

struct Probe {
    unique_ptr<QAP> q;      // original, symmetrized
    int n;
    double cutoff;
    vector<vector<int>> regions;
    map<string, State> cache;

    void load_root(const string &state) {
        ifstream f(state);
        string s;
        while (getline(f, s) && s.rfind("warm_starts ", 0) != 0) {}
        check(s == "warm_starts 1" && getline(f, s), "Expected one shared parent");
        istringstream line(s);
        int m, fixed, ext;
        string tag, cuts, token;
        check((line >> tag >> m) && tag == "warm" && m == n, "Expected the root's warm start");
        for (int i = 0; i < n; ++i) check((line >> fixed) && fixed == -1, "Root has a fix");
        double x;
        for (int i = 0; i < n * n; ++i) line >> x;
        check((line >> ext >> cuts >> token) && token[0] == '@', "Expected an external token");
        State &root = cache[""];
        check(dnn_pool_decode(cuts, root.pool) && root.pool.side == 0 && !root.pool.cuts.empty(), "Expected a row cut pool");
        root.have_pool = true;
        string path = token.substr(1);
        if (path[0] != '/') path = state.substr(0, state.find_last_of('/') + 1) + path;
        ifstream payload(path);
        check(bool(getline(payload, token)), "Missing DNN token");
        unique_ptr<DNNWarm> pw(static_cast<DNNWarm *>(dnn_state_decode(token)));
        const size_t dim = n * n + 1;
        check(pw && pw->m == n && pw->Y.size() == dim * dim && pw->Z.size() == dim * dim, "Bad root dimensions");
        root.warm = move(*pw);
        root.open = true;
    }

    static vector<pair<int, int>> parse(const string &fixes) {
        vector<pair<int, int>> out;
        if (fixes == "-") return out;
        istringstream s(fixes);
        string one;
        while (getline(s, one, ',')) {
            int i, a;
            check(sscanf(one.c_str(), "%d:%d", &i, &a) == 2, "Bad fix");
            out.push_back({i, a});
        }
        return out;
    }
    static string key(const vector<pair<int, int>> &f, size_t k, int KA) {
        string s = "K" + to_string(KA) + " ";
        for (size_t t = 0; t < k; ++t) s += to_string(f[t].first) + ":" + to_string(f[t].second) + ",";
        return s;
    }

    // Bound the node `fixes` from its parent's cached state.
    State bound(const string &tag, const vector<pair<int, int>> &fixes, int first, int cpit, int K, int KA) {
        const State &parent = cache.at(key(fixes, fixes.size() - 1, KA));
        check(parent.open, "Parent was fathomed");
        QAPAssignment pa(n), a(n);
        for (size_t t = 0; t + 1 < fixes.size(); ++t) pa.fix(fixes[t].first, fixes[t].second);
        const int fi = fixes.back().first, fj = fixes.back().second;
        check(pa.p[fi] == NONE && pa.pinv[fj] == NONE, "Fix not free");
        int di = 0, dj = 0;
        for (int t = 0; t < fi; ++t) di += pa.p[t] == NONE;
        for (int t = 0; t < fj; ++t) dj += pa.pinv[t] == NONE;
        for (auto &f : fixes) a.fix(f.first, f.second);
        const int m = n - a.nfix;

        QAP qr;
        reduceQAP(q.get(), &qr, a);

        const DNNBlock &db = *params_ext_dnn();
        DNNParams dp;
        dp.hopeless_after = dp.hopeless_after_warm = first;
        dnn_solver_params(db, dp);
        dp.hopeless_gap_ratio = db.v.d("dnn.gap_ratio");
        dp.hopeless_zone = db.v.d("dnn.gu_zone");
        dp.verbose = getenv("ROWS_VERBOSE") ? 1 : 0;
        DNNSwapData swap = {q->A, q->B, q->C, {}};
        if (K > 0 || KA > 0) swap.p.assign(a.p, a.p + n);
        const DNNSwapData *swap_ptr = swap.p.empty() ? nullptr : &swap;
        DNNWarm start;
        const DNNWarm *sp = nullptr;
        if (dnn_warm_child(parent.warm, di, dj, start, 2) && !start.Y.empty()) { sp = &start; dp.warm_primal = 1; }
        check(sp, "No warm start");
        vector<int> free_orig, other_orig;
        for (int t = 0; t < n; ++t) {
            if (a.p[t] == NONE) free_orig.push_back(t);
            if (a.pinv[t] == NONE) other_orig.push_back(t);
        }
        State out;
        out.warm = DNNWarm();
        DNNPool pool_in = parent.pool, pool_mid, pool_out;
        bool have_pool = parent.have_pool;
        int kept = 0, dropped = 0;
        const clock_t t0 = clock();
        DNNResult r;
        if (have_pool) {
            DNNCutParams pc;
            pc.side = 0; pc.pool_in = &pool_in; pc.pool_out = &pool_mid; pc.other_orig = &other_orig;
            pc.swap = swap_ptr; pc.pool_check = 20;
            r = dnn_pool_bound(qr.A, qr.B, qr.C, qr.shift, cutoff, dp, free_orig, n, pc, sp, &out.warm, &kept, &dropped);
            if (!kept) have_pool = false;
        } else
            r = dnn_bound(qr.A, qr.B, qr.C, qr.shift, cutoff, dp, sp, &out.warm);
        check(r.status != DNN_ERROR, "First solve failed");
        double best = r.lb;
        bool fathomed = r.status == DNN_FATHOMED;
        int cut_iters = 0, active = 0, rows = 0, rows_active = 0;
        string hist;
        if (!fathomed && cpit > 0) {
            dp.warm_primal = 0;
            DNNCutParams cp;
            cp.regions = regions;
            cp.side = 0;
            dnn_cut_params(db, cp);
            cp.cp_iters = cpit;
            cp.trace_hist = true;
            cp.pool_in = have_pool ? &pool_in : nullptr;
            cp.pool_out = &pool_out;
            cp.other_orig = &other_orig;
            cp.swap = swap_ptr; cp.swap_k = K; cp.pool_check = 20;
            cp.swap_eff = getenv("ROWS_EFF") ? atof(getenv("ROWS_EFF")) : db.v.d("cut.swap_eff");
            DNNWarm wc(out.warm);
            DNNCutResult cr = dnn_cut_cp(qr.A, qr.B, qr.C, qr.shift, cutoff, dp, free_orig, n, cp, &wc, r.lb, r.primal);
            check(cr.status != DNN_ERROR, "Cut phase failed");
            best = max(best, cr.best_lb);
            fathomed = cr.status == DNN_FATHOMED;
            cut_iters = cr.iterations; active = cr.active; rows = cr.swaps; rows_active = cr.swap_active;
            ostringstream h;
            h << setprecision(12);
            for (auto &p : cr.hist) if (p.first % 50 == 0) h << " " << p.first << ":" << p.second;
            hist = h.str();
            if (!pool_out.cuts.empty() && wc.m == m) {
                out.warm = move(wc);
                out.pool = move(pool_out);
                out.have_pool = true;
            }
        }
        if (!out.have_pool && have_pool && !pool_mid.cuts.empty()) { out.pool = pool_mid; out.have_pool = true; }
        out.open = !fathomed;
        const double cpu = double(clock() - t0) / CLOCKS_PER_SEC;
        cout << "result " << tag << " m " << m << " first " << r.lb << " " << r.iterations << " best " << best
             << " cut_iters " << cut_iters << " active " << active << " rows " << rows_active << "/" << rows << " fathomed " << fathomed
             << " kept " << kept << " cpu " << cpu << " shift " << qr.shift << " hist" << hist << endl;
        return out;
    }

    void run(const string &tag, const string &fx, int first, int cpit, int K, int KA) {
        const auto fixes = parse(fx);
        check(!fixes.empty(), "The root is not bounded here");
        if (!cache.count(key(fixes, 0, KA))) cache[key(fixes, 0, KA)] = cache.at("");
        // ancestors at the tree's own budgets
        const int tree_first = (int)params_ext_dnn()->v.i("dnn.giveup");
        const int tree_cp = (int)params_ext_dnn()->v.i("cut.cp_iters");
        for (size_t k = 1; k < fixes.size(); ++k) {
            const string id = key(fixes, k, KA);
            if (cache.count(id)) continue;
            vector<pair<int, int>> pre(fixes.begin(), fixes.begin() + k);
            cache[id] = bound("ancestor-" + id, pre, tree_first, tree_cp, KA, KA);
        }
        bound(tag, fixes, first, cpit, K, KA);
    }
};

int main(int argc, char **argv) {
    try {
        check(argc == 5, "Expected problem.dat root.state cutoff params.par");
        BNBParameters *params = nullptr;
        int nblock = 0;
        params_read(argv[4], params, nblock);
        dnn_set_blas_threads(1);
        Probe t;
        t.q.reset(readQAPLIB(argv[1]));
        check(t.q != nullptr, "Problem missing");
        symmetrize_QAP(t.q.get());
        t.n = t.q->A->m;
        t.cutoff = stod(argv[3]);
        {
            ifstream f(setting_s("cut.regions"));
            check(bool(f), "cut.regions missing");
            string s;
            while (getline(f, s)) {
                istringstream line(s.substr(0, s.find('#')));
                vector<int> r;
                int x;
                while (line >> x) r.push_back(x);
                if (!r.empty()) t.regions.push_back(r);
            }
        }
        t.load_root(argv[2]);
        cout << setprecision(17);
        cout << "ready n " << t.n << " regions " << t.regions.size() << " cutoff " << t.cutoff << endl;
        string s;
        while (getline(cin, s)) {
            istringstream line(s);
            string tag, fixes;
            int first, cpit, K, KA = 0;
            check(bool(line >> tag >> fixes >> first >> cpit >> K), "Bad request");
            line >> KA;
            t.run(tag, fixes, first, cpit, K, KA);
        }
    } catch (const exception &e) {
        cerr << "rows_probe: " << e.what() << endl;
        return 1;
    }
}
