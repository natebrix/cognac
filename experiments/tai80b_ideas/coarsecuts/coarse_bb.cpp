// Exact minimum of a coarse QAP: min over assignments c of the n facilities to K clusters with given
// sizes of sum_{a<b} W[a][b] Delta[c_a][c_b]  (W >= 0 symmetric flows B + B', Delta >= 0 symmetric).
// Depth-first branch and bound; the bound at a node is the cost among the assigned facilities, plus
// for the unassigned ones their cheapest attachment to the assigned ones over the clusters with room
// (with the capacity regrets), plus half of what each unassigned facility must pay to the unassigned
// partners that cannot share its cluster (all but the cap-1 heaviest, at the cluster's smallest distance
// to another cluster; needs a zero diagonal in Delta, else min(Delta) on every unassigned pair).
// Integer data, the halves kept as doubled integers: the result is exact.
//   coarse_bb FILE [NODE_LIMIT [DEPTH]]     FILE: n K, sizes, W (n x n), Delta (K x K), incumbent value (or -1)
// With DEPTH > 0 the search stops at that depth and prints a rigorous lower bound: the smallest bound of
// the nodes left open there (or the incumbent, if smaller).
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <numeric>
#include <vector>
using namespace std;
typedef long long ll;
int n, K;
vector<int> sz, ord, cap, asg;
vector<vector<ll>> W, D;
vector<ll> restpairs;            // sum of W over pairs among ord[t..]
ll best, dmin, nodes = 0, limit = 0;
bool zdiag = false;
int maxdepth = 0; ll frontier2 = (ll)8e18, nfrontier = 0;   // doubled bound of the open nodes at maxdepth
vector<ll> off;                  // smallest distance from cluster k to another cluster
vector<int> bestc;
vector<vector<ll>> inc;          // inc[a][k]: cost of putting a in k against the assigned ones
bool stopped = false;

void dfs(int t, ll P)
{
  if (stopped) return;
  if (limit && ++nodes > limit) { stopped = true; return; }
  if (t == n) { if (P < best) { best = P; bestc = asg; } return; }
  // bound (doubled: lb2 = 2 x bound)
  ll lb2 = 2 * (P + dmin * restpairs[t]);
  const ll best2 = 2 * best;
  static vector<vector<ll>> reg; reg.assign(K, {});
  static vector<ll> ws;
  for (int u = t; u < n && lb2 < best2; u++) {
    const int a = ord[u];
    ll tot = 0;
    if (zdiag) {
      ws.clear();
      for (int x = t; x < n; x++) if (x != u && W[a][ord[x]]) { ws.push_back(W[a][ord[x]]); tot += W[a][ord[x]]; }
      sort(ws.begin(), ws.end(), greater<ll>());
      for (size_t i = 1; i < ws.size(); i++) ws[i] += ws[i - 1];
    }
    ll m1 = -1, m2 = -1; int k1 = -1;
    for (int k = 0; k < K; k++) if (cap[k] > 0) {
      ll v = 2 * inc[a][k];
      if (zdiag) {
        const int share = cap[k] - 1;
        const ll top = share <= 0 || ws.empty() ? 0 : ws[min((size_t)share, ws.size()) - 1];
        v += off[k] * (tot - top);
      }
      if (m1 < 0 || v < m1) { m2 = m1; m1 = v; k1 = k; } else if (m2 < 0 || v < m2) m2 = v;
    }
    lb2 += m1;
    if (m2 >= 0) reg[k1].push_back(m2 - m1); else reg[k1].push_back(0);
  }
  if (lb2 >= best2) return;
  for (int k = 0; k < K; k++) if ((int)reg[k].size() > cap[k]) {
    sort(reg[k].begin(), reg[k].end());
    for (int i = 0; i < (int)reg[k].size() - cap[k]; i++) lb2 += reg[k][i];
  }
  if (lb2 >= best2) return;
  if (maxdepth > 0 && t >= maxdepth) { frontier2 = min(frontier2, lb2); nfrontier++; return; }
  const int a = ord[t];
  // children in increasing attachment cost
  vector<pair<ll, int>> ch;
  for (int k = 0; k < K; k++) if (cap[k] > 0) ch.push_back({inc[a][k], k});
  sort(ch.begin(), ch.end());
  // symmetry: empty clusters of the same size with identical Delta rows are not distinguished here (kept simple)
  for (auto &c : ch) {
    const int k = c.second;
    asg[a] = k; cap[k]--;
    for (int u = t + 1; u < n; u++) { const int b = ord[u]; if (W[a][b]) for (int l = 0; l < K; l++) inc[b][l] += W[a][b] * D[l][k]; }
    dfs(t + 1, P + c.first);
    for (int u = t + 1; u < n; u++) { const int b = ord[u]; if (W[a][b]) for (int l = 0; l < K; l++) inc[b][l] -= W[a][b] * D[l][k]; }
    cap[k]++; asg[a] = -1;
  }
}

