// Offline test on warm/residual.cpp's integer certificate, LAP and search.
// build in run.py supplies that file up to, but excluding, its CLI.
#include "cache.hpp"
#include <ctime>
#include <numeric>
#include <random>

namespace {
enum Mode { NONE, CELLS, FORCE, REPRICE };
const char *names[] = {"none", "cells", "force", "reprice"};

struct Costs {
  int m, n; // size and number of labels
  I budget;
  vector<I> unary, pair;
  Costs(int m, I cap) : m(m), n(m*m), budget(cap), unary(n), pair(n*n) {}
};

struct Filter {
  Costs p;
  const int m, n, d;
  vector<unsigned char> live, allow, fixed;
  vector<int> trace;
  int laps = 0;

  Filter(const Costs &cost) : p(cost), m(p.m), n(p.n), d(m-1),
      live(n, 1), allow(n*n, 1), fixed(n, 0) {}

  int count() const { return accumulate(live.begin(), live.end(), 0); }
  int label(int a, int r, int c) const {
    return (r + (r >= a/m))*m + c + (c >= a%m);
  }

  // If a row or column is forced, pay its unary and move its pair costs
  // onto every compatible assignment. Keep the fixed zero in the LAP.
  bool propagate() {
    bool changed = false;
    for (int side : {0, 1}) for (int i = 0; i < m; ++i) {
      int a = -1;
      for (int j = 0; j < m; ++j) {
        int b = side ? j*m+i : i*m+j;
        if (!live[b]) continue;
        if (a >= 0) { a = -2; break; }
        a = b;
      }
      if (a == -2 || (a >= 0 && fixed[a])) continue;
      if (a < 0 || p.unary[a] > p.budget) {
        fill(live.begin(), live.end(), 0);
        return true;
      }
      fixed[a] = 1;
      changed = true;
      p.budget -= p.unary[a];
      p.unary[a] = 0;
      for (int b = 0; b < n; ++b) if (a != b && live[b]) {
        if (a/m == b/m || a%m == b%m || !allow[a*n+b]) {
          live[b] = 0;
          continue;
        }
        p.unary[b] = min(p.budget+1, p.unary[b] + p.pair[a*n+b]);
        p.pair[a*n+b] = p.pair[b*n+a] = 0;
      }
    }
    return changed;
  }

  // Single-cell test. When requested, also retain conditional exclusions
  // implied by the reduced costs of this LAP (same target throughout).
  void shave(Mode mode) {
    Search::Matrix sub;
    bool changed;
    do {
      changed = false;
      auto keep = live;
      for (int a = 0; a < n; ++a) if (live[a]) {
        I cost = p.unary[a];
        if (cost <= p.budget) {
          for (int r = 0; r < d; ++r) for (int c = 0; c < d; ++c) {
            int b = label(a, r, c);
            sub[r][c] = live[b] && allow[a*n+b]
                ? min(p.budget+1, p.unary[b]+p.pair[a*n+b]) : p.budget+1;
          }
          ++laps;
          cost += reduce_lap(d, sub);
        }
        if (cost > p.budget) {
          keep[a] = 0;
          changed = true;
        } else if (mode == REPRICE) {
          for (int r = 0; r < d; ++r) for (int c = 0; c < d; ++c) {
            int b = label(a, r, c);
            if (keep[b] && allow[a*n+b] && sub[r][c]+cost > p.budget) {
              allow[a*n+b] = allow[b*n+a] = 0;
              changed = true;
            }
          }
        }
      }
      live.swap(keep);
      if (mode != CELLS && propagate()) changed = true;
      trace.push_back(count());
    } while (changed && trace.back());
  }

  // Redistribute an unordered pair charge to its two ends, then concentrate
  // each conditional LAP into its own unary, keeping both reduced terms.
  void reprice() {
    Search::Matrix sub;
    vector<I> next(n), pair(n*n);
    for (int a = 0; a < n; ++a) if (live[a] && !fixed[a]) {
      for (int r = 0; r < d; ++r) for (int c = 0; c < d; ++c) {
        int b = label(a, r, c);
        sub[r][c] = live[b] && allow[a*n+b]
            ? min(p.budget+1, (p.pair[a*n+b]+(a < b))/2) : p.budget+1;
      }
      ++laps;
      next[a] = p.unary[a] + reduce_lap(d, sub);
      for (int r = 0; r < d; ++r) for (int c = 0; c < d; ++c) {
        int b = label(a, r, c);
        pair[a*n+b] += sub[r][c];
        pair[b*n+a] += sub[r][c];
      }
    }
    // A fixed assignment's former costs have already been charged.
    for (int a = 0; a < n; ++a)
      sub[a/m][a%m] = live[a] ? min(p.budget+1, next[a]) : p.budget+1;
    ++laps;
    I gain = reduce_lap(m, sub);
    if (gain > p.budget) {
      fill(live.begin(), live.end(), 0);
      return;
    }
    p.budget -= gain;
    for (int a = 0; a < n; ++a) p.unary[a] = sub[a/m][a%m];
    p.pair.swap(pair);
    // An inner LAP could reintroduce a residual on a forced edge. Pay
    // it again through propagate() instead of assuming it is zero.
    fill(fixed.begin(), fixed.end(), 0);
  }

  void run(Mode mode) {
    if (mode == NONE) return;
    shave(mode);
    if (mode == REPRICE) for (int k = 0; k < 4 && count(); ++k) {
      reprice();
      shave(mode);
    }
  }

