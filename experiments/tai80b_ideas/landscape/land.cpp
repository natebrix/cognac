// land.cpp: the near-optimal landscape of a clustered QAP at the level of cluster membership.
//
//   cost(p) = sum_{i,j} A[i][j] * B[p[i]][p[j]],  p[i] = facility at location i (0-based),
//   A = first matrix of the .dat (distances), B = second (flows).
//
// A membership signature is the map facility -> cluster of its location. Cluster sizes are
// fixed, so two signatures differ on at least two facilities (Hamming distance >= 2).
//
//   land selftest DAT CL REF
//   land enum     DAT CL REF OUT [gapPct]      exhaustive Hamming 2, 3, 4 around REF
//   land tabu     DAT CL REF OUT itersForced itersPair nGlobal itersGlobal recPct seed [firstFacility]
//   land compose  DAT CL REF OUT atoms.txt G kmax nsamp seed
//   land ils      DAT CL REF OUT nearIters walkPct nGlobal itersGlobal accPct recPct seed
//   land within   DAT CL REF nrand nstarts seed    the reference membership held fixed
//
// Every cost reported for a signature is an upper bound on that signature's optimum
// (a heuristic within-cluster arrangement), so every count "within x" is a lower bound.
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <string>
#include <unordered_map>
#include <vector>
using namespace std;
typedef long long ll;
typedef unsigned long long ull;

static int n, K;
static vector<ll> A, B;
static vector<int> cl;          // cluster of each location
static vector<vector<int>> mem; // locations of each cluster
static vector<int> refp, rpos, fc; // reference: facility at location, location of facility, cluster of facility
static ll refcost;
static vector<ull> Z;           // zobrist [facility*K + cluster]
#define AA(i, j) A[(size_t)(i) * n + (j)]
#define BB(i, j) B[(size_t)(i) * n + (j)]