int main(int argc, char **argv)
{
  FILE *f = fopen(argv[1], "r");
  if (!f || fscanf(f, "%d %d", &n, &K) != 2) return 1;
  sz.resize(K); for (int &v : sz) if (fscanf(f, "%d", &v) != 1) return 1;
  W.assign(n, vector<ll>(n)); D.assign(K, vector<ll>(K));
  for (auto &r : W) for (ll &v : r) if (fscanf(f, "%lld", &v) != 1) return 1;
  for (auto &r : D) for (ll &v : r) if (fscanf(f, "%lld", &v) != 1) return 1;
  ll inc0; if (fscanf(f, "%lld", &inc0) != 1) return 1;
  if (argc > 2) limit = atoll(argv[2]);
  if (argc > 3) maxdepth = atoi(argv[3]);
  best = inc0 >= 0 ? inc0 + 1 : (ll)4e18;
  dmin = D[0][0]; for (auto &r : D) for (ll v : r) dmin = min(dmin, v);
  zdiag = true; for (int k = 0; k < K; k++) zdiag = zdiag && D[k][k] == 0;
  off.assign(K, 0);
  for (int k = 0; k < K; k++) { ll m = -1; for (int l = 0; l < K; l++) if (l != k && (m < 0 || D[k][l] < m)) m = D[k][l]; off[k] = m; }
  ord.resize(n); iota(ord.begin(), ord.end(), 0);
  vector<ll> deg(n); for (int a = 0; a < n; a++) deg[a] = accumulate(W[a].begin(), W[a].end(), 0LL);
  sort(ord.begin(), ord.end(), [&](int a, int b) { return deg[a] > deg[b]; });
  restpairs.assign(n + 1, 0);
  for (int t = n - 1; t >= 0; t--) { ll s = 0; for (int u = t + 1; u < n; u++) s += W[ord[t]][ord[u]]; restpairs[t] = restpairs[t + 1] + s; }
  cap = sz; asg.assign(n, -1); inc.assign(n, vector<ll>(K, 0));
  dfs(0, 0);
  if (maxdepth > 0 && !stopped) {
    const ll inc = best > inc0 && inc0 >= 0 && bestc.empty() ? inc0 : best;
    const ll lbv = nfrontier ? min(inc, (frontier2 + 1) / 2) : inc;
    printf("LOWER BOUND %lld (incumbent %lld, gap %lld = %.4f%%) depth %d open %lld nodes %lld\n", lbv, inc, inc - lbv,
           100.0 * (inc - lbv) / inc, maxdepth, nfrontier, nodes);
    return 0;
  }
  printf("%s min %lld nodes %lld%s\n", stopped ? "STOPPED" : "EXACT", best > inc0 && inc0 >= 0 && bestc.empty() ? inc0 : best, nodes,
         stopped ? " (node limit: nothing proved)" : "");
  if (!bestc.empty()) { for (int v : bestc) printf("%d ", v); puts(""); }
  return stopped ? 2 : 0;
}
