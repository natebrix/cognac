// Offline node bounds for relabeling ("swap") optimality cuts. No solver change.
//
//   swap_probe problem.dat root.state cutoff params.par < requests
//
// A request is one line:
//   TAG FIXES FIRST CP DATA MOMENTS [LADD [YDUMP]]
// FIXES   i:a,i:a,... in the order of the tree (location i gets facility a, 0-based)
//         or "-" for the root (then the saved root state is only re-read, no solve)
// FIRST   iterations of the node's first (pooled) solve; CP: of its cut phase (0: none)
// DATA    "-" or a file of 2 n^2 doubles: replacement matrices A' then B' for THIS node
//         only. Every ancestor is bounded with the original data, 60 + 250 iterations
//         as in the tree, and cached in the process.
// MOMENTS "-" or a file to receive, for the node's final Y in original indices,
//         X, M[i,j] = sum_kl B[k,l] Y[ik,jl] and N[k,l] = sum_ij A[i,j] Y[ik,jl]
//         (original symmetrized A and B, fixed assignments included).
// LADD    "-" or a file: one double (the sum of the magnitudes of the terms), then the
//         (m^2+1)^2 doubles of a symmetric term added to the node's lifted objective, in the
//         node's reduced indices (row-major, index 1 + i m + k for free location i, free
//         facility k). Needs ladd.patch (the cut phase otherwise drops a caller's L_add).
// YDUMP   "-" or a file to receive the node's final Y, (m^2+1)^2 doubles.
//
// The node is bounded as bnb.C bounds a child: the parent's final Y, Z and cut
// pool, dnn_pool_bound, then dnn_cut_cp. Only certified values are reported as lb.
// With replacement data the certified value bounds the minimum of the replaced
// objective over the node; whether that proves anything is the caller's argument.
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
    static string key(const vector<pair<int, int>> &f, size_t k) {
        string s;
        for (size_t t = 0; t < k; ++t) s += to_string(f[t].first) + ":" + to_string(f[t].second) + ",";
        return s;
    }

    // X, M and N of a node's final Y, lifted back to the original indices.
    void moments(const QAPAssignment &a, const DNNWarm &w, const string &path) const {
        const int m = n - a.nfix;
        check(w.m == m && !w.Y.empty(), "No Y to take moments of");
        const size_t d = (size_t)m * m + 1;
        vector<int> fr, fc;
        for (int t = 0; t < n; ++t) if (a.p[t] == NONE) fr.push_back(t);
        for (int t = 0; t < n; ++t) if (a.pinv[t] == NONE) fc.push_back(t);
        const double *Y = w.Y.data();
        vector<double> X(n * n, 0.), M(n * n, 0.), N(n * n, 0.);
        for (int i = 0; i < n; ++i) if (a.p[i] != NONE) X[i * n + a.p[i]] = 1;
        for (int i = 0; i < m; ++i) for (int k = 0; k < m; ++k) X[fr[i] * n + fc[k]] = Y[1 + i * m + k];
        double **A = q->A->me, **B = q->B->me;
        // free-free pairs from the lifted block; row zero supplies pairs with a fixed index
        for (int i = 0; i < m; ++i) for (int k = 0; k < m; ++k) {
            const double *row = Y + (size_t)(1 + i * m + k) * d + 1;
            for (int j = 0; j < m; ++j) for (int l = 0; l < m; ++l) {
                const double y = row[j * m + l];
                M[fr[i] * n + fr[j]] += B[fc[k]][fc[l]] * y;
                N[fc[k] * n + fc[l]] += A[fr[i]][fr[j]] * y;
            }
        }
        for (int i = 0; i < n; ++i) {
            if (a.p[i] == NONE) continue;
            const int k = a.p[i];
            for (int j = 0; j < n; ++j) for (int l = 0; l < n; ++l) {
                if (a.p[j] == NONE && a.pinv[l] != NONE) continue;
                const double y = a.p[j] == NONE ? X[j * n + l] : (a.p[j] == l ? 1. : 0.);
                if (y == 0) continue;
                M[i * n + j] += B[k][l] * y;
                N[k * n + l] += A[i][j] * y;
                if (a.p[j] == NONE) {   // the mirrored pair (free, fixed)
                    M[j * n + i] += B[l][k] * y;
                    N[l * n + k] += A[j][i] * y;
                }
            }
        }
        FILE *f = fopen(path.c_str(), "wb");
        check(f, "Cannot write moments");
        fwrite(X.data(), sizeof(double), X.size(), f);
        fwrite(M.data(), sizeof(double), M.size(), f);
        fwrite(N.data(), sizeof(double), N.size(), f);
        fclose(f);
    }

    // Bound the node `fixes` from its parent's cached state. data: replacement A', B'.
    State bound(const string &tag, const vector<pair<int, int>> &fixes, int first, int cpit,
                const string &data, const string &mom, const string &ladd = "-", const string &ydump = "-") {
        const State &parent = cache.at(key(fixes, fixes.size() - 1));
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

        QAP mod(*q), qr;
        if (data != "-") {
            vector<double> v(2 * n * n);
            FILE *f = fopen(data.c_str(), "rb");
            check(f && fread(v.data(), sizeof(double), v.size(), f) == v.size(), "Cannot read replacement data");
            fclose(f);
            for (int i = 0; i < n; ++i) for (int j = 0; j < n; ++j) {
                mod.A->me[i][j] = v[i * n + j];
                mod.B->me[i][j] = v[n * n + i * n + j];
            }
            check(symmetrize_QAP(&mod), "Replacement data must be symmetric");
        }
        reduceQAP(&mod, &qr, a);

        const DNNBlock &db = *params_ext_dnn();
        DNNParams dp;
        dp.hopeless_after = dp.hopeless_after_warm = first;
        dnn_solver_params(db, dp);
        dp.hopeless_gap_ratio = db.v.d("dnn.gap_ratio");
        dp.hopeless_zone = db.v.d("dnn.gu_zone");
        vector<double> ext;
        if (ladd != "-") {
            const size_t d = (size_t)m * m + 1;
            ext.resize(d * d);
            double total = 0;
            FILE *f = fopen(ladd.c_str(), "rb");
            check(f && fread(&total, sizeof(double), 1, f) == 1 &&
                  fread(ext.data(), sizeof(double), ext.size(), f) == ext.size(), "Cannot read the lifted term");
            fclose(f);
            dp.L_add = ext.data();
            dp.L_add_abs = total;
        }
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
            r = dnn_pool_bound(qr.A, qr.B, qr.C, qr.shift, cutoff, dp, free_orig, n, pc, sp, &out.warm, &kept, &dropped);
            if (!kept) have_pool = false;
        } else
            r = dnn_bound(qr.A, qr.B, qr.C, qr.shift, cutoff, dp, sp, &out.warm);
        check(r.status != DNN_ERROR, "First solve failed");
        double best = r.lb;
        bool fathomed = r.status == DNN_FATHOMED;
        int cut_iters = 0, active = 0;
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
            DNNWarm wc(out.warm);
            DNNCutResult cr = dnn_cut_cp(qr.A, qr.B, qr.C, qr.shift, cutoff, dp, free_orig, n, cp, &wc, r.lb, r.primal);
            check(cr.status != DNN_ERROR, "Cut phase failed");
            best = max(best, cr.best_lb);
            fathomed = cr.status == DNN_FATHOMED;
            cut_iters = cr.iterations; active = cr.active;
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
        if (mom != "-") moments(a, out.warm, mom);
        if (ydump != "-") {
            FILE *f = fopen(ydump.c_str(), "wb");
            check(f && fwrite(out.warm.Y.data(), sizeof(double), out.warm.Y.size(), f) == out.warm.Y.size(), "Cannot write Y");
            fclose(f);
        }
        cout << "result " << tag << " m " << m << " first " << r.lb << " " << r.iterations << " best " << best
             << " cut_iters " << cut_iters << " active " << active << " fathomed " << fathomed
             << " kept " << kept << " cpu " << cpu << " shift " << qr.shift << " hist" << hist << endl;
        return out;
    }

    void run(const string &tag, const string &fx, int first, int cpit, const string &data, const string &mom,
             const string &ladd, const string &ydump) {
        const auto fixes = parse(fx);
        if (fixes.empty()) {
            QAPAssignment a(n);
            if (mom != "-") moments(a, cache.at("").warm, mom);
            cout << "result " << tag << " m " << n << " root" << endl;
            return;
        }
        // ancestors: the original data at the tree's own budgets
        const int tree_first = (int)params_ext_dnn()->v.i("dnn.giveup");
        const int tree_cp = (int)params_ext_dnn()->v.i("cut.cp_iters");
        for (size_t k = 1; k < fixes.size(); ++k) {
            const string id = key(fixes, k);
            if (cache.count(id)) continue;
            vector<pair<int, int>> pre(fixes.begin(), fixes.begin() + k);
            cache[id] = bound("ancestor-" + id, pre, tree_first, tree_cp, "-", "-");
        }
        bound(tag, fixes, first, cpit, data, mom, ladd, ydump);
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
            string tag, fixes, data, mom;
            int first, cpit;
            check(bool(line >> tag >> fixes >> first >> cpit >> data >> mom), "Bad request");
            string ladd = "-", ydump = "-";
            line >> ladd >> ydump;
            t.run(tag, fixes, first, cpit, data, mom, ladd, ydump);
        }
    } catch (const exception &e) {
        cerr << "swap_probe: " << e.what() << endl;
        return 1;
    }
}
