// Offline replay of dichotomies at a saved root (tai80b_ideas/pairs).
// Loads a root.state as group_probe.C does, warm-starts the frozen-pool DNN bound
// (dnn_pool_bound) and bounds restricted nodes. Needs the private solver copy with
// DNNParams::ymask (entry.patch). Nothing here mutates a search tree.
//
//   pair_probe problem.dat root.state cutoff clusters.txt sets.txt < requests
//
// clusters.txt: one line, the cluster id of every location (the partition of "same
// cluster"). sets.txt: one location set per line (membership bits).
// Requests (one per line):
//   dump FILE                       X = diag(Y) and the pair moments s_ab of the clusters
//                                   and of every set's bipartition, for score.py
//   node TAG STEPS TOKEN...         bound the root with restrictions:
//        S:a:b  facilities a, b in the same cluster      D:a:b  in different clusters
//        S:a:b:s, D:a:b:s  the same for the bipartition (set s, its complement)
//        I:a:s  facility a inside set s                  O:a:s  outside set s
//        F:i:a  location i gets facility a (by mask, no reduction)
//   line TAG STEPS r|c INDEX        the single-assignment children of a line, by reduction
//   tree KIND STEPS MAXNODES MAXDEPTH [OPT]
//                                   recursive proof below the root by one kind of dichotomy,
//                                   chosen greedily by score on the node's own Y: KIND = M
//                                   (membership bits on the sets) or P (pairs on the clusters
//                                   and the sets' bipartitions; M when no pair is fractional).
//                                   A node with at most 5000 completions is enumerated. Open
//                                   nodes at MAXDEPTH are reported as the frontier. OPT: a file
//                                   with the facility of every location in a known optimum, to
//                                   count the nodes that contain it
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
static void check(bool ok, const char *why) {
    if (!ok) throw runtime_error(why);
}

// A node of a dichotomy tree: nothing is fixed, the problem keeps all n rows.
struct DNode {
    int n;
    vector<unsigned char> x;    // x[i*n+a] = 1: location i cannot take facility a
    // rels[p][a*n+b]: 0 open, 1 same part, 2 different parts, for the partition p:
    // -1 the clusters, s >= 0 the bipartition (set s, complement)
    map<int, vector<signed char>> rels;
    bool bad = false;           // contradictory relations
    explicit DNode(int m) : n(m), x(m * m, 0) {}
    void relate(int p, int a, int b, int r) {
        auto &rel = rels[p];
        if (rel.empty()) rel.assign(n * n, 0);
        if (rel[a * n + b] && rel[a * n + b] != r) bad = true;
        rel[a * n + b] = rel[b * n + a] = r;
    }
    // same is an equivalence and different carries across it; with two parts,
    // different from the same facility means same
    void close() {
        for (auto &pr : rels) {
            auto &rel = pr.second;
            const bool two = pr.first >= 0;
            for (bool moved = true; moved && !bad;) {
                moved = false;
                for (int a = 0; a < n; a++) for (int b = 0; b < n; b++) {
                    const int ab = a == b ? 0 : rel[a * n + b];
                    if (!ab) continue;
                    for (int c = 0; c < n; c++) {
                        if (c == a || c == b || !rel[b * n + c]) continue;
                        const int bc = rel[b * n + c];
                        const int r = ab == 1 ? bc : bc == 1 ? 2 : two ? 1 : 0;
                        if (!r || rel[a * n + c] == r) continue;
                        if (rel[a * n + c]) { bad = true; return; }
                        rel[a * n + c] = rel[c * n + a] = r;
                        moved = true;
                    }
                }
            }
        }
    }
};

struct Trial {
    QAP *q;
    int n;
    vector<int> rows, cols;     // identity: the root
    double cutoff;
    DNNPool pool;
    DNNWarm root;
    vector<int> cl;             // cluster of each location
    vector<vector<int>> sets;   // location sets
    vector<vector<unsigned char>> in;
    double flow(int a, int b) const { return q->B->me[a][b] + q->B->me[b][a]; }

