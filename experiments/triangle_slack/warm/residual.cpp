// Offline diagnostic for integerized DNN residuals. Input from residual.py.
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <memory>
#include <string>
#include <vector>

using namespace std;
using I = long long;
using Bits = uint64_t;
constexpr int N = 50;
static_assert(N < 64, "bit(m) must fit the assignment mask");
constexpr I INF = 1LL << 60;
int first(Bits x) { return __builtin_ctzll(x); }
Bits bit(int i) { return Bits(1) << i; }
I read_int(I max_abs) {
  I x;
  if (!(cin >> x) || x > max_abs || x < -max_abs)
    abort();
  return x;
}

// Subtract optimal dual potentials, retaining every reduced cost.
I reduce_lap(int size, I a[][N]) {
  I u[N + 1] = {}, v[N + 1] = {};
  int p[N + 1] = {}, way[N + 1] = {};
  for (int i = 1; i <= size; i++) {
    I d[N + 1];
    fill(d, d + size + 1, INF);
    bool used[N + 1] = {};
    p[0] = i;
    int j = 0;
    do {
      used[j] = true;
      int r = p[j], next = 0;
      I delta = INF;
      for (int h = 1; h <= size; h++)
        if (!used[h]) {
          I x = a[r - 1][h - 1] - u[r] - v[h];
          if (x < d[h]) {
            d[h] = x;
            way[h] = j;
          }
          if (d[h] < delta) {
            delta = d[h];
            next = h;
          }
        }
      for (int h = 0; h <= size; h++) {
        if (used[h]) {
          u[p[h]] += delta;
          v[h] -= delta;
        } else
          d[h] -= delta;
      }
      j = next;
    } while (p[j]);
    do {
      int h = way[j];
      p[j] = p[h];
      j = h;
    } while (j);
  }
  I value = 0;
  for (int j = 1; j <= size; ++j) {
    value += a[p[j] - 1][j - 1];
    for (int i = 1; i <= size; ++i) {
      a[i - 1][j - 1] -= u[i] + v[j];
      if (a[i - 1][j - 1] < 0)
        abort();
    }
  }
  if (value != -v[0])
    abort();
  return value;
}

struct Clause {
  Bits region;
  int others[2];
  int apex;
  I weight;
};
struct Search {
  int m, chosen[N];
  I flow[N][N], distance[N][N], unary[N][N] = {}, constant = 0;
  I goal, best, nodes = 0, leaves = 0;
  vector<Clause> incident[N];
  // Here and below a label is (object,cell), the reverse of the input M.
  vector<I> pair_cost;
  using Matrix = I[N][N];
  Matrix initial;
  // One cost matrix per active level. At m=50 these take 1 MB together.
  unique_ptr<Matrix[]> levels;

  I reduce(const vector<I> &a) {
    int s = m * m + 1;
    auto label = [&](int i, int j) { return 1 + j * m + i; };
    pair_cost.assign((s - 1) * (s - 1), 0);
    for (int i = 0; i < m; ++i)
      for (int j = 0; j < m; ++j) {
        int r = label(i, j);
        Matrix sub;
        for (int k = 0; k < m; ++k)
          if (k != i)
            for (int l = 0; l < m; ++l)
              if (l != j)
                sub[k - (k > i)][l - (l > j)] = a[r * s + label(k, l)];
        initial[i][j] = a[r * s] + a[r] + a[r * s + r] + reduce_lap(m - 1, sub);
        for (int k = 0; k < m; ++k)
          if (k != i)
            for (int l = 0; l < m; ++l)
              if (l != j) {
                int x = i * m + j, y = k * m + l;
                I v = sub[k - (k > i)][l - (l > j)];
                pair_cost[x * m * m + y] += v;
                pair_cost[y * m * m + x] += v;
              }
      }
    return a[0] + reduce_lap(m, initial);
  }

  struct VisitLimit {};
  I visit_limit = INF;