struct Rng {
  ull s;
  ull next() {
    ull z = (s += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
  }
  int below(int m) { return (int)(next() % (ull)m); }
  double uni() { return (next() >> 11) * (1.0 / 9007199254740992.0); }
};

static vector<ll> readnums(const char *f) {
  FILE *fp = fopen(f, "r");
  if (!fp) { fprintf(stderr, "cannot open %s\n", f); exit(1); }
  vector<ll> v; ll x;
  while (fscanf(fp, "%lld", &x) == 1) v.push_back(x);
  fclose(fp);
  return v;
}

static ll costof(const vector<int> &p) {
  ll c = 0;
  for (int i = 0; i < n; i++) for (int j = 0; j < n; j++) c += AA(i, j) * BB(p[i], p[j]);
  return c;
}

static void load(const char *dat, const char *clf, const char *reff) {
  vector<ll> v = readnums(dat);
  n = (int)v[0];
  assert((int)v.size() >= 1 + 2 * n * n);
  A.assign(v.begin() + 1, v.begin() + 1 + n * n);
  B.assign(v.begin() + 1 + n * n, v.begin() + 1 + 2 * n * n);
  vector<ll> c = readnums(clf), r = readnums(reff);
  assert((int)c.size() == n && (int)r.size() == n);
  cl.assign(c.begin(), c.end());
  K = *max_element(cl.begin(), cl.end()) + 1;
  mem.assign(K, {});
  for (int i = 0; i < n; i++) mem[cl[i]].push_back(i);
  refp.assign(r.begin(), r.end());
  rpos.assign(n, -1);
  for (int i = 0; i < n; i++) rpos[refp[i]] = i;
  fc.resize(n);
  for (int f = 0; f < n; f++) fc[f] = cl[rpos[f]];
  refcost = costof(refp);
  Rng g{12345};
  Z.resize((size_t)n * K);
  for (auto &z : Z) z = g.next();
}

// The current permutation with the cost change of every swap (Taillard's O(1) update).
// lite: only within-cluster pairs are kept up to date (enough for a fixed membership).
struct Search {
  vector<int> p, pos;
  ll cost;
  ull sig;
  vector<ll> d; // d[i*n+j], i<j
  vector<ll> u, v, u2, v2;
  bool lite;
  ll fulld(int i, int j) const {
    int pi = p[i], pj = p[j];
    ll s = (AA(i, i) - AA(j, j)) * (BB(pj, pj) - BB(pi, pi)) + (AA(i, j) - AA(j, i)) * (BB(pj, pi) - BB(pi, pj));
    for (int k = 0; k < n; k++) {
      if (k == i || k == j) continue;
      int pk = p[k];
      s += (AA(k, i) - AA(k, j)) * (BB(pk, pj) - BB(pk, pi)) + (AA(i, k) - AA(j, k)) * (BB(pj, pk) - BB(pi, pk));
    }
    return s;
  }
  void init(const vector<int> &q, bool lite_, ll knowncost = -1) {
    lite = lite_;
    p = q;
    pos.assign(n, 0);
    for (int i = 0; i < n; i++) pos[p[i]] = i;
    cost = knowncost >= 0 ? knowncost : costof(p);
    sig = 0;
    for (int i = 0; i < n; i++) sig ^= Z[(size_t)p[i] * K + cl[i]];
    d.assign((size_t)n * n, 0);
    u.resize(n); v.resize(n); u2.resize(n); v2.resize(n);
    for (int i = 0; i < n; i++)
      for (int j = i + 1; j < n; j++)
        if (!lite || cl[i] == cl[j]) d[(size_t)i * n + j] = fulld(i, j);
  }
  ll delta(int i, int j) const {
    if (i > j) swap(i, j);
    if (lite && cl[i] != cl[j]) return fulld(i, j);
    return d[(size_t)i * n + j];
  }
  void apply(int r, int s) {
    if (r > s) swap(r, s);
    cost += delta(r, s);
    int fr = p[r], fs = p[s];
    if (cl[r] != cl[s])
      sig ^= Z[(size_t)fr * K + cl[r]] ^ Z[(size_t)fr * K + cl[s]] ^ Z[(size_t)fs * K + cl[s]] ^ Z[(size_t)fs * K + cl[r]];
    p[r] = fs; p[s] = fr; pos[fs] = r; pos[fr] = s;
    int pr = p[r], ps = p[s];
    for (int i = 0; i < n; i++) {
      int pi = p[i];
      u[i] = AA(r, i) - AA(s, i);
      v[i] = BB(ps, pi) - BB(pr, pi);
      u2[i] = AA(i, r) - AA(i, s);
      v2[i] = BB(pi, ps) - BB(pi, pr);
    }
    if (!lite) {
      for (int i = 0; i < n; i++) {
        ll *di = &d[(size_t)i * n];
        ll ui = u[i], vi = v[i], u2i = u2[i], v2i = v2[i];
        for (int j = i + 1; j < n; j++) di[j] += (ui - u[j]) * (vi - v[j]) + (u2i - u2[j]) * (v2i - v2[j]);
      }
      for (int k = 0; k < n; k++) {
        if (k != r && k != s) {
          d[(size_t)min(k, r) * n + max(k, r)] = fulld(min(k, r), max(k, r));
          d[(size_t)min(k, s) * n + max(k, s)] = fulld(min(k, s), max(k, s));
        }
      }
      d[(size_t)r * n + s] = fulld(r, s);
    } else {
      for (int c = 0; c < K; c++) {
        const vector<int> &m = mem[c];
        int sz = (int)m.size();
        for (int x = 0; x < sz; x++) {
          int i = m[x];
          for (int y = x + 1; y < sz; y++) {
            int j = m[y];
            if (i == r || i == s || j == r || j == s) d[(size_t)i * n + j] = fulld(i, j);
            else d[(size_t)i * n + j] += (u[i] - u[j]) * (v[i] - v[j]) + (u2[i] - u2[j]) * (v2[i] - v2[j]);
          }
        }
      }
    }
  }
  // best-improvement descent over within-cluster swaps (membership unchanged)
  void descend() {
    for (;;) {
      ll best = 0; int bi = -1, bj = -1;
      for (int c = 0; c < K; c++) {
        const vector<int> &m = mem[c];
        int sz = (int)m.size();
        for (int x = 0; x < sz; x++)
          for (int y = x + 1; y < sz; y++) {
            ll dd = d[(size_t)m[x] * n + m[y]];
            if (dd < best) { best = dd; bi = m[x]; bj = m[y]; }
          }
      }
      if (bi < 0) return;
      apply(bi, bj);
    }
  }
  int hamming() const {
    int h = 0;
    for (int f = 0; f < n; f++) h += cl[pos[f]] != fc[f];
    return h;
  }
};

// Constraints on moves: 0 none, 1 within-cluster only, 2 facility a stays in cluster k,
// 3 facilities a and b stay in one cluster, 4 a and b stay in different clusters.
struct Cons { int type, a, b, k; };
static inline bool allowed(const Search &S, const Cons &c, int i, int j) {
  switch (c.type) {
  case 0: return true;
  case 1: return cl[i] == cl[j];
  case 2:
    if (S.p[i] == c.a) return cl[j] == c.k;
    if (S.p[j] == c.a) return cl[i] == c.k;
    return true;
  default: {
    int pa = S.pos[c.a], pb = S.pos[c.b];
    if (i != pa && j != pa && i != pb && j != pb) return true;
    int na = pa == i ? j : pa == j ? i : pa, nb = pb == i ? j : pb == j ? i : pb;
    bool same = cl[na] == cl[nb];
    return c.type == 3 ? same : !same;
  }
  }
}

// One record per signature: the best cost seen and its permutation.
struct Rec { ll cost; uint8_t p[104]; };
struct Recorder {
  unordered_map<ull, Rec> map;
  ll thr;
  size_t cap;
  void see(const Search &S) {
    if (S.cost > thr) return;
    auto it = map.find(S.sig);
    if (it == map.end()) {
      Rec r; r.cost = S.cost;
      for (int i = 0; i < n; i++) r.p[i] = (uint8_t)S.p[i];
      map.emplace(S.sig, r);
      if (map.size() > cap) shrink();
    } else if (S.cost < it->second.cost) {
      it->second.cost = S.cost;
      for (int i = 0; i < n; i++) it->second.p[i] = (uint8_t)S.p[i];
    }
  }
  void shrink() { // keep the better half
    vector<ll> c; c.reserve(map.size());
    for (auto &kv : map) c.push_back(kv.second.cost);
    nth_element(c.begin(), c.begin() + c.size() / 2, c.end());
    thr = c[c.size() / 2];
    for (auto it = map.begin(); it != map.end();) it = it->second.cost > thr ? map.erase(it) : next(it);
    fprintf(stderr, "recorder full: threshold lowered to %lld (%.3f%%)\n", thr, 100.0 * (thr - refcost) / refcost);
  }
};

static ll bestever;
static vector<int> besteverp;
static void note(const Search &S) {
  if (S.cost < bestever) { bestever = S.cost; besteverp = S.p; }
}

// Robust tabu search (Taillard 1991) under a move constraint. Returns the best cost; bestp gets its permutation.
static ll tabu(Search &S, long iters, const Cons &c, Rng &g, int tlo, int thi, Recorder *rec, vector<int> &bestp) {
  vector<long> tl((size_t)n * n, -1);
  ll best = S.cost;
  bestp = S.p;
  for (long it = 0; it < iters; it++) {
    ll bd = 0; int bi = -1, bj = -1; bool have = false;
    for (int i = 0; i < n; i++) {
      const ll *di = &S.d[(size_t)i * n];
      int pi = S.p[i];
      for (int j = i + 1; j < n; j++) {
        if (c.type == 1 && cl[i] != cl[j]) continue;
        ll dd = di[j];
        if (have && dd >= bd) continue;
        if (c.type >= 2 && !allowed(S, c, i, j)) continue;
        bool tb = tl[(size_t)i * n + S.p[j]] >= it && tl[(size_t)j * n + pi] >= it;
        if (tb && S.cost + dd >= best) continue;
        bd = dd; bi = i; bj = j; have = true;
      }
    }
    if (!have) { // everything tabu: any allowed move
      for (int tries = 0; tries < 1000 && !have; tries++) {
        int i = g.below(n), j = g.below(n);
        if (i == j) continue;
        if (i > j) swap(i, j);
        if (c.type == 1 && cl[i] != cl[j]) continue;
        if (c.type >= 2 && !allowed(S, c, i, j)) continue;
        bi = i; bj = j; have = true;
      }
      if (!have) break;
    }
    int fi = S.p[bi], fj = S.p[bj];
    S.apply(bi, bj);
    tl[(size_t)bi * n + fi] = it + tlo + g.below(thi - tlo + 1);
    tl[(size_t)bj * n + fj] = it + tlo + g.below(thi - tlo + 1);
    if (S.cost < best) { best = S.cost; bestp = S.p; }
    if (rec) rec->see(S);
  }
  if (best < bestever) { bestever = best; besteverp = bestp; }
  return best;
}

// Within-cluster polish of a permutation: descent, then a short within-cluster tabu search.
static ll polish(vector<int> &p, long iters, Rng &g) {
  Search S;
  S.init(p, true);
  S.descend();
  ll best = S.cost;
  p = S.p;
  if (iters > 0) {
    // the tabu loop reads d for within pairs only when c.type==1, so lite is enough
    vector<int> bp;
    ll b = tabu(S, iters, Cons{1, 0, 0, 0}, g, 4, 10, nullptr, bp);
    if (b < best) { best = b; p = bp; }
  }
  return best;
}

static void writeperm(FILE *f, const vector<int> &p) {
  for (int i = 0; i < n; i++) fprintf(f, "%d%c", p[i], i + 1 < n ? ' ' : '\n');
}
static void savebest(const string &out) {
  if (bestever < refcost) {
    FILE *f = fopen((out + ".IMPROVED").c_str(), "w");
    fprintf(f, "%lld\n", bestever);
    writeperm(f, besteverp);
    fclose(f);
    printf("*** IMPROVED on the reference: %lld (reference %lld), written to %s.IMPROVED\n", bestever, refcost, out.c_str());
  } else
    printf("nothing below the reference %lld\n", refcost);
}

static const double PCT[] = {0.05, 0.1, 0.25, 0.5, 1.0, 2.0};
static const int NP = 6;

// The heaviest flow pairs (B[a][b]+B[b][a]).
struct FPair { int a, b; ll w; };
static vector<FPair> toppairs(int m) {
  vector<FPair> v;
  for (int a = 0; a < n; a++) for (int b = a + 1; b < n; b++) v.push_back({a, b, BB(a, b) + BB(b, a)});
  sort(v.begin(), v.end(), [](const FPair &x, const FPair &y) { return x.w > y.w; });
  v.resize(min<size_t>(m, v.size()));
  return v;
}

// ---------------------------------------------------------------- enum
struct Enum {
  Search base;
  vector<double> thr; // excess thresholds
  vector<vector<ll>> cnt; // [d][threshold]
  vector<ll> tot;
  vector<ll> fmin; // [a*K+k] best cost with a in cluster k
  vector<FPair> tp;
  vector<ll> pmin; // best cost with the pair's status flipped
  vector<vector<int>> pairsOf;
  ll minex[8];
  double polishThr; // signatures within this after descent get 100 within-cluster tabu moves as well
  Rng g{4242};
  Search T;
  vector<int> bp;
  void setup(double gapPct) {
    polishThr = 0.0125 * refcost;
    base.init(refp, true, refcost);
    base.descend();
    if (base.cost < refcost) printf("reference is not a within-cluster 2-swap optimum: %lld\n", base.cost);
    for (int t = 0; t < NP; t++) thr.push_back(PCT[t] / 100 * refcost);
    if (gapPct > 0) thr.push_back(gapPct / 100 * refcost);
    cnt.assign(8, vector<ll>(thr.size(), 0));
    tot.assign(8, 0);
    fmin.assign((size_t)n * K, -1);
    tp = toppairs(100);
    pmin.assign(tp.size(), -1);
    pairsOf.assign(n, {});
    for (size_t t = 0; t < tp.size(); t++) { pairsOf[tp[t].a].push_back((int)t); pairsOf[tp[t].b].push_back((int)t); }
    for (int d = 0; d < 8; d++) minex[d] = -1;
  }
  // S: base with the cross-cluster moves applied; moved: the facilities that changed cluster
  ll eval(Search &S, int d, const int *moved, int nm) {
    S.descend();
    note(S);
    ll cost = S.cost;
    if (cost - refcost <= polishThr) { // a better arrangement for the signatures that matter most
      T = S;
      cost = min(cost, tabu(T, 100, Cons{1, 0, 0, 0}, g, 4, 10, nullptr, bp));
    }
    ll ex = cost - refcost;
    tot[d]++;
    if (minex[d] < 0 || ex < minex[d]) minex[d] = ex;
    for (size_t t = 0; t < thr.size(); t++) if (ex <= thr[t]) cnt[d][t]++;
    for (int x = 0; x < nm; x++) {
      int a = moved[x], k = cl[S.pos[a]];
      ll &m = fmin[(size_t)a * K + k];
      if (m < 0 || cost < m) m = cost;
      for (int t : pairsOf[a]) {
        bool was = fc[tp[t].a] == fc[tp[t].b], is = cl[S.pos[tp[t].a]] == cl[S.pos[tp[t].b]];
        if (was != is && (pmin[t] < 0 || cost < pmin[t])) pmin[t] = cost;
      }
    }
    return ex;
  }
};

static int cmd_enum(int argc, char **argv) {
  string out = argv[5];
  double gapPct = argc > 6 ? atof(argv[6]) : 0;
  Enum E;
  E.setup(gapPct);
  Rng g{777};
  clock_t t0 = clock();
  // Hamming 2: every swap of two facilities of different clusters
  struct Sw { int x, y; ll ex; };
  vector<Sw> sw;
  Search S;
  FILE *fa = fopen((out + ".atoms").c_str(), "w");
  for (int x = 0; x < n; x++)
    for (int y = x + 1; y < n; y++) {
      if (fc[x] == fc[y]) continue;
      S = E.base;
      S.apply(rpos[x], rpos[y]);
      int mv[2] = {x, y};
      ll ex = E.eval(S, 2, mv, 2);
      // a stronger arrangement for the atom itself
      vector<int> p = S.p;
      ll c2 = polish(p, 300, g);
      if (c2 - refcost < ex) {
        ex = c2 - refcost;
        ll &m1 = E.fmin[(size_t)x * K + fc[y]], &m2 = E.fmin[(size_t)y * K + fc[x]];
        m1 = min(m1, c2); m2 = min(m2, c2);
      }
      sw.push_back({x, y, ex});
      fprintf(fa, "%d %d %lld\n", x, y, ex);
    }
  fclose(fa);
  printf("Hamming 2: %zu signatures, %.1f s\n", sw.size(), double(clock() - t0) / CLOCKS_PER_SEC);
  fflush(stdout);
  // Hamming 3: x -> cluster(y) -> cluster(z) -> cluster(x), three distinct clusters, both directions
  Search S1;
  for (int x = 0; x < n; x++)
    for (int y = x + 1; y < n; y++) {
      if (fc[x] == fc[y]) continue;
      for (int z = y + 1; z < n; z++) {
        if (fc[z] == fc[x] || fc[z] == fc[y]) continue;
        int mv[3] = {x, y, z};
        S = E.base; S.apply(rpos[x], rpos[y]); S.apply(rpos[x], rpos[z]);
        E.eval(S, 3, mv, 3);
        S = E.base; S.apply(rpos[x], rpos[z]); S.apply(rpos[x], rpos[y]);
        E.eval(S, 3, mv, 3);
      }
    }
  printf("Hamming 3: %lld signatures, %.1f s\n", E.tot[3], double(clock() - t0) / CLOCKS_PER_SEC);
  fflush(stdout);
  // Hamming 4, two disjoint swaps (the same signature arises twice when both swaps join one cluster pair)
  ll addsum = 0, addn = 0; double addabs = 0;
  for (size_t s = 0; s < sw.size(); s++) {
    S1 = E.base;
    S1.apply(rpos[sw[s].x], rpos[sw[s].y]);
    for (size_t t = s + 1; t < sw.size(); t++) {
      int x1 = sw[s].x, y1 = sw[s].y, x2 = sw[t].x, y2 = sw[t].y;
      if (x1 == x2 || x1 == y2 || y1 == x2 || y1 == y2) continue;
      if (fc[x1] == fc[x2] && fc[y1] == fc[y2]) { if ((x1 < x2) != (y1 < y2)) continue; }
      else if (fc[x1] == fc[y2] && fc[y1] == fc[x2]) { if ((x1 < y2) != (y1 < x2)) continue; }
      S = S1;
      S.apply(rpos[x2], rpos[y2]);
      int mv[4] = {x1, y1, x2, y2};
      ll ex = E.eval(S, 4, mv, 4);
      if (sw[s].ex + sw[t].ex <= 2 * E.thr[NP - 1]) { addsum += ex - sw[s].ex - sw[t].ex; addabs += fabs(double(ex - sw[s].ex - sw[t].ex)); addn++; }
    }
  }
  ll n4a = E.tot[4];
  printf("Hamming 4 (two swaps): %lld signatures, %.1f s\n", n4a, double(clock() - t0) / CLOCKS_PER_SEC);
  if (addn) printf("  additivity over %lld swap pairs with summed excess <= 4%%: mean (joint - sum) %.0f, mean |joint - sum| %.0f\n", addn, double(addsum) / addn, addabs / addn);
  fflush(stdout);
  // Hamming 4, a cycle through four distinct clusters: x1->c(x2), x2->c(x3), x3->c(x4), x4->c(x1)
  Search S2;
  for (int x1 = 0; x1 < n; x1++)
    for (int x2 = 0; x2 < n; x2++) {
      if (fc[x2] <= fc[x1]) continue; // x1 lies in the lowest cluster of the cycle
      S1 = E.base; S1.apply(rpos[x1], rpos[x2]);
      for (int x3 = 0; x3 < n; x3++) {
        if (fc[x3] <= fc[x1] || fc[x3] == fc[x2]) continue;
        S2 = S1; S2.apply(rpos[x1], rpos[x3]);
        for (int x4 = 0; x4 < n; x4++) {
          if (fc[x4] <= fc[x1] || fc[x4] == fc[x2] || fc[x4] == fc[x3]) continue;
          S = S2; S.apply(rpos[x1], rpos[x4]);
          int mv[4] = {x1, x2, x3, x4};
          E.eval(S, 4, mv, 4);
        }
      }
    }
  printf("Hamming 4 (four-cycles): %lld signatures, %.1f s\n", E.tot[4] - n4a, double(clock() - t0) / CLOCKS_PER_SEC);
  printf("\nsignatures within 1.25%% after the descent were polished by 100 within-cluster tabu moves; counts at 2%% and at a gap above 1%% use the descent only\n");
  printf("thresholds (%% of reference):");
  for (int t = 0; t < NP; t++) printf(" %g", PCT[t]);
  if (gapPct > 0) printf(" gap=%g", gapPct);
  printf("\n");
  for (int d = 2; d <= 4; d++) {
    printf("ENUM d=%d total %lld minexcess %lld within:", d, E.tot[d], E.minex[d]);
    for (size_t t = 0; t < E.thr.size(); t++) printf(" %lld", E.cnt[d][t]);
    printf("\n");
  }
  FILE *f = fopen((out + ".fmin").c_str(), "w");
  for (int a = 0; a < n; a++) {
    for (int k = 0; k < K; k++) fprintf(f, "%lld%c", k == fc[a] ? refcost : E.fmin[(size_t)a * K + k], k + 1 < K ? ' ' : '\n');
  }
  fclose(f);
  f = fopen((out + ".pmin").c_str(), "w");
  for (size_t t = 0; t < E.tp.size(); t++)
    fprintf(f, "%d %d %lld %d %lld\n", E.tp[t].a, E.tp[t].b, E.tp[t].w, fc[E.tp[t].a] == fc[E.tp[t].b], E.pmin[t]);
  fclose(f);
  savebest(out);
  return 0;
}

// ---------------------------------------------------------------- tabu
static int cmd_tabu(int argc, char **argv) {
  if (argc < 12) { fprintf(stderr, "tabu: arguments\n"); return 1; }
  string out = argv[5];
  long itF = atol(argv[6]), itP = atol(argv[7]);
  int nG = atoi(argv[8]);
  long itG = atol(argv[9]);
  double recPct = atof(argv[10]);
  Rng g{(ull)atoll(argv[11])};
  Recorder rec;
  rec.thr = refcost + (ll)(recPct / 100 * refcost);
  rec.cap = 3000000;
  int tlo = (int)(0.9 * n), thi = (int)(1.1 * n);
  Search base;
  base.init(refp, false, refcost);
  clock_t t0 = clock();
  vector<int> bp;
  // forced membership: facility a in cluster k
  vector<ll> fmin((size_t)n * K, refcost);
  FILE *fp = fopen((out + ".fperm").c_str(), "w");
  int aStart = argc > 12 ? atoi(argv[12]) : 0; // to resume an interrupted run under another OUT
  if (itF > 0)
    for (int a = aStart; a < n; a++)
      for (int k = 0; k < K; k++) {
        if (k == fc[a]) continue;
        ll bd = 0; int bj = -1;
        for (int j : mem[k]) { ll dd = base.delta(rpos[a], j); if (bj < 0 || dd < bd) { bd = dd; bj = j; } }
        Search S = base;
        S.apply(rpos[a], bj);
        ll c = tabu(S, itF, Cons{2, a, 0, k}, g, tlo, thi, &rec, bp);
        assert(cl[find(bp.begin(), bp.end(), a) - bp.begin()] == k);
        c = polish(bp, 300, g);
        fmin[(size_t)a * K + k] = c;
        fprintf(fp, "%d %d %lld ", a, k, c);
        writeperm(fp, bp);
        fflush(fp);
      }
  fclose(fp);
  FILE *f = fopen((out + ".tfmin").c_str(), "w");
  for (int a = 0; a < n; a++)
    for (int k = 0; k < K; k++) fprintf(f, "%lld%c", fmin[(size_t)a * K + k], k + 1 < K ? ' ' : '\n');
  fclose(f);
  printf("forced (a,k): %.1f s, %zu signatures recorded\n", double(clock() - t0) / CLOCKS_PER_SEC, rec.map.size());
  fflush(stdout);
  // the 100 heaviest flow pairs with their status flipped
  vector<FPair> tp = toppairs(100);
  f = fopen((out + ".tpmin").c_str(), "w");
  if (itP > 0)
    for (auto &t : tp) {
      bool same = fc[t.a] == fc[t.b];
      Cons c{same ? 4 : 3, t.a, t.b, 0};
      // cheapest single swap that flips the status
      ll bd = 0; int bi = -1, bj = -1;
      for (int w = 0; w < 2; w++) {
        int x = w ? t.b : t.a, y = w ? t.a : t.b;
        for (int j = 0; j < n; j++) {
          if (j == rpos[x] || j == rpos[y]) continue;
          bool ok = same ? cl[j] != fc[y] : cl[j] == fc[y];
          if (!ok) continue;
          ll dd = base.delta(rpos[x], j);
          if (bi < 0 || dd < bd) { bd = dd; bi = rpos[x]; bj = j; }
        }
      }
      Search S = base;
      S.apply(bi, bj);
      ll cst = tabu(S, itP, c, g, tlo, thi, &rec, bp);
      int la = find(bp.begin(), bp.end(), t.a) - bp.begin(), lb = find(bp.begin(), bp.end(), t.b) - bp.begin();
      assert((cl[la] == cl[lb]) != same);
      cst = polish(bp, 300, g);
      fprintf(f, "%d %d %lld %d %lld ", t.a, t.b, t.w, (int)same, cst);
      writeperm(f, bp);
      fflush(f);
    }
  fclose(f);
  printf("pairs: %.1f s, %zu signatures recorded\n", double(clock() - t0) / CLOCKS_PER_SEC, rec.map.size());
  fflush(stdout);
  // unconstrained searches from random permutations
  for (int r = 0; r < nG; r++) {
    vector<int> p(n);
    for (int i = 0; i < n; i++) p[i] = i;
    for (int i = n - 1; i > 0; i--) swap(p[i], p[g.below(i + 1)]);
    Search S;
    S.init(p, false);
    ll c = tabu(S, itG, Cons{0, 0, 0, 0}, g, tlo, thi, &rec, bp);
    Search T; T.init(bp, true, c);
    printf("GLOBAL start %d best %lld excess %.4f%% hamming %d\n", r, c, 100.0 * (c - refcost) / refcost, T.hamming());
    fflush(stdout);
  }
  printf("global: %.1f s, %zu signatures recorded (threshold %.3f%%)\n", double(clock() - t0) / CLOCKS_PER_SEC, rec.map.size(), 100.0 * (rec.thr - refcost) / refcost);
  // census: polish every recorded signature within its clusters
  struct Row { ll cost; int ham; ull sig; };
  vector<Row> rows;
  rows.reserve(rec.map.size());
  FILE *fc_ = fopen((out + ".census").c_str(), "w");
  long tabuBudget = rec.map.size() < 400000 ? 200 : 0;
  for (auto &kv : rec.map) {
    vector<int> p(n);
    for (int i = 0; i < n; i++) p[i] = kv.second.p[i];
    ll c = polish(p, tabuBudget, g);
    Search T; T.init(p, true, c);
    assert(T.sig == kv.first);
    note(T);
    int h = T.hamming();
    rows.push_back({c, h, kv.first});
    if (c - refcost <= 0.005 * refcost) { fprintf(fc_, "%lld %d ", c, h); writeperm(fc_, p); }
  }
  fclose(fc_);
  printf("census polish: %.1f s (within-cluster tabu %ld iterations)\n", double(clock() - t0) / CLOCKS_PER_SEC, tabuBudget);
  f = fopen((out + ".censusrows").c_str(), "w");
  for (auto &r : rows) fprintf(f, "%lld %d\n", r.cost, r.ham);
  fclose(f);
  savebest(out);
  return 0;
}

// ---------------------------------------------------------------- compose
// Signatures made of k disjoint cross-cluster swaps ("atoms") that are each within G on their own.
// Importance sampling of atom sets, Horvitz-Thompson weights, each signature divided by the number
// of atom sets that produce it. Estimates the number of distinct such signatures within G.
struct Atom { int x, y; ll ex; };
static vector<char> cheap;
// The number of sets of disjoint cheap swaps that produce the same signature: for each pair of clusters
// {c,c'}, the perfect matchings between the facilities moving c->c' and those moving c'->c (a permanent).
static double countMatchings(const vector<int> &fac, const vector<int> &newc) {
  double tot = 1;
  int m = (int)fac.size();
  for (int c = 0; c < K; c++)
    for (int c2 = c + 1; c2 < K; c2++) {
      vector<int> X, Y;
      for (int i = 0; i < m; i++) {
        if (fc[fac[i]] == c && newc[i] == c2) X.push_back(fac[i]);
        if (fc[fac[i]] == c2 && newc[i] == c) Y.push_back(fac[i]);
      }
      int r = (int)X.size();
      if (r <= 1) continue;
      assert(r == (int)Y.size() && r <= 22);
      vector<double> dp((size_t)1 << r, 0.0);
      dp[0] = 1;
      for (unsigned mask = 0; mask + 1 < (1u << r); mask++) {
        if (dp[mask] == 0) continue;
        int i = __builtin_popcount(mask);
        for (int j = 0; j < r; j++)
          if (!(mask >> j & 1) && cheap[(size_t)X[i] * n + Y[j]]) dp[mask | 1u << j] += dp[mask];
      }
      tot *= dp[(1u << r) - 1];
    }
  return tot;
}

static int cmd_compose(int argc, char **argv) {
  if (argc < 11) { fprintf(stderr, "compose: arguments\n"); return 1; }
  string out = argv[5];
  vector<ll> av = readnums(argv[6]);
  double G = atof(argv[7]);
  int kmax = atoi(argv[8]);
  long ns = atol(argv[9]);
  Rng g{(ull)atoll(argv[10])};
  vector<Atom> at;
  cheap.assign((size_t)n * n, 0);
  for (size_t i = 0; i + 2 < av.size(); i += 3)
    if (av[i + 2] <= G) {
      at.push_back({(int)av[i], (int)av[i + 1], av[i + 2]});
      cheap[(size_t)av[i] * n + av[i + 1]] = cheap[(size_t)av[i + 1] * n + av[i]] = 1;
    }
  int m = (int)at.size();
  printf("COMPOSE G %.0f (%.4f%%): %d atoms (single swaps within G)\n", G, 100 * G / refcost, m);
  Search base;
  base.init(refp, true, refcost);
  Search S;
  double total = m, totalvar = 0;
  printf("k=1 estimate %d (exact)\n", m);
  if (argc > 11 && atoi(argv[11])) { // check of the k=2 estimate: every disjoint pair of atoms
    unordered_map<ull, char> seen;
    for (int s = 0; s < m; s++)
      for (int t = s + 1; t < m; t++) {
        if (at[s].x == at[t].x || at[s].x == at[t].y || at[s].y == at[t].x || at[s].y == at[t].y) continue;
        S = base;
        S.apply(rpos[at[s].x], rpos[at[s].y]);
        S.apply(rpos[at[t].x], rpos[at[t].y]);
        S.descend();
        if (S.cost - refcost <= G) seen[S.sig] = 1;
      }
    printf("k=2 exact count %zu\n", seen.size());
  }
  for (int k = 2; k <= kmax; k++) {
    // tilt: weights exp(-ex/T), T chosen so the tilted mean excess is 0.85 G / k (T at least G/25)
    double target = 0.85 * G / k, lo = G / 25, hi = 1e12;
    auto tmean = [&](double T) {
      double sw = 0, se = 0;
      for (auto &a : at) { double w = exp(-double(a.ex) / T); sw += w; se += w * a.ex; }
      return se / sw;
    };
    double T;
    if (tmean(hi) <= target) T = hi;
    else if (tmean(lo) >= target) T = lo;
    else {
      for (int it = 0; it < 80; it++) { double mid = sqrt(lo * hi); if (tmean(mid) > target) hi = mid; else lo = mid; }
      T = lo;
    }
    vector<double> q(m);
    for (int i = 0; i < m; i++) q[i] = exp(-double(at[i].ex) / T);
    double lfact = 0;
    for (int i = 2; i <= k; i++) lfact += log((double)i);
    double sum = 0, sum2 = 0, sumadd = 0; long hits = 0, disj = 0;
    vector<int> pick(k), fac, newc;
    vector<char> usedf(n);
    for (long s = 0; s < ns; s++) {
      // atoms drawn one at a time among those disjoint from the ones already drawn; an ordered draw
      // has probability prod q_i / (sum of q over the atoms still available), and a set has k! orders
      bool ok = true;
      fill(usedf.begin(), usedf.end(), 0);
      double lq = 0; ll sumex = 0;
      for (int j = 0; j < k && ok; j++) {
        double W = 0;
        for (int i = 0; i < m; i++) if (!usedf[at[i].x] && !usedf[at[i].y]) W += q[i];
        if (W <= 0) { ok = false; break; }
        double r = g.uni() * W, c = 0;
        int ch = -1;
        for (int i = 0; i < m; i++) if (!usedf[at[i].x] && !usedf[at[i].y]) { c += q[i]; ch = i; if (c >= r) break; }
        usedf[at[ch].x] = usedf[at[ch].y] = 1;
        pick[j] = ch; lq += log(q[ch] / W); sumex += at[ch].ex;
      }
      if (!ok) continue;
      disj++;
      S = base;
      for (int j = 0; j < k; j++) S.apply(rpos[at[pick[j]].x], rpos[at[pick[j]].y]);
      S.descend();
      note(S);
      ll ex = S.cost - refcost;
      if (ex > G) continue;
      hits++;
      sumadd += double(ex - sumex);
      fac.clear(); newc.clear();
      for (int j = 0; j < k; j++) {
        fac.push_back(at[pick[j]].x); newc.push_back(fc[at[pick[j]].y]);
        fac.push_back(at[pick[j]].y); newc.push_back(fc[at[pick[j]].x]);
      }
      double mult = countMatchings(fac, newc);
      double w = exp(-lfact - lq) / mult;
      sum += w; sum2 += w * w;
    }
    double est = sum / ns, var = (sum2 / ns - est * est) / ns;
    printf("k=%d hamming %d T %.3g samples %ld disjoint %ld within-G %ld estimate %.4g se %.2g meanInteraction %.0f\n", k, 2 * k, T, ns, disj, hits, est, sqrt(max(var, 0.0)), hits ? sumadd / hits : 0.0);
    fflush(stdout);
    total += est; totalvar += var;
    if (hits == 0 && k > 3) break;
  }
  printf("COMPOSE total G %.0f estimate %.4g se %.2g\n", G, total, sqrt(totalvar));
  savebest(out);
  return 0;
}


// ---------------------------------------------------------------- within
// The reference membership held fixed: how much does the cost vary over within-cluster arrangements?
static int cmd_within(int argc, char **argv) {
  if (argc < 8) { fprintf(stderr, "within: arguments\n"); return 1; }
  long nrand = atol(argv[5]);
  int nstart = atoi(argv[6]);
  Rng g{(ull)atoll(argv[7])};
  auto shuffle_within = [&](vector<int> &p) {
    for (int c = 0; c < K; c++) {
      const vector<int> &m = mem[c];
      for (int i = (int)m.size() - 1; i > 0; i--) swap(p[m[i]], p[m[g.below(i + 1)]]);
    }
  };
  double s = 0, s2 = 0; ll mn = -1, mx = -1;
  vector<int> p;
  for (long r = 0; r < nrand; r++) {
    p = refp; shuffle_within(p);
    ll c = costof(p);
    s += c; s2 += double(c) * c;
    if (mn < 0 || c < mn) mn = c;
    if (c > mx) mx = c;
  }
  double mean = s / nrand, sd = sqrt(max(0.0, s2 / nrand - mean * mean));
  printf("WITHIN random arrangements %ld: mean excess %.0f (%.3f%%) sd %.0f min %lld (%.3f%%) max %lld (%.3f%%)\n", nrand, mean - refcost, 100 * (mean - refcost) / refcost, sd,
         mn - refcost, 100.0 * (mn - refcost) / refcost, mx - refcost, 100.0 * (mx - refcost) / refcost);
  // descents and short tabu from random arrangements
  vector<ll> loc, tab;
  for (int r = 0; r < nstart; r++) {
    p = refp; shuffle_within(p);
    Search S; S.init(p, true); S.descend();
    loc.push_back(S.cost - refcost);
    note(S);
    vector<int> q = S.p;
    tab.push_back(polish(q, 500, g) - refcost);
  }
  sort(loc.begin(), loc.end()); sort(tab.begin(), tab.end());
  auto zeros = [](const vector<ll> &v) { return (int)count(v.begin(), v.end(), 0); };
  printf("WITHIN 2-swap descent from %d random arrangements: %d reach the reference; excess min %lld median %lld max %lld\n", nstart, zeros(loc), loc[0], loc[nstart / 2], loc[nstart - 1]);
  printf("WITHIN then 500 within-cluster tabu moves: %d reach the reference; excess min %lld median %lld max %lld\n", zeros(tab), tab[0], tab[nstart / 2], tab[nstart - 1]);
  // worst-ish: steepest ascent
  ll worst = 0;
  for (int r = 0; r < nstart; r++) {
    p = refp; if (r) shuffle_within(p);
    Search S; S.init(p, true);
    for (;;) {
      ll best = 0; int bi = -1, bj = -1;
      for (int c = 0; c < K; c++) {
        const vector<int> &m = mem[c];
        for (size_t x = 0; x < m.size(); x++) for (size_t y = x + 1; y < m.size(); y++) {
          ll dd = S.d[(size_t)m[x] * n + m[y]];
          if (dd > best) { best = dd; bi = m[x]; bj = m[y]; }
        }
      }
      if (bi < 0) break;
      S.apply(bi, bj);
    }
    worst = max(worst, S.cost - refcost);
  }
  printf("WITHIN worst arrangement found by 2-swap ascent (%d starts): excess %lld (%.3f%%)\n", nstart, worst, 100.0 * worst / refcost);
  if (bestever < refcost) { printf("*** IMPROVED %lld\n", bestever); FILE *f = fopen("IMPROVED.within", "w"); writeperm(f, besteverp); fclose(f); }
  return 0;
}


// ---------------------------------------------------------------- ils
// Iterated local search: kick, then best-improvement descent over all swaps; a new local optimum is
// accepted when within accPct of the best of its run. Every local optimum's signature is recorded.
//   near: a random walk over signatures. Start at the reference, kicks are 1-3 swaps across clusters,
//         the descent uses within-cluster swaps only, accepted when within walkPct of the reference
//   global: start at a random permutation, kicks are random cycles on 3..n/8 locations
static void descendAll(Search &S) {
  for (;;) {
    ll best = 0; int bi = -1, bj = -1;
    for (int i = 0; i < n; i++) {
      const ll *di = &S.d[(size_t)i * n];
      for (int j = i + 1; j < n; j++) if (di[j] < best) { best = di[j]; bi = i; bj = j; }
    }
    if (bi < 0) return;
    S.apply(bi, bj);
  }
}
static int cmd_ils(int argc, char **argv) {
  if (argc < 13) { fprintf(stderr, "ils: OUT nearIters walkPct nGlobal itersGlobal accPct recPct seed\n"); return 1; }
  string out = argv[5];
  long nearIt = atol(argv[6]);
  double walkPct = atof(argv[7]);
  int nG = atoi(argv[8]);
  long itG = atol(argv[9]);
  double accPct = atof(argv[10]), recPct = atof(argv[11]);
  Rng g{(ull)atoll(argv[12])};
  Recorder rec;
  rec.thr = refcost + (ll)(recPct / 100 * refcost);
  rec.cap = 3000000;
  clock_t t0 = clock();
  Search S, T;
  for (int run = -1; run < nG; run++) {
    bool near = run < 0;
    long iters = near ? nearIt : itG;
    if (iters <= 0) continue;
    vector<int> p = refp;
    if (!near) for (int i = n - 1; i > 0; i--) swap(p[i], p[g.below(i + 1)]);
    S.init(p, near); // near: lite, the descent keeps the membership
    if (near) S.descend(); else descendAll(S);
    ll runbest = S.cost;
    vector<int> runbestp = S.p;
    long acc = 0;
    for (long it = 0; it < iters; it++) {
      T = S;
      if (near) {
        int m = 1 + g.below(3);
        for (int x = 0; x < m; x++) {
          int i, j;
          do { i = g.below(n); j = g.below(n); } while (cl[i] == cl[j]);
          T.apply(i, j);
        }
      } else {
        int k = 3 + g.below(max(1, n / 8 - 2)), loc[32];
        for (int x = 0; x < k; x++) {
          bool dup;
          do { loc[x] = g.below(n); dup = false; for (int y = 0; y < x; y++) dup |= loc[y] == loc[x]; } while (dup);
        }
        for (int x = 1; x < k; x++) T.apply(loc[0], loc[x]);
      }
      if (near) T.descend(); else descendAll(T);
      rec.see(T);
      ll base = near ? refcost : runbest;
      double tol = (near ? walkPct : accPct) / 100 * refcost;
      if (T.cost < runbest && (!near || T.sig != S.sig || T.cost < refcost)) { runbest = T.cost; runbestp = T.p; }
      if (T.cost <= base + tol) { S = T; acc++; }
    }
    if (runbest < bestever) { bestever = runbest; besteverp = runbestp; }
    Search U; U.init(runbestp, true, runbest);
    if (!near) {
      FILE *fr = fopen((out + ".ilsruns").c_str(), run == 0 ? "w" : "a");
      fprintf(fr, "%lld %d ", runbest, U.hamming());
      writeperm(fr, runbestp);
      fclose(fr);
    }
    printf("ILS %s run %d: %ld iterations, %ld accepted, best %lld excess %.4f%% hamming %d, %.1f s, %zu signatures recorded\n", near ? "near" : "global", run, iters, acc, runbest,
           100.0 * (runbest - refcost) / refcost, U.hamming(), double(clock() - t0) / CLOCKS_PER_SEC, rec.map.size());
    fflush(stdout);
  }
  printf("recorder threshold %.3f%%\n", 100.0 * (rec.thr - refcost) / refcost);
  FILE *f = fopen((out + ".ilsrows").c_str(), "w");
  FILE *fb = fopen((out + ".ilsbest").c_str(), "w");
  for (auto &kv : rec.map) {
    vector<int> p(n);
    for (int i = 0; i < n; i++) p[i] = kv.second.p[i];
    Search U; U.init(p, true, kv.second.cost);
    int h = U.hamming();
    fprintf(f, "%lld %d\n", kv.second.cost, h);
    if (h > 0 && kv.second.cost - refcost <= 0.0025 * refcost) { fprintf(fb, "%lld %d ", kv.second.cost, h); writeperm(fb, p); }
  }
  fclose(f); fclose(fb);
  savebest(out);
  return 0;
}

// ---------------------------------------------------------------- selftest
static int cmd_selftest() {
  printf("n=%d K=%d reference cost %lld\n", n, K, refcost);
  Rng g{1};
  for (int lite = 0; lite < 2; lite++) {
    Search S;
    S.init(refp, lite);
    ll worst = 0;
    for (int it = 0; it < 300; it++) {
      int i = g.below(n), j = g.below(n);
      if (i == j) continue;
      S.apply(i, j);
      assert(S.cost == costof(S.p));
    }
    for (int i = 0; i < n; i++)
      for (int j = i + 1; j < n; j++) {
        if (lite && cl[i] != cl[j]) continue;
        worst = max(worst, llabs(S.d[(size_t)i * n + j] - S.fulld(i, j)));
        vector<int> q = S.p; swap(q[i], q[j]);
        assert(costof(q) - S.cost == S.fulld(i, j));
      }
    Search T; T.init(S.p, lite);
    assert(T.sig == S.sig);
    printf("lite=%d: 300 random swaps, cost and all deltas agree with recomputation (max delta error %lld)\n", lite, worst);
    assert(worst == 0);
  }
  return 0;
}

int main(int argc, char **argv) {
  if (argc < 5) { fprintf(stderr, "usage: land CMD DAT CL REF ...\n"); return 1; }
  string cmd = argv[1];
  load(argv[2], argv[3], argv[4]);
  bestever = refcost;
  besteverp = refp;
  if (cmd == "selftest") return cmd_selftest();
  if (cmd == "enum") return cmd_enum(argc, argv);
  if (cmd == "tabu") return cmd_tabu(argc, argv);
  if (cmd == "compose") return cmd_compose(argc, argv);
  if (cmd == "within") return cmd_within(argc, argv);
  if (cmd == "ils") return cmd_ils(argc, argv);
  fprintf(stderr, "unknown command\n");
  return 1;
}