    void load(const string &state) {
        ifstream f(state);
        string s;
        while (getline(f, s) && s.rfind("warm_starts ", 0) != 0) {}
        check(s == "warm_starts 1" && getline(f, s), "Expected one shared parent");
        istringstream line(s);
        int m, fixed, ext;
        string tag, cuts, token;
        n = q->A->m;
        check((line >> tag >> m) && tag == "warm" && m == n, "Expected a root warm start");
        for (int i = 0; i < n; ++i) check((line >> fixed) && fixed == -1, "Expected no fixes");
        double x;
        for (int i = 0; i < n * n; ++i) line >> x;
        check((line >> ext >> cuts >> token) && token[0] == '@', "Expected an external token");
        check(dnn_pool_decode(cuts, pool) && pool.side == 0 && !pool.cuts.empty(), "Expected a row cut pool");
        string path = token.substr(1);
        if (path[0] != '/') path = state.substr(0, state.find_last_of('/') + 1) + path;
        ifstream payload(path);
        check(bool(getline(payload, token)), "Missing DNN token");
        unique_ptr<DNNWarm> pw(static_cast<DNNWarm *>(dnn_state_decode(token)));
        const size_t dim = n * n + 1;
        check(pw && pw->m == n && pw->Y.size() == dim * dim && pw->Z.size() == dim * dim, "Bad parent dimensions");
        root = move(*pw);
        for (int i = 0; i < n; i++) { rows.push_back(i); cols.push_back(i); }
    }

    void geometry(const char *clusters, const char *setfile) {
        ifstream f(clusters);
        int c;
        while (f >> c) cl.push_back(c);
        check((int)cl.size() == n, "Bad cluster file");
        ifstream g(setfile);
        string s;
        while (getline(g, s)) {
            istringstream line(s);
            vector<int> v;
            int i;
            while (line >> i) { check(i >= 0 && i < n, "Bad set"); v.push_back(i); }
            if (v.empty()) continue;
            vector<unsigned char> flag(n, 0);
            for (int i : v) flag[i] = 1;
            sets.push_back(v);
            in.push_back(flag);
        }
    }

    DNNParams params(int steps) const {
        DNNParams par;
        par.gamma = par.gamma1 = 1;
        par.cheb_degree = 3; par.tight_lam = 2; par.refresh = 120; par.beta = 0.21;
        par.beta_sched = "w=0.36,wc=2.88"; par.cross = 2; par.cross_first = 0;
        par.warm_primal = 1; par.hopeless_after = 0; par.max_iter = steps;
        par.lazycert = 0;
        return par;
    }

    bool together(int p, int i, int j) const { return p < 0 ? cl[i] == cl[j] : in[p][i] == in[p][j]; }

    // The entry zeros of the node's relations.
    DNNEntryMask entries(const DNode &v) const {
        DNNEntryMask e;
        e.cols.resize(n * n + 1);
        for (auto &pr : v.rels)
            for (int a = 0; a < n; a++) for (int b = a + 1; b < n; b++) {
                const int r = pr.second[a * n + b];
                if (!r) continue;
                for (int i = 0; i < n; i++) for (int j = 0; j < n; j++) {
                    if (i == j || together(pr.first, i, j) == (r == 1)) continue;
                    e.cols[1 + i * n + a].push_back(1 + j * n + b);
                    e.cols[1 + j * n + b].push_back(1 + i * n + a);
                }
            }
        for (auto &row : e.cols) {
            sort(row.begin(), row.end());
            row.erase(unique(row.begin(), row.end()), row.end());
        }
        return e;
    }