  void visit(Bits objects, Bits cells, I remaining, const Matrix &cost) {
    if (nodes == visit_limit)
      throw VisitLimit{};
    ++nodes;
    if (remaining < 0)
      return;
    if (!objects) {
      ++leaves;
      I q = constant;
      for (int i = 0; i < m; ++i) {
        q += unary[i][chosen[i]];
        for (int j = 0; j < m; ++j)
          q += flow[i][j] * distance[chosen[i]][chosen[j]];
      }
      best = min(best, q);
      return;
    }
    // Row minima are payable even before any further pair or triangle.
    I sum = 0, mn[N];
    for (Bits f = objects; f; f &= f - 1) {
      int i = first(f);
      I v = INF;
      for (Bits g = cells; g; g &= g - 1)
        v = min(v, cost[i][first(g)]);
      sum += v;
      if (sum > remaining)
        return;
      mn[i] = v;
    }
    int i = -1, count = m + 1;
    Bits options = 0, covered = 0;
    for (Bits f = objects; f; f &= f - 1) {
      int r = first(f);
      Bits ok = 0;
      for (Bits g = cells; g; g &= g - 1)
        if (cost[r][first(g)] <= remaining - sum + mn[r])
          ok |= g & -g;
      if (!ok)
        return;
      covered |= ok;
      int n = __builtin_popcountll(ok);
      if (n < count) {
        count = n;
        i = r;
        options = ok;
      }
    }
    if (covered != cells)
      return;
    const Bits rest = objects ^ bit(i);
    Matrix &next = levels[__builtin_popcountll(rest)];
    for (Bits h = options; h; h &= h - 1) {
      int j = first(h);
      chosen[i] = j;
      Bits free = cells ^ bit(j);
      const I *extra = &pair_cost[(i * m + j) * m * m];
      for (Bits f = rest; f; f &= f - 1) {
        int r = first(f);
        for (Bits g = free; g; g &= g - 1) {
          int c = first(g);
          next[r][c] = cost[r][c] + extra[r * m + c];
        }
      }
      // When the second member is fixed, attach the entire triangle
      // cost to each value of the last member that makes all bits agree.
      for (const auto &t : incident[i]) {
        int a = t.others[0], b = t.others[1];
        if (!(rest & bit(a)))
          swap(a, b);
        if (!(rest & bit(a)) || (rest & bit(b)))
          continue;
        bool z = bool(t.region & bit(j)) ^ (i == t.apex);
        if (z != (bool(t.region & bit(chosen[b])) ^ (b == t.apex)))
          continue;
        Bits pay = free & ((z ^ (a == t.apex)) ? t.region : ~t.region);
        for (; pay; pay &= pay - 1)
          next[a][first(pay)] += t.weight;
      }
      visit(rest, free, remaining - cost[i][j], next);
    }
  }

  // The cache is tied to this goal and matrix. Keep all outer costs.
  // A pair above the entire remaining budget can be clipped. Omit
  // pairs that the unary costs alone make impossible.
  void compact(ostream *out, I remaining) {
    const I cap = max<I>(0, remaining + 1);
    if (!out)
      pair_cost.assign(m * m * m * m, 0);
    for (int i = 0; i < m; i++) {
      for (int j = 0; j < m; j++) {
        if (out)
          *out << initial[i][j] << ' ';
        else {
          initial[i][j] = read_int(10000000000000000LL);
          if (initial[i][j] < 0)
            abort();
        }
      }
      if (out)
        *out << '\n';
    }
    for (int x = 0; x < m * m; x++) {
      I q = initial[x / m][x % m];
      if (q > remaining)
        continue;
      for (int y = x + 1; y < m * m; y++) {
        if (x / m == y / m || x % m == y % m || q + initial[y / m][y % m] > remaining)
          continue;
        if (out)
          *out << min(cap, pair_cost[x * m * m + y]) << ' ';
        else {
          I z = read_int(cap);
          if (z < 0)
            abort();
          pair_cost[x * m * m + y] = pair_cost[y * m * m + x] = z;
        }
      }
      if (out)
        *out << '\n';
    }
  }

  // The archive numbers rows (cells) and columns (objects) in QAPLIB
  // order. "line" is a local, zero-based index after the fixed pairs.
  void lookahead(bool row, int line, I gl, I remaining) {
    if (line < 0 || line >= m)
      abort();
    const Bits all = bit(m) - 1;
    for (int other = 0; other < m; ++other) {
      int i = row ? other : line, j = row ? line : other;
      I budget = remaining - initial[i][j];
      nodes = leaves = 0;
      const char *decision = "outer";
      if (budget >= 0) {
        // Force (i,j). Every completion pays at least the constrained
        // outer LAP. Add just the pair charges incident to (i,j) to
        // strengthen it. Keep the original prices for the search.
        Matrix plain, paired;
        Matrix &next = levels[m - 1];
        const I *extra = &pair_cost[(i * m + j) * m * m];
        for (int r = 0; r < m; ++r)
          if (r != i)
            for (int c = 0; c < m; ++c)
              if (c != j) {
                const int a = r - (r > i), b = c - (c > j);
                next[r][c] = initial[r][c] + extra[r * m + c];
                plain[a][b] = min(budget + 1, initial[r][c]);
                paired[a][b] = min(budget + 1, next[r][c]);
              }
        if (reduce_lap(m - 1, plain) > budget)
          decision = "outer_lap";
        else if (reduce_lap(m - 1, paired) > budget)
          decision = "pair_lap";
        else {
          chosen[i] = j;
          best = goal;
          try {
            visit(all ^ bit(i), all ^ bit(j), budget, next);
            decision = best == goal ? "search" : "open";
          } catch (const VisitLimit &) {
            decision = "limit";
          }
        }
      }
      cout << "{\"gl\":" << gl << ",\"cell\":" << j << ",\"object\":" << i
           << ",\"decision\":\"" << decision << "\",\"nodes\":" << nodes
           << ",\"leaves\":" << leaves << "}" << endl;
    }
  }

