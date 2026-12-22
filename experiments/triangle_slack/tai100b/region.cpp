// Exhaustive local test: rearrange the six isolated sites and up to two
// others. Keep each permutation only in the subproblem for which ALL
// selected outside sites actually move. No bound on larger moves.
#include "../tai80b/line_probe.h"

struct Result {
    Cost excess = INT64_MAX;
    Perm witness;
};

struct Neighborhood {
    Instance q{"tai100b"};
    int sites[8] = {26, 27, 28, 29, 30, 99}, choice[8]{};
    int m = 6;
    Cost linear[8][8], pair[8][8][8][8];
    Result best[4];
    Cost total[3]{}, close[3]{};

    void visit(int k, int free, Cost val) {
        if (k == m) {
            ++total[m - 6];
            if (val <= q.value/1000) ++close[m - 6];
            // Membership of the inner five, all six, and facility 88.
            bool core = true, six = true, inside = false;
            for (int i = 0; i < 6; ++i) {
                if (i < 5 && choice[i] >= 5) core = false;
                if (choice[i] >= 6) six = false;
                if (!choice[i]) inside = true;
            }
            bool use[] = {true, !core, !six, !inside};
            for (int b = 0; b < 4; ++b) if (use[b] && val < best[b].excess) {
                Perm p(q.ref);
                for (int i = 0; i < m; ++i) p[sites[i]] = q.ref[sites[choice[i]]];
                if (q.cost(p) != q.value + val) throw std::runtime_error("bad delta");
                best[b] = {val, p};
            }
            return;
        }
        for (int mask = free; mask; mask &= mask - 1) {
            int x = __builtin_ctz(mask);
            if (k >= 6 && x == k) continue;
            Cost v = val + linear[k][x];
            for (int j = 0; j < k; ++j) v += pair[k][x][j][choice[j]];
            choice[k] = x;
            visit(k + 1, free ^ (1 << x), v);
        }
    }

    void run(int count) {
        m = count;
        std::vector<bool> moving(q.n);
        for (int i = 0; i < m; ++i) moving[sites[i]] = true;
        // Store differences from the reported solution. Distances are
        // symmetric with zero diagonal. Charge both flows once per pair.
        for (int i = 0; i < m; ++i) for (int x = 0; x < m; ++x) {
            int u = q.ref[sites[i]], a = q.ref[sites[x]];
            linear[i][x] = 0;
            for (int t = 0; t < q.n; ++t) if (!moving[t])
                linear[i][x] += q.a[sites[i]][t] * (q.flow[a][q.ref[t]] - q.flow[u][q.ref[t]]);
            for (int j = 0; j < i; ++j) for (int y = 0; y < m; ++y)
                pair[i][x][j][y] = q.a[sites[i]][sites[j]] *
                    (q.flow[a][q.ref[sites[y]]] - q.flow[u][q.ref[sites[j]]]);
        }
        visit(0, (1 << m) - 1, 0);
    }

    void report(int outside) const {
        const char *titles[] = {"best", "change core", "change six", "move 88 out"};
        std::cout << "up to " << outside << " outside sites, new permutations " << total[outside]
                  << ", of which within 0.10% " << close[outside] << "\n";
        for (int b = 0; b < 4; ++b) if (!best[b].witness.empty()) {
            std::cout << titles[b] << "  excess " << best[b].excess;
            for (int i = 0; i < q.n; ++i) if (best[b].witness[i] != q.ref[i])
                std::cout << "  " << i << ":" << best[b].witness[i];
            std::cout << "\n";
        }
    }
};

int main() {
    Neighborhood t;
    if (t.q.n != 100 || t.q.ref[26] != 88) return 1;
    std::vector<int> other;
    for (int i = 0; i < 99; ++i) if (i < 26 || i > 30) other.push_back(i);
    t.run(6);
    t.report(0);
    for (int i : other) { t.sites[6] = i; t.run(7); }
    t.report(1);
    for (int i : other) for (int j : other) if (i < j) {
        t.sites[6] = i; t.sites[7] = j; t.run(8);
    }
    t.report(2);
    if (t.total[0] != 720 || t.total[1] != 94*(5040-720) ||
        t.total[2] != (94*93/2)*(40320-2*5040+720)) return 1;
}
