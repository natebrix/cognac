// Offline diagnostic for P1 pools. See README.md for usage and assumptions.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <ctime>
#include <fstream>
#include <functional>
#include <iomanip>
#include <iostream>
#include <limits>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
using namespace std;
using Mask = uint64_t;
using Cost = int64_t;
constexpr Cost SCALE = 1000000;
constexpr Cost INFTY = std::numeric_limits<Cost>::max() / 4;
int pop(Mask x) { return __builtin_popcountll(x); }
Mask bit(int i) {
  if (i < 0 || i >= 64)
    throw runtime_error("indices must be 0 to 63");
  return 1ULL << i;
}
vector<string> split(const string &s, char d) {
  vector<string> a;
  istringstream buf(s);
  string t;
  while (getline(buf, t, d))
    a.push_back(t);
  return a;
}
struct Clause {
  Mask vars, ones;
  Cost weight;
};
struct Deferred {};
struct Region {
  Mask loc = 0;
  bool deferred = false;
  int m = 0;
  vector<Clause> terms;
  vector<pair<Cost, Mask>> masks;
  long long nodes = 0;
  void enumerate(Mask used, Mask ones, Cost cap) {
    ++nodes;
    if (masks.size() > 100000)
      throw Deferred{};
    int need = pop(loc) - pop(ones), left = m - pop(used);
    if (need < 0 || need > left)
      return;
    if (!need || need == left) {
      Mask full = m == 64 ? ~Mask(0) : bit(m) - 1;
      if (need)
        ones |= full ^ used;
      used = full;
      left = 0;
    }
    Cost single[2][64] = {}, weight[64] = {}, paid = 0;
    for (auto &c : terms) {
      if ((ones ^ c.ones) & used & c.vars)
        continue;
      Mask un = c.vars & ~used;
      if (!un) {
        paid += c.weight;
        if (paid >= cap)
          return;
      } else if (!(un & (un - 1)))
        single[(un & c.ones) != 0][__builtin_ctzll(un)] += c.weight;
      else
        while (un) {
          weight[__builtin_ctzll(un)] += c.weight;
          un &= un - 1;
        }
    }
    if (!left) {
      masks.emplace_back(paid, ones);
      return;
    }
    Cost bound = paid, best = -1;
    int next = -1;
    for (int i = 0; i < m; i++)
      if (!(used & bit(i))) {
        bound += min(single[0][i], single[1][i]);
        if (bound >= cap)
          return;
        Cost score = weight[i] + 4 * (single[0][i] + single[1][i]);
        if (score > best) {
          next = i;
          best = score;
        }
      }
    for (int v = 0; v < 2; v++) {
      if (bound + single[v][next] - min(single[0][next], single[1][next]) >= cap)
        continue;
      enumerate(used | bit(next), ones | (v ? bit(next) : 0), cap);
    }
  }
};
// Each selected region partitions the free objects into finer membership
// classes. At each step these must have exactly the original cell counts.
struct Group {
  Mask objects, cells;
};
struct Join {
  vector<Region> &regs;
  Cost best;
  vector<Mask> sel, witness;
  long long nodes = 0;
  int factor = 1, n = 0, m = 0, perm[64] = {}, ids[64] = {};
  Cost a[64][64] = {}, b[64][64] = {}, lowMin = INFTY;
  Mask freeCells = 0, freeIds = 0;
  long long checked = 0, calls = 0, pruned = 0;
  Cost target = INFTY;
  int glStart = 0, glStep = 1;
  bool within = false;
  using Classes = vector<Group>;