    // Certified bound of the root with the node's restrictions and the root's cut pool
    // at its multipliers, from the given start.
    DNNResult bound(const DNode &v, int steps, const DNNWarm *start, DNNWarm *save, double *cpu) {
        DNNParams par = params(steps);
        bool anyx = false;
        const bool anyy = !v.rels.empty();
        for (unsigned char c : v.x) anyx |= c != 0;
        DNNEntryMask e;
        if (anyx) par.elim = v.x.data();
        if (anyy) { e = entries(v); par.ymask = &e; }
        DNNCutParams pc;
        pc.side = 0; pc.pool_in = &pool; pc.other_orig = &cols;
        int kept = 0;
        const auto t = clock();
        DNNResult r;
        if (v.bad) { r.lb = HUGE_VAL; r.status = DNN_FATHOMED; }
        else {
            r = dnn_pool_bound(q->A, q->B, q->C, q->shift, cutoff, par, rows, n, pc, start, save, &kept);
            check(r.status == DNN_FATHOMED || (kept > 0 && isfinite(r.lb) && r.certificates && r.status != DNN_ERROR),
                  "Bad certificate");
        }
        if (cpu) *cpu = double(clock() - t) / CLOCKS_PER_SEC;
        return r;
    }

    bool token(DNode &v, const string &t) const {
        char k, c1, c2;
        int a, b;
        istringstream s(t);
        if (!(s >> k >> c1 >> a >> c2 >> b) || c1 != ':' || c2 != ':' || a < 0 || a >= n || b < 0) return false;
        if (k == 'S' || k == 'D') {
            int p = -1;
            if (s >> c1 && (c1 != ':' || !(s >> p) || p < 0 || p >= (int)sets.size())) return false;
            if (b >= n || a == b) return false;
            v.relate(p, a, b, k == 'S' ? 1 : 2);
        } else if (k == 'I' || k == 'O') {
            if (b >= (int)sets.size()) return false;
            for (int i = 0; i < n; i++) if (in[b][i] != (k == 'I')) v.x[i * n + a] = 1;
        } else if (k == 'F') {      // here a is the location, b the facility
            if (b >= n) return false;
            for (int t2 = 0; t2 < n; t2++) {
                if (t2 != b) v.x[a * n + t2] = 1;
                if (t2 != a) v.x[t2 * n + b] = 1;
            }
        } else return false;
        return true;
    }

    void dump(const string &path) const {
        ofstream f(path);
        f << setprecision(10);
        const size_t n1 = n * n + 1;
        const double *Y = root.Y.data();
        for (int i = 0; i < n; i++) {
            for (int a = 0; a < n; a++) f << Y[(1 + i * n + a) * n1 + (1 + i * n + a)] << ' ';
            f << '\n';
        }
        for (int p = -1; p < (int)sets.size(); p++)
            for (int a = 0; a < n; a++) {
                for (int b = 0; b < n; b++) {
                    double s = 0;
                    if (a != b)
                        for (int i = 0; i < n; i++) for (int j = 0; j < n; j++)
                            if (i != j && together(p, i, j)) s += Y[(1 + i * n + a) * n1 + (1 + j * n + b)];
                    f << s << ' ';
                }
                f << '\n';
            }
    }

    void node(const string &tag, int steps, const vector<string> &tokens) {
        DNode v(n);
        for (auto &t : tokens) check(token(v, t), "Bad restriction");
        v.close();
        double cpu;
        auto r = bound(v, steps, &root, nullptr, &cpu);
        cout << "node " << tag << ' ' << r.iterations << ' ' << r.lb << ' ' << dnn_status_name(r.status)
             << ' ' << cpu << endl;
    }