  void run(bool cached, bool outer, const char *save, I start, const string &line) {
    m = read_int(N);
    I shift = read_int(1000000000000LL);
    best = goal = read_int(1000000000000LL);
    int cuts = read_int(100000);
    if (m < 2 || cuts < 0)
      abort();
    levels.reset(new Matrix[m]);
    for (auto mat : {flow, distance})
      for (int i = 0; i < m; ++i)
        for (int j = 0; j < m; ++j)
          mat[i][j] = read_int(1000000);
    for (int c = 0; c < cuts; ++c) {
      int t = read_int(3);
      I mask = read_int(bit(m) - 1);
      int a[4] = {int(read_int(m - 1)), int(read_int(m - 1)), int(read_int(m - 1)), -1};
      I w = read_int(100000000000LL);
      if (t < 0 || w < 0 || mask < 0 || min({a[0], a[1], a[2]}) < 0 || a[0] == a[1] ||
          a[0] == a[2] || a[1] == a[2])
        abort();
      for (int h = 0; h < 3; ++h)
        incident[a[h]].push_back({Bits(mask), {a[(h + 1) % 3], a[(h + 2) % 3]}, a[t], w});
    }
    I gl;
    if (cached) {
      if (read_int(1000000000000LL) != goal || read_int(1000000000000LL) != shift)
        abort();
      gl = read_int(10000000000000000LL);
      compact(nullptr, (goal - 1 - shift) * 256 - gl);
    } else {
      vector<I> a((m * m + 1) * (m * m + 1));
      for (auto &x : a)
        x = read_int(1000000000000LL);
      gl = reduce(a);
    }
    if (cin >> ws && cin.peek() != EOF) {
      constant = read_int(1000000000000LL);
      for (int i = 0; i < m; i++)
        for (int j = 0; j < m; j++)
          unary[i][j] = read_int(1000000000000LL);
    }

    I remaining = (goal - 1 - shift) * 256 - gl;
    if (save) {
      ofstream output(save);
      output << goal << ' ' << shift << ' ' << gl << '\n';
      compact(&output, remaining);
      output.close();
      if (!output)
        abort();
    }
    if (outer)
      fill(pair_cost.begin(), pair_cost.end(), 0);
    if (cin >> ws && cin.peek() != EOF)
      abort();
    if (!line.empty()) {
      if (cuts || outer || start != INF || line.size() < 2 || (line[0] != 'r' && line[0] != 'c') ||
          line.find_first_not_of("0123456789", 1) != string::npos)
        abort();
      // Reversed verification can visit more nodes to check the same proof.
      // Never count it as a measured search.
      if (visit_limit == INF)
        visit_limit = 20000;
      return lookahead(line[0] == 'r', stoi(line.substr(1)), gl, remaining);
    }
    // Each line is a finished proof at the indicated target. A later
    // timeout may discard the current stage but never invalidates a line.
    for (I stage = min(goal, start);; stage = min(goal, stage + 50000)) {
      best = stage;
      nodes = leaves = 0;
      visit(bit(m) - 1, bit(m) - 1, (stage - 1 - shift) * 256 - gl, initial);
      cout << "{\"target\":" << stage << ",\"bound\":" << best << ",\"gl\":" << gl
           << ",\"nodes\":" << nodes << ",\"leaves\":" << leaves << "}" << endl;
      if (stage == goal || best < stage)
        break;
    }
  }
};
int main(int argc, char **argv) {
  ios::sync_with_stdio(false);
  cin.tie(nullptr);
  Search s;
  bool cached = false, outer = false;
  const char *save = nullptr;
  I start = INF;
  string line;
  for (int i = 1; i < argc; ++i) {
    string arg = argv[i];
    if (arg == "--cached")
      cached = true;
    else if ((arg == "--line" || arg == "--verify-line") && i + 1 < argc) {
      line = argv[++i];
      if (arg == "--verify-line")
        s.visit_limit = 500000;
    } else if (arg == "--outer")
      outer = true;
    else if (arg == "--first" && i + 1 < argc) {
      start = stoll(argv[++i]);
      if (start < 0 || start > 1000000000000LL)
        return 2;
    } else if (arg == "--save" && i + 1 < argc)
      save = argv[++i];
    else
      return 2;
  }
  s.run(cached, outer, save, start, line);
}
