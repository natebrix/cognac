// stable.cpp: what a swap-optimality cut leaves inside a child (data only, no bound).
//
// A child r:a of the root holds the permutations with facility a at location r. A swap cut of
// that child removes every permutation that some exchange with location r improves. The child
// can be fathomed by a bound with gap G only if what remains costs more than G above the
// cutoff. This program searches for cheap permutations that remain ("r-stable": no exchange of
// location r with another location lowers the cost) and for the child's cheapest permutation
// of any kind. Both are witnesses: upper bounds on the two minima, proof of nothing.
//
//   stable INSTANCE.dat SOLUTION.sln R [MOVES [RUNS [SEED [FACILITIES]]]]
//
// One line per facility a: the best cost found in child R:a, and the best R-stable cost found,
// as excess over the reference in units of 1e-4 % (and the Hamming distance to the reference).
// The witnesses themselves go to stderr: PERM a mode cost p[0..n-1] (0-based; mode 1 = R-stable).
// Simulated annealing on f + lambda * V, V = the largest improvement an exchange with R offers.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <vector>
using namespace std;
typedef long long ll;

static int n;
static vector<ll> A, B;          // A[i*n+j] between locations, B[a*n+b] between facilities
static inline ll a_(int i, int j) { return A[i * n + j]; }
static inline ll b_(int i, int j) { return B[i * n + j]; }

static ll cost(const vector<int>& p) {
    ll f = 0;
    for (int i = 0; i < n; i++)
        for (int j = 0; j < n; j++) f += a_(i, j) * b_(p[i], p[j]);
    return f;
}

// one term of the exchange (r s): location k holding facility fk
static inline ll term(int r, int s, int pr, int ps, int k, int fk) {
    return (a_(k, r) - a_(k, s)) * (b_(fk, ps) - b_(fk, pr)) +
           (a_(r, k) - a_(s, k)) * (b_(ps, fk) - b_(pr, fk));
}

// cost(p with locations r, s exchanged) - cost(p)
static ll delta(const vector<int>& p, int r, int s) {
    int pr = p[r], ps = p[s];
    ll d = (a_(r, r) - a_(s, s)) * (b_(ps, ps) - b_(pr, pr)) +
           (a_(r, s) - a_(s, r)) * (b_(ps, pr) - b_(pr, ps));
    for (int k = 0; k < n; k++)
        if (k != r && k != s) d += term(r, s, pr, ps, k, p[k]);
    return d;
}

struct Search {
    int R;
    vector<int> p;
    vector<ll> d;                 // d[s] = delta(p, R, s)
    ll f;
    mt19937_64 rng;

    ll viol(const vector<ll>& dd) const {
        ll m = 0;
        for (int s = 0; s < n; s++)
            if (s != R && dd[s] < m) m = dd[s];
        return -m;
    }
    void reset(const vector<int>& q) {
        p = q;
        f = cost(p);
        d.assign(n, 0);
        for (int s = 0; s < n; s++)
            if (s != R) d[s] = delta(p, R, s);
    }
    // the exchange deltas of R after locations u, v (neither is R) are exchanged
    void after(int u, int v, vector<ll>& dd) {
        int pu = p[u], pv = p[v], pr = p[R];
        for (int s = 0; s < n; s++) {
            if (s == R || s == u || s == v) continue;
            int ps = p[s];
            dd[s] = d[s] + term(R, s, pr, ps, u, pv) + term(R, s, pr, ps, v, pu) -
                    term(R, s, pr, ps, u, pu) - term(R, s, pr, ps, v, pv);
        }
        swap(p[u], p[v]);
        dd[u] = delta(p, R, u);
        dd[v] = delta(p, R, v);
        swap(p[u], p[v]);
    }
};