    // The ordinary children of a line: reduce, contract the root state, same pool.
    void line(const string &tag, int steps, bool row, int idx) {
        DNNParams par = params(steps);
        DNNCutParams pc;
        pc.side = 0; pc.pool_in = &pool;
        for (int t = 0; t < n; t++) {
            const int i = row ? idx : t, j = row ? t : idx;
            QAPAssignment a(n);
            a.fix(i, j);
            QAP sub;
            reduceQAP(q, &sub, a);
            auto subrows = rows, subcols = cols;
            subrows.erase(subrows.begin() + i);
            subcols.erase(subcols.begin() + j);
            pc.other_orig = &subcols;
            DNNWarm child;
            check(dnn_warm_child(root, i, j, child, 2), "Cannot contract state");
            const auto t0 = clock();
            auto r = dnn_pool_bound(sub.A, sub.B, sub.C, sub.shift, cutoff, par, subrows, n, pc, &child, nullptr);
            const double cpu = double(clock() - t0) / CLOCKS_PER_SEC;
            check(r.status == DNN_FATHOMED || (isfinite(r.lb) && r.certificates && r.status != DNN_ERROR), "Bad child certificate");
            cout << "child " << tag << ' ' << i << ' ' << j << ' ' << r.iterations << ' ' << r.lb << ' '
                 << dnn_status_name(r.status) << ' ' << cpu << endl;
        }
    }

    // ---- a recursive proof by dichotomies ----
    struct Tally {
        long nodes = 0, bounded = 0, fathomed = 0, enumerated = 0, empty = 0, branched_p = 0, branched_m = 0;
        long iters = 0, limit = 0, unfinished = 0, onpath = 0, frontier = 0;
        int deepest = 0, maxdepth = 0, steps = 0;
        char kind = 'M';
        double cpu = 0, best = HUGE_VAL, frontier_gap = 0, rootgap = 0;
        vector<int> opt;
    };

    double objective(const vector<int> &fac) const {     // fac[i]: the facility at location i
        double v = q->shift;
        for (int i = 0; i < n; i++) {
            v += q->C->me[i][fac[i]];
            for (int k = 0; k < n; k++) v += q->A->me[i][k] * q->B->me[fac[i]][fac[k]];
        }
        return v;
    }

    bool satisfies(const DNode &v, const vector<int> &fac) const {
        vector<int> loc(n);
        for (int i = 0; i < n; i++) { if (v.x[i * n + fac[i]]) return false; loc[fac[i]] = i; }
        for (auto &pr : v.rels)
            for (int a = 0; a < n; a++) for (int b = a + 1; b < n; b++) {
                const int r = pr.second[a * n + b];
                if (r && together(pr.first, loc[a], loc[b]) != (r == 1)) return false;
            }
        return true;
    }

    // every completion of the node's X mask that satisfies its relations
    void enumerate(const DNode &v, const vector<int> &order, int k, vector<int> &fac, vector<char> &used, double &best) const {
        if (k == n) {
            if (satisfies(v, fac)) best = min(best, objective(fac));
            return;
        }
        const int i = order[k];
        for (int a = 0; a < n; a++) {
            if (used[a] || v.x[i * n + a]) continue;
            used[a] = 1; fac[i] = a;
            enumerate(v, order, k + 1, fac, used, best);
            used[a] = 0;
        }
    }