  // Optional exact evaluation of every permutation below the slack cap.
  void load(string path, string fixes, int side) {
    ifstream in(path);
    if (!(in >> n) || n < m || n > 64)
      throw runtime_error("bad instance size");
    for (auto mat : {a, b})
      for (int i = 0; i < n; i++)
        for (int j = 0; j < n; j++) {
          if (!(in >> mat[i][j]) || abs((double)mat[i][j]) > 1000000)
            throw runtime_error("bad data");
        }
    string extra;
    if (in >> extra)
      throw runtime_error("expected exactly two matrices");
    if (!side)
      for (int i = 0; i < n; i++)
        for (int j = 0; j < n; j++)
          swap(a[i][j], b[i][j]);
    // With a symmetric distance matrix symmetrize the flows. In
    // doubled units this is exact even for odd directed cost sums.
    bool symmetric = true;
    for (int i = 0; i < n; i++)
      for (int j = 0; j < n; j++)
        symmetric &= b[i][j] == b[j][i];
    if (symmetric) {
      for (int i = 0; i < n; i++)
        for (int j = i; j < n; j++)
          a[i][j] = a[j][i] = a[i][j] + a[j][i];
      factor = 2;
    }
    freeCells = freeIds = n == 64 ? ~Mask(0) : bit(n) - 1;
    if (fixes != "-")
      for (auto p : split(fixes, ',')) {
        auto f = split(p, ':');
        int i = stoi(f.at(0)), j = stoi(f.at(1));
        if (!side)
          swap(i, j);
        if (!(freeIds & bit(i)) || !(freeCells & bit(j)))
          throw runtime_error("bad fixes");
        freeIds ^= bit(i);
        freeCells ^= bit(j);
        perm[i] = j;
      }
    if (pop(freeIds) != m)
      throw runtime_error("bad free count");
    int u = 0;
    for (int i = 0; i < n; i++)
      if (freeIds & bit(i))
        ids[u++] = i;
    for (auto &r : regs)
      if (r.loc & ~freeCells)
        throw runtime_error("not a free region");
  }
  // Exact integer minimum square assignment cost (shortest augmenting paths).
  static Cost lap(int size, Cost cost[][64]) {
    Cost u[65] = {}, v[65] = {};
    int p[65] = {}, way[65] = {};
    for (int i = 1; i <= size; i++) {
      Cost d[65];
      fill(d, d + size + 1, INFTY);
      bool used[65] = {};
      p[0] = i;
      int j = 0;
      do {
        used[j] = true;
        int r = p[j], next = 0;
        Cost delta = INFTY;
        for (int h = 1; h <= size; h++)
          if (!used[h]) {
            Cost x = cost[r - 1][h - 1] - u[r] - v[h];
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
    return -v[0];
  }

  // GL restricted to the assignment classes. Every row-to-cell choice
  // pays at least the oppositely sorted dot product inside each class.
  // Fixed assignments are singleton classes. Ordered pairs include both
  // directions even when the flow matrix is asymmetric.
  Cost gl(const Classes &groups) {
    ++calls;
    int row[64], col[64], start[65] = {}, z = 0, ng = 0;
    for (auto g : groups) {
      for (auto x = g.objects; x; x &= x - 1)
        row[z++] = ids[__builtin_ctzll(x)];
      z = start[ng];
      for (auto x = g.cells; x; x &= x - 1)
        col[z++] = __builtin_ctzll(x);
      start[++ng] = z;
    }
    for (int i = 0; i < n; i++)
      if (!(freeIds & bit(i))) {
        row[z] = i;
        col[z++] = perm[i];
        start[++ng] = z;
      }
    // Shift each block column by its mean over origins. Its coefficient
    // is a known unary cost because the origin class membership is fixed.
    // Within the destination's own class, exclude the destination itself
    // from both sums. The self cost is accounted for separately below.
    Cost center[64][64] = {}, inflow[64][64] = {};
    for (int h = 0; h < ng; h++) {
      int s = start[h], t = start[h + 1];
      for (int j = 0; j < n; j++) {
        bool same = j >= s && j < t;
        if (same && (!within || t - s == 1))
          continue;
        for (int i = s; i < t; i++) {
          if (i == j)
            continue;
          center[h][j] += b[col[i]][col[j]];
          inflow[h][j] += a[row[i]][row[j]];
        }
        center[h][j] /= t - s - int(same);
      }
    }
    Cost left[64][64], right[64][64], C[64][64], total = 0;
    int origin = 0;
    for (int i = 0; i < n; i++)
      for (int h = 0; h < ng; h++) {
        if (i >= start[origin + 1])
          origin++;
        int end = start[h];
        for (int j = start[h]; j < start[h + 1]; j++)
          if (i != j) {
            left[i][end] = a[row[i]][row[j]];
            right[i][end] = b[col[i]][col[j]] - center[origin][j];
            end++;
          }
        if (end > start[h] + 1) {
          sort(left[i] + start[h], left[i] + end);
          sort(right[i] + start[h], right[i] + end, greater<Cost>());
        }
        if (end < start[h + 1])
          left[i][end] = right[i][end] = 0;
      }
    for (int h = 0; h < ng; h++) {
      int s = start[h], t = start[h + 1];
      for (int i = s; i < t; i++)
        for (int j = s; j < t; j++) {
          Cost val = a[row[i]][row[i]] * b[col[j]][col[j]];
          for (int k = 0; k < n; k++)
            val += left[i][k] * right[j][k];
          for (int q = 0; q < ng; q++)
            val += inflow[q][i] * center[q][j];
          C[i - s][j - s] = val;
        }
      total += t - s == 1 ? C[0][0] : lap(t - s, C);
    }
    return total / factor + (total % factor > 0);
  }

  void evaluate(const Classes &groups, int i, Mask objs, Mask cells) {
    while (!objs && ++i < (int)groups.size()) {
      objs = groups[i].objects;
      cells = groups[i].cells;
    }
    if (!objs) {
      Cost q = 0;
      ++checked;
      for (int s = 0; s < n; s++)
        for (int t = 0; t < n; t++)
          q += a[s][t] * b[perm[s]][perm[t]];
      lowMin = min(lowMin, q / factor);
      return;
    }
    int u = __builtin_ctzll(objs);
    for (Mask t = cells; t; t &= t - 1) {
      int j = __builtin_ctzll(t);
      perm[ids[u]] = j;
      evaluate(groups, i, objs & (objs - 1), cells ^ bit(j));
    }
  }
  void descend(int k, Cost cost, const Classes &groups, Mask x) {
    Classes next;
    next.reserve(m);
    for (auto g : groups) {
      Mask u = g.objects & x, v = g.cells & regs[k].loc;
      if (pop(u) != pop(v))
        return;
      if (u)
        next.push_back({u, v});
      if (u != g.objects)
        next.push_back({g.objects ^ u, g.cells ^ v});
    }
    sel[k] = x;
    search(k + 1, cost, next);
  }
  // If very few extensions are possible, generate only those, directly.
  void extend(int k, Cost cost, const Classes &g, int i, Mask x, Mask rem, int need) {
    while (need == 0 || need == pop(rem)) {
      if (need)
        x |= rem;
      if (++i == (int)g.size()) {
        for (auto &c : regs[k].terms)
          if (!((x ^ c.ones) & c.vars)) {
            cost += c.weight;
            if (cost >= best)
              return;
          }
        descend(k, cost, g, x);
        return;
      }
      rem = g[i].objects;
      need = pop(g[i].cells & regs[k].loc);
    }
    Mask v = rem & -rem;
    extend(k, cost, g, i, x | v, rem ^ v, need - 1);
    extend(k, cost, g, i, x, rem ^ v, need);
  }
  // In GL mode lowMin is the minimum of the evaluated objective values
  // and the lower bounds on all pruned classes. If the target is reached
  // it need not be attained. Only report after a complete search.
  void search(int k, Cost cost, const Classes &groups) {
    ++nodes;
    if (glStart > 0 && k >= glStart && (k - glStart) % glStep == 0) {
      Cost bound = gl(groups);
      if (bound >= min(lowMin, target)) {
        lowMin = min(lowMin, bound);
        pruned++;
        return;
      }
    }
    if (k == (int)regs.size()) {
      if (n)
        evaluate(groups, -1, 0, 0);
      else {
        best = cost;
        witness = sel;
      }
      return;
    }
    auto &reg = regs[k];
    auto &list = reg.masks;
    // When a region has too many masks, only extend it in context.
    if (reg.deferred) {
      extend(k, cost, groups, -1, 0, 0, 0);
      return;
    }
    auto end = lower_bound(list.begin(), list.end(), make_pair(best - cost, Mask(0)));
    long long budget = (end - list.begin()) / max<size_t>(1, reg.terms.size() / 3);
    if (budget > 0) {
      for (auto g : groups) {
        int a = pop(g.cells), b = pop(g.cells & reg.loc);
        long long count = 1;
        for (int t = 1; t <= min(b, a - b) && count <= budget; t++)
          count = count * (a + 1 - t) / t;
        budget /= count;
        if (!budget)
          break;
      }
      if (budget) {
        extend(k, cost, groups, -1, 0, 0, 0);
        return;
      }
    }
    for (auto it = list.begin(); it != end; it++) {
      auto [w, x] = *it;
      if (cost + w >= best)
        break;
      bool ok = true;
      for (int i = k - 1; i >= 0; i--)
        if (pop(sel[i] & x) != pop(reg.loc & regs[i].loc)) {
          ok = false;
          break;
        }
      if (ok)
        descend(k, cost + w, groups, x);
    }
  }
};
int main(int argc, char **argv) {
  bool within = argc == 11 && string(argv[10]) == "--within";
  if (argc != 5 && argc != 7 && argc != 10 && !within) {
    cerr << "usage: slack POOL FREE_COUNT REGION_COUNT CAP_INTEGER [QAPLIB FIXES [TARGET GL_START "
            "GL_STEP [--within]]]\n";
    return 2;
  }
  ifstream in(argv[1]);
  string buf;
  in >> buf;
  int m = stoi(argv[2]), k = stoi(argv[3]);
  Cost cap = stoll(argv[4]);
  if (cap <= 0 || cap > INFTY / SCALE)
    throw runtime_error("bad cap");
  cap *= SCALE;
  auto f = split(buf, '/');
  if (f.size() != 6 || f[0] != "P1" || m < 1 || m > 64 || k < 1 || k > stoi(f[2]) || cap <= 0)
    throw runtime_error("invalid input");
  auto regions = split(f[3], ';'), cuts = split(f[5], ';');
  vector<Region> R(k);
  Mask universe = 0;
  Cost mass = 0;
  for (int r = 0; r < k; ++r)
    for (auto &a : split(regions.at(r), ','))
      R[r].loc |= bit(stoi(a));
  for (auto &line : cuts) {
    auto z = split(line, ',');
    int r = stoi(z.at(1)), t = stoi(z[0]);
    if (t < 0 || t > 3 || z.size() != 7 || r < 0 || r >= stoi(f[2]))
      throw runtime_error("expected triangle pool");
    Mask vars = 0, ones = 0;
    for (int j = 0; j < 3; j++) {
      auto b = bit(stoi(z[j + 4]));
      vars |= b;
      universe |= b;
      if (t == j)
        ones |= b;
    }
    if (pop(vars) != 3)
      throw runtime_error("repeated member");
    if (r >= k)
      continue;
    double mu = stod(z[3]);
    if (!isfinite(mu) || mu < 0 || mu > 1e10)
      throw runtime_error("unsupported weight");
    // Two downward ulps before rounding down to a millionth, to cover decimal reading and
    // multiplication.
    if (mu == 0)
      continue;
    Cost w = static_cast<Cost>(nextafter(nextafter(mu, 0.) * SCALE, 0.));
    if (!w)
      continue;
    if (w > INFTY / 16 - mass)
      throw runtime_error("weight overflow");
    mass += w;
    R[r].terms.push_back({vars, ones, w});
    R[r].terms.push_back({vars, vars ^ ones, w});
  }
  if (pop(universe) > m)
    throw runtime_error("free count below number of active members");
  if (cuts.size() != stoul(f[4]) || regions.size() != stoul(f[2]) || (f[1] != "1" && f[1] != "0"))
    throw runtime_error("bad pool");
  Join j{R, cap, vector<Mask>(k), {}};
  j.m = m;
  if (argc >= 7) {
    j.load(argv[5], argv[6], stoi(f[1]));
    if (universe & ~j.freeIds)
      throw runtime_error("not free");
    universe = j.freeIds;
    if (argc >= 10) {
      j.within = within;
      j.target = stoll(argv[7]);
      j.glStart = stoi(argv[8]);
      j.glStep = stoi(argv[9]);
      if (j.glStart < 1 || j.glStep < 1)
        throw runtime_error("invalid GL options");
    }
  } else {
    for (auto &r : R)
      j.freeCells |= r.loc;
    if (pop(j.freeCells) > m)
      throw runtime_error("too many cells");
    for (int i = 0; pop(j.freeCells) < m; i++)
      j.freeCells |= bit(i);
  }
  // Rename the member IDs to a dense set of m slots, padding with unconstrained objects if
  // necessary.
  auto remap = [&](Mask bits) {
    Mask res = 0;
    while (bits) {
      Mask b = bits & (-bits);
      res |= bit(pop(universe & (b - 1)));
      bits ^= b;
    }
    return res;
  };
  for (int i = 0; i < k; i++) {
    auto &r = R[i];
    r.m = m;
    for (auto &c : r.terms) {
      c.vars = remap(c.vars);
      c.ones = remap(c.ones);
    }
    try {
      r.enumerate(0, 0, cap);
      sort(r.masks.begin(), r.masks.end());
    } catch (const Deferred &) {
      r.deferred = true;
      r.masks.clear();
    }
    cout << "region " << i << " cardinality " << pop(r.loc)
         << (r.deferred ? " deferred " : " masks ") << r.masks.size() << " nodes " << r.nodes
         << " cpu " << double(clock()) / CLOCKS_PER_SEC << endl;
  }
  if (j.glStart) {
    // Start with high-price partitions on clustered instances.
    auto mass = [](const Region &r) {
      Cost w = 0;
      for (auto &c : r.terms)
        w += c.weight;
      return w;
    };
    stable_sort(R.begin(), R.end(),
                [&](const Region &a, const Region &b) { return mass(a) > mass(b); });
  }
  j.search(0, 0, {{m == 64 ? ~Mask(0) : bit(m) - 1, j.freeCells}});
  if (j.n) {
    cout << "checked " << j.checked << " lower "
         << (j.lowMin < INFTY ? to_string(j.lowMin) : "infinity") << " gl " << j.calls << " pruned "
         << j.pruned << " cap " << cap / SCALE << " nodes " << j.nodes << " cpu "
         << double(clock()) / CLOCKS_PER_SEC << endl;
    return 0;
  }
  cout << fixed << setprecision(6) << "lower bound " << double(j.best) / SCALE << " nodes "
       << j.nodes << " cpu " << double(clock()) / CLOCKS_PER_SEC << endl;
  if (!j.witness.empty()) {
    cout << "witness (dense mask indices)";
    for (auto a : j.witness)
      cout << " " << a;
    cout << endl;
  }
}