int main(int argc, char** argv) {
    if (argc < 4) { fprintf(stderr, "usage: stable INSTANCE.dat SOLUTION.sln R [MOVES [RUNS [SEED [FACILITIES]]]]\n"); return 2; }
    FILE* fi = fopen(argv[1], "r");
    if (!fi || fscanf(fi, "%d", &n) != 1) { fprintf(stderr, "cannot read %s\n", argv[1]); return 1; }
    A.resize(n * n); B.resize(n * n);
    for (auto& x : A) if (fscanf(fi, "%lld", &x) != 1) return 1;
    for (auto& x : B) if (fscanf(fi, "%lld", &x) != 1) return 1;
    fclose(fi);
    FILE* fs = fopen(argv[2], "r");
    int n2; ll ref;
    if (!fs || fscanf(fs, "%d %lld", &n2, &ref) != 2 || n2 != n) { fprintf(stderr, "cannot read %s\n", argv[2]); return 1; }
    vector<int> best(n);
    for (auto& x : best) { if (fscanf(fs, "%d", &x) != 1) return 1; x--; }
    fclose(fs);
    if (cost(best) != ref) { fprintf(stderr, "the solution does not have the stated cost\n"); return 1; }
    int R = atoi(argv[3]);
    ll moves = argc > 4 ? atoll(argv[4]) : 2000000;
    int runs = argc > 5 ? atoi(argv[5]) : 3;
    unsigned seed = argc > 6 ? atoi(argv[6]) : 1;
    vector<char> want(n, argc <= 7);                 // optional: only these facilities, e.g. 3,19,20
    if (argc > 7)
        for (char* t = strtok(argv[7], ","); t; t = strtok(nullptr, ",")) want[atoi(t)] = 1;

    Search S; S.R = R; S.rng.seed(seed);
    // self-check of the incremental deltas
    {
        S.reset(best);
        vector<ll> dd(n, 0);
        uniform_int_distribution<int> U(0, n - 1);
        for (int t = 0; t < 200; t++) {
            int u = U(S.rng), v = U(S.rng);
            if (u == v || u == R || v == R) continue;
            S.after(u, v, dd);
            ll df = delta(S.p, u, v);
            swap(S.p[u], S.p[v]);
            S.f += df;
            for (int s = 0; s < n; s++)
                if (s != R && dd[s] != delta(S.p, R, s)) { fprintf(stderr, "delta update is wrong\n"); return 1; }
            S.d = dd;
            if (S.f != cost(S.p)) { fprintf(stderr, "cost update is wrong\n"); return 1; }
        }
    }
    printf("# %s location %d: reference %lld holds facility %d there; %lld moves x %d runs per mode\n",
           argv[1], R, ref, best[R], moves, runs);
    printf("# a  child_min_excess_e-4pct  hamming  stable_min_excess_e-4pct  hamming\n");
    vector<ll> dd(n);
    uniform_int_distribution<int> U(0, n - 1);
    uniform_real_distribution<double> U01(0, 1);
    for (int a = 0; a < n; a++) {
        if (!want[a]) continue;
        vector<int> start = best;
        int at = find(start.begin(), start.end(), a) - start.begin();
        swap(start[R], start[at]);
        ll bestf[2] = {-1, -1};
        int ham[2] = {0, 0};
        vector<int> bestp[2];
        auto record = [&](int mode) {
            if (bestf[mode] < 0 || S.f < bestf[mode]) {
                bestf[mode] = S.f;
                bestp[mode] = S.p;
                int h = 0;
                for (int i = 0; i < n; i++) h += S.p[i] != best[i];
                ham[mode] = h;
            }
        };
        for (int mode = 0; mode < 2; mode++) {       // 0: any permutation of the child; 1: R-stable
            double lambda = mode ? 4.0 : 0.0;
            for (int run = 0; run < runs; run++) {
                S.reset(start);
                ll V = S.viol(S.d);
                if (!mode || V == 0) record(mode);
                double T0 = 5e4 * pow(4.0, run), T1 = 2e3;
                for (ll it = 0; it < moves; it++) {
                    double T = T0 * pow(T1 / T0, double(it) / moves);
                    int u = U(S.rng), v = U(S.rng);
                    if (u == v || u == R || v == R) continue;
                    ll df = delta(S.p, u, v);
                    ll V2 = V;
                    if (mode) { S.after(u, v, dd); V2 = S.viol(dd); }
                    double dg = df + lambda * double(V2 - V);
                    if (dg <= 0 || U01(S.rng) < exp(-dg / T)) {
                        if (!mode) S.after(u, v, dd);
                        swap(S.p[u], S.p[v]);
                        S.f += df; S.d = dd; V = mode ? V2 : S.viol(dd);
                        if (!mode || V == 0) record(mode);
                    }
                }
                // descent to a local minimum of the mode's feasible set
                bool moved = true;
                while (moved) {
                    moved = false;
                    for (int u = 0; u < n && !moved; u++)
                        for (int v = u + 1; v < n && !moved; v++) {
                            if (u == R || v == R) continue;
                            ll df = delta(S.p, u, v);
                            if (df >= 0) continue;
                            S.after(u, v, dd);
                            ll V2 = S.viol(dd);
                            if (mode && V2 > V) continue;
                            swap(S.p[u], S.p[v]);
                            S.f += df; S.d = dd; V = V2;
                            if (!mode || V == 0) record(mode);
                            moved = true;
                        }
                }
            }
        }
        auto ex = [&](ll f) { return f < 0 ? -1.0 : 1e6 * double(f - ref) / double(ref); };
        printf("%2d %10.0f %3d %10.0f %3d\n", a, ex(bestf[0]), ham[0], ex(bestf[1]), ham[1]);
        for (int mode = 0; mode < 2; mode++) {       // the witnesses, 0-based, on stderr
            if (bestf[mode] < 0) continue;
            fprintf(stderr, "PERM %d %d %lld", a, mode, bestf[mode]);
            for (int x : bestp[mode]) fprintf(stderr, " %d", x);
            fprintf(stderr, "\n");
        }
        fflush(stdout);
    }
    return 0;
}