    // The greedy dichotomy of a node from its final Y. Returns false when nothing is left to split.
    bool choose(const DNode &v, const DNNWarm &state, char kind, DNode &yes, DNode &no, char &used, string &what) const {
        const size_t n1 = n * n + 1;
        const double *Y = state.Y.data();
        double top = -1;
        int ba = -1, bb = -1, bp = -2;
        if (kind == 'P') {
            vector<double> blk(n * n);
            double fmax = 0;
            for (int a = 0; a < n; a++) for (int b = a + 1; b < n; b++) fmax = max(fmax, flow(a, b));
            for (int a = 0; a < n; a++) for (int b = a + 1; b < n; b++) {
                const double f = flow(a, b);
                if (!(f > 0)) continue;
                double tot = 0;
                for (int i = 0; i < n; i++) for (int j = 0; j < n; j++)
                    tot += blk[i * n + j] = i == j ? 0 : max(0.0, Y[(1 + i * n + a) * n1 + (1 + j * n + b)]);
                if (!(tot > 0)) continue;
                for (int p = -1; p < (int)sets.size(); p++) {
                    auto it = v.rels.find(p);
                    if (it != v.rels.end() && it->second[a * n + b]) continue;
                    double s = 0;
                    for (int i = 0; i < n; i++) for (int j = 0; j < n; j++) if (i != j && together(p, i, j)) s += blk[i * n + j];
                    s /= tot;
                    const double sc = f * s * (1 - s);
                    if (sc > top) { top = sc; ba = a; bb = b; bp = p; }
                }
            }
            if (top > 1e-3 * fmax) {
                yes = v; no = v;
                yes.relate(bp, ba, bb, 1); no.relate(bp, ba, bb, 2);
                yes.close(); no.close();
                used = 'P';
                what = "P:" + to_string(ba) + ":" + to_string(bb) + ":" + to_string(bp);
                return true;
            }
            top = -1;
        }
        // membership bit: facility a inside set t or outside it
        for (int a = 0; a < n; a++) {
            double deg = 0, tot = 0;
            for (int b = 0; b < n; b++) if (b != a) deg += flow(a, b);
            for (int i = 0; i < n; i++) if (!v.x[i * n + a]) tot += max(0.0, Y[(1 + i * n + a) * n1 + (1 + i * n + a)]);
            for (int t = 0; t < (int)sets.size(); t++) {
                int nin = 0, nout = 0;
                double z = 0;
                for (int i = 0; i < n; i++) {
                    if (v.x[i * n + a]) continue;
                    if (in[t][i]) { nin++; z += max(0.0, Y[(1 + i * n + a) * n1 + (1 + i * n + a)]); }
                    else nout++;
                }
                if (!nin || !nout) continue;
                z = tot > 0 ? z / tot : 0.5;
                // a settled bit still splits the node: ranked last, by flow degree
                const double sc = deg * z * (1 - z) + 1e-9 * (1 + deg);
                if (sc > top) { top = sc; ba = a; bb = t; }
            }
        }
        if (ba < 0) return false;
        yes = v; no = v;
        for (int i = 0; i < n; i++) (in[bb][i] ? no : yes).x[i * n + ba] = 1;
        used = 'M';
        what = "M:" + to_string(ba) + ":" + to_string(bb);
        return true;
    }

    void expand(const DNode &v, const DNNWarm *start, int depth, Tally &T, const string &how) {
        if (T.nodes >= T.limit) { T.unfinished++; return; }
        T.nodes++;
        T.deepest = max(T.deepest, depth);
        const bool onpath = !T.opt.empty() && satisfies(v, T.opt);
        T.onpath += onpath;
        double completions = 1;
        vector<pair<int, int>> width;
        for (int i = 0; i < n; i++) {
            int k = 0;
            for (int a = 0; a < n; a++) k += !v.x[i * n + a];
            completions *= k;
            width.push_back({k, i});
        }
        if (v.bad || completions == 0) { T.empty++; return; }
        if (completions <= 5000) {
            sort(width.begin(), width.end());
            vector<int> order, fac(n, -1);
            for (auto &w : width) order.push_back(w.second);
            vector<char> used(n, 0);
            double best = HUGE_VAL;
            enumerate(v, order, 0, fac, used, best);
            T.enumerated++;
            T.best = min(T.best, best);
            cout << "t " << depth << ' ' << how << " enumerated " << best << (onpath ? " *" : "") << endl;
            return;
        }
        DNNWarm state;
        double cpu;
        auto r = bound(v, T.steps, start, &state, &cpu);
        T.bounded++; T.cpu += cpu; T.iters += r.iterations;
        const bool closed = r.status == DNN_FATHOMED || r.lb > cutoff;
        cout << "t " << depth << ' ' << how << ' ' << r.iterations << ' ' << r.lb << ' '
             << (closed ? 1.0 : 1 - (cutoff - r.lb) / T.rootgap) << ' ' << cpu << (onpath ? " *" : "") << endl;
        if (closed) { T.fathomed++; return; }
        if (depth >= T.maxdepth) { T.frontier++; T.frontier_gap += (cutoff - r.lb) / T.rootgap; return; }
        DNode yes(n), no(n);
        char used;
        string what;
        if (!choose(v, state, T.kind, yes, no, used, what)) { T.unfinished++; return; }
        (used == 'P' ? T.branched_p : T.branched_m)++;
        expand(yes, &state, depth + 1, T, what + ":y");
        expand(no, &state, depth + 1, T, what + ":n");
    }