  // Preserve the live mask inside the old search, with the same budget.
  void install(Search &s) {
    for (int a = 0; a < n; ++a)
      s.initial[a/m][a%m] = live[a] ? p.unary[a] : p.budget+1;
    for (int ab = 0; ab < n*n; ++ab)
      if (!allow[ab]) p.pair[ab] = p.budget+1;
    s.pair_cost.swap(p.pair);
  }
};

I slack(const Costs &p, const vector<int> &perm) {
  I z = p.budget;
  for (int i = 0; i < p.m; ++i) {
    int a = i*p.m+perm[i];
    z -= p.unary[a];
    for (int j = 0; j < i; ++j) z -= p.pair[a*p.n+j*p.m+perm[j]];
  }
  return z;
}

// Exhaustively check the mask and the full repriced identity for every
// budget-feasible permutation, including equality at the cutoff budget.
void test() {
  mt19937 rng(60211);
  long long tried = 0, good = 0;
  for (int m = 2; m <= 8; ++m) for (int k = 0; k < 40; ++k) {
    Costs p(m, 0);
    for (I &v : p.unary) v = rng()%50;
    for (int a = 0; a < p.n; ++a) for (int b = 0; b < a; ++b)
      p.pair[a*p.n+b] = p.pair[b*p.n+a] = rng()%7 ? 0 : rng()%61;
    vector<int> perm(m);
    iota(perm.begin(), perm.end(), 0);
    p.budget = k%2 ? -slack(p, perm) : rng()%(25*m);
    for (Mode mode : {CELLS, FORCE, REPRICE}) {
      Filter f(p);
      f.run(mode);
      do {
        ++tried;
        I before = slack(p, perm);
        bool allowed = true;
        for (int i = 0; i < m; ++i) {
          int a = i*m+perm[i];
          allowed &= f.live[a];
          for (int j = 0; j < i; ++j) allowed &= f.allow[a*p.n+j*m+perm[j]];
        }
        I after = allowed ? slack(f.p, perm) : -1;
        if (before >= 0) ++good;
        if ((before >= 0 || after >= 0) && before != after) abort();
      } while (next_permutation(perm.begin(), perm.end()));
    }
  }
  cerr << tried << " permutation/mode checks, " << good << " within budget\n";
}

double seconds(clock_t t) { return double(clock()-t)/CLOCKS_PER_SEC; }

void experiment(const Costs &p, Search &s, Mode mode, int limit, const string &line) {
  auto tic = clock();
  Filter f(p);
  f.run(mode);
  if (mode != NONE) f.install(s);
  double setup = mode == NONE ? 0 : seconds(tic);
  s.nodes = s.leaves = 0;
  s.best = s.goal;
  s.visit_limit = limit;
  if (!line.empty()) {
    tic = clock();
    s.lookahead(line[0] == 'r', stoi(line.substr(1)), 0, f.p.budget);
    cout << setup << ' ' << seconds(tic) << endl;
    return;
  }
  bool done = !f.count();
  tic = clock();
  if (limit && !done) {
    try {
      s.visit(bit(s.m)-1, bit(s.m)-1, f.p.budget, s.initial);
      done = true;
    } catch (const Search::VisitLimit &) {}
  }
  double search = seconds(tic);
  cout << names[mode] << ' ' << setup << ' ' << search << ' ' << f.laps << ' '
       << s.nodes << ' ' << s.leaves << ' ' << (done ? s.best : -1) << ' ';
  for (int x : f.live) cout << x;
  cout << ' ' << f.p.budget;
  for (int x : f.trace) cout << ' ' << x;
  cout << endl;
}
} // namespace

int main(int argc, char **argv) {
  if (argc == 1) { test(); return 0; }
  int limit = stoi(argv[1]);
  ios::sync_with_stdio(false);
  cin.tie(nullptr);
  Search s;
  s.m = read_int(N);
  I shift = read_int(1000000000000LL);
  s.goal = read_int(1000000000000LL);
  if (s.m < 2 || read_int(100000) != 0) abort();
  for (auto mat : {s.flow, s.distance})
    for (int i = 0; i < s.m; ++i) for (int j = 0; j < s.m; ++j)
      mat[i][j] = read_int(1000000);
  if (read_int(1000000000000LL) != s.goal || read_int(1000000000000LL) != shift) abort();
  I gl = read_int(10000000000000000LL);
  I budget = (s.goal-1-shift)*256-gl;
  if (budget < 0 || budget > 100000000000LL) abort();
  s.compact(nullptr, budget);
  Costs p(s.m, budget);
  p.pair = s.pair_cost;
  for (int a = 0; a < p.n; ++a) p.unary[a] = min(budget+1, s.initial[a/p.m][a%p.m]);
  s.constant = read_int(1000000000000LL);
  for (int i = 0; i < s.m; ++i) for (int j = 0; j < s.m; ++j)
    s.unary[i][j] = read_int(1000000000000LL);
  if (cin >> ws && cin.peek() != EOF) abort();
  cout << gl << ' ' << budget << endl;
  s.levels.reset(new Search::Matrix[s.m]);
  for (Mode mode : {NONE, CELLS, FORCE, REPRICE})
    if (argc == 2 || (argc == 4 && names[mode] == string(argv[2])))
      experiment(p, s, mode, limit, argc == 4 ? argv[3] : "");
}