    void tree(char kind, int steps, long limit, int maxdepth, const string &optfile) {
        Tally T;
        T.kind = kind; T.steps = steps; T.limit = limit; T.maxdepth = maxdepth;
        if (!optfile.empty()) {
            ifstream f(optfile);
            int a;
            while (f >> a) T.opt.push_back(a);
            check((int)T.opt.size() == n, "Bad optimum file");
            cout << "optimum " << objective(T.opt) << endl;
        }
        // the root itself: continue it on its frozen pool, as every node below is bounded
        DNode v(n);
        DNNWarm state;
        double cpu;
        auto r = bound(v, steps, &root, &state, &cpu);
        T.rootgap = cutoff - r.lb;
        cout << "root " << r.iterations << ' ' << r.lb << ' ' << cpu << endl;
        check(r.lb <= cutoff, "The root is already closed");
        DNode yes(n), no(n);
        char used;
        string what;
        check(choose(v, state, kind, yes, no, used, what), "Nothing to split");
        (used == 'P' ? T.branched_p : T.branched_m)++;
        expand(yes, &state, 1, T, what + ":y");
        expand(no, &state, 1, T, what + ":n");
        cout << "tree " << kind << " steps " << steps << " nodes " << T.nodes << " bounded " << T.bounded
             << " fathomed " << T.fathomed << " enumerated " << T.enumerated << " empty " << T.empty
             << " branched_p " << T.branched_p << " branched_m " << T.branched_m << " deepest " << T.deepest
             << " onpath " << T.onpath << " frontier " << T.frontier << " frontier_gap_sum " << T.frontier_gap
             << " unfinished " << T.unfinished << " iters " << T.iters << " cpu " << T.cpu
             << " best " << T.best << endl;
    }
};

int main(int argc, char **argv) {
    try {
        check(argc == 6, "Expected problem.dat root.state cutoff clusters.txt sets.txt");
        dnn_set_blas_threads(1);
        unique_ptr<QAP> q(readQAPLIB(argv[1]));
        check(q != nullptr, "Problem missing");
        symmetrize_QAP(q.get());
        Trial t;
        t.q = q.get(); t.cutoff = stod(argv[3]);
        t.load(argv[2]);
        t.geometry(argv[4], argv[5]);
        cout << setprecision(17);
        string s;
        while (getline(cin, s)) {
            istringstream line(s);
            string cmd, tag;
            int steps;
            if (!(line >> cmd) || cmd[0] == '#') continue;
            if (cmd == "dump") {
                check(bool(line >> tag), "dump FILE");
                t.dump(tag);
            } else if (cmd == "node") {
                check(bool(line >> tag >> steps), "node TAG STEPS TOKEN...");
                vector<string> tokens;
                string x;
                while (line >> x) tokens.push_back(x);
                t.node(tag, steps, tokens);
            } else if (cmd == "line") {
                string side;
                int idx;
                check((line >> tag >> steps >> side >> idx) && (side == "r" || side == "c"), "line TAG STEPS r|c INDEX");
                t.line(tag, steps, side == "r", idx);
            } else if (cmd == "tree") {
                long limit;
                int maxdepth;
                string optfile;
                check((line >> tag >> steps >> limit >> maxdepth) && (tag == "M" || tag == "P"), "tree M|P STEPS MAXNODES MAXDEPTH [OPT]");
                line >> optfile;
                t.tree(tag[0], steps, limit, maxdepth, optfile);
            } else check(false, "Unknown request");
        }
    } catch (const exception &e) {
        cerr << e.what() << endl;
        return 1;
    }
}
