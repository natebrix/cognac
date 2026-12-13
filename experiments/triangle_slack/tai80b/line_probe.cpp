// Offline feasible witnesses for possible root partitions. No solver input or pruning.
#include <algorithm>
#include <array>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <map>
#include <numeric>
#include <stdexcept>
#include <string>
#include <vector>

using Cost = std::int64_t;
using Perm = std::vector<int>;
using Matrix = std::vector<std::vector<Cost>>;
using Pool = std::map<Perm, Cost>;

struct Instance {
    int n;
    Cost value;
    Matrix a, b, flow;
    Perm ref;

    explicit Instance(const std::string& name) {
        std::ifstream data("qaplib/" + name + ".dat"), sol("QAPSOLN/" + name + ".sln");
        int m;
        if (!(data >> n && sol >> m >> value) || m != n || (n != 60 && n != 80))
            throw std::runtime_error("Run from the Cognac root with both QAPLIB instances");
        ref.resize(n);
        for (auto& x : ref) {
            if (!(sol >> x)) throw std::runtime_error("Incomplete permutation");
            --x;
        }
        auto sorted = ref;
        std::sort(sorted.begin(), sorted.end());
        for (int i = 0; i < n; ++i)
            if (sorted[i] != i) throw std::runtime_error("Invalid permutation");
        for (auto matrix : {&a, &b}) {
            matrix->assign(n, std::vector<Cost>(n));
            for (auto& row : *matrix)
                for (auto& v : row)
                    if (!(data >> v)) throw std::runtime_error("Incomplete input");
        }
        flow = b;
        for (int i = 0; i < n; ++i)
            for (int j = 0; j < n; ++j) {
                if (a[i][j] != a[j][i] || a[i][i]) throw std::runtime_error("Expected a distance matrix");
                flow[i][j] += b[j][i];
            }
        if (cost(ref) != value) throw std::runtime_error("Reference mismatch");
    }

    Cost cost(const Perm& p) const {
        Cost v = 0;
        for (int i = 0; i < n; ++i)
            for (int j = 0; j < n; ++j) v += a[i][j] * b[p[i]][p[j]];
        return v;
    }

    // Combine the two directions only for the swap calculation. The mutual
    // contribution of i and j does not change because a is symmetric.
    Cost delta(const Perm& p, int i, int j) const {
        Cost d = 0;
        const auto& x = flow[p[i]];
        const auto& y = flow[p[j]];
        for (int k = 0; k < n; ++k)
            if (k != i && k != j) d += (a[i][k] - a[j][k]) * (y[p[k]] - x[p[k]]);
        return d;
    }

    void descend(Perm p, int fixed, Pool& pool) const {
        Cost total = cost(p);
        for (;;) {
            int r = -1, s = -1;
            Cost best = 0;
            for (int i = 0; i < n; ++i) if (i != fixed)
                for (int j = i+1; j < n; ++j) if (j != fixed) {
                    Cost d = delta(p, i, j);
                    if (d < best) { best = d; r = i; s = j; }
                }
            if (r < 0) break;
            std::swap(p[r], p[s]);
            total += best;
        }
        if (cost(p) != total) throw std::runtime_error("Swap delta mismatch");
        pool[p] = total - value;
    }
};

void summarize(const Instance& q, const Pool& pool) {
    Matrix best(q.n, std::vector<Cost>(q.n, INT64_MAX));
    for (const auto& [p, excess] : pool)
        for (int i = 0; i < q.n; ++i) best[i][p[i]] = std::min(best[i][p[i]], excess);
    std::cout << "Distinct permutations through 0.05%, 0.10%, 0.20%";
    for (int k : {2000, 1000, 500})
        std::cout << " " << std::count_if(pool.begin(), pool.end(),
                                         [&](const auto& w) { return w.second <= q.value/k; });
    std::cout << "\nLine    Children through each tolerance    Best excess in first three distinct children\n";
    Cost largest = -1;
    std::vector<std::string> leaders;
    for (char side : {'r','c'}) for (int i = 0; i < q.n; ++i) {
        std::vector<Cost> scores;
        for (int j = 0; j < q.n; ++j) scores.push_back(side == 'r' ? best[i][j] : best[j][i]);
        std::sort(scores.begin(), scores.end());
        if (scores.back() == INT64_MAX) throw std::runtime_error("Missing assignment");
        auto id = side + std::to_string(i);
        if (scores[2] > largest) { largest = scores[2]; leaders.clear(); }
        if (scores[2] == largest) leaders.push_back(id);
        if (q.n == 60 ? id == "r44" : (id == "r6" || id == "r10" || id == "c20")) {
            std::cout << id << "   ";
            for (int k : {2000, 1000, 500})
                std::cout << " " << std::upper_bound(scores.begin(), scores.end(), q.value/k) - scores.begin();
            std::cout << "                           " << scores[0] << " " << scores[1] << " " << scores[2] << "\n";
        }
    }
    std::cout << "Largest third excess " << largest << " on";
    for (const auto& id : leaders) std::cout << " " << id;
    std::cout << "\n";
}

int main() {
    for (std::string name : {"tai60b", "tai80b"}) {
        Instance q(name);
        Pool pool;
        std::array<int, 2> counts{};
        std::vector<bool> touched(q.n);
        for (int i = 0; i < q.n; ++i) for (int j = 0; j < q.n; ++j) {
            Perm p = q.ref;
            std::swap(p[i], p[j]);
            if (i < j) {
                Cost d = q.cost(p) - q.value;
                if (d <= q.value/10000) ++counts[0];
                if (d <= q.value/2000) { ++counts[1]; touched[i] = touched[j] = true; }
            }
            // Hold the assignment on i. The reverse ordered pair holds j.
            q.descend(p, i, pool);
        }
        std::cout << name << " single swaps through 0.01% and 0.05% " << counts[0] << " " << counts[1]
                  << " of " << q.n*(q.n-1)/2 << ", rows touched at 0.05% "
                  << std::count(touched.begin(), touched.end(), true) << "\n";
        summarize(q, pool);
        if (q.n != 80) continue;

        // Challenge the selected lines with perturbed starts. Keep every witness.
        std::uint32_t state = 12345;
        auto next = [&]() { state = 1664525u * state + 1013904223u; return int(state % q.n); };
        for (std::string line : {"c20", "r10", "r6"}) {
            int id = std::stoi(line.substr(1));
            for (int j = 0; j < q.n; ++j) {
                int fixed = line[0] == 'r' ? id : j;
                int target = line[0] == 'c' ? id : j;
                auto other = std::find(q.ref.begin(), q.ref.end(), target) - q.ref.begin();
                for (int run = 1; run <= 15; ++run) {
                    Perm p = q.ref;
                    std::swap(p[fixed], p[other]);
                    for (int k = 0; k < 1 + run%5; ++k) {
                        int a = next(), b = next();
                        if (a != fixed && b != fixed) std::swap(p[a], p[b]);
                    }
                    q.descend(p, fixed, pool);
                }
            }
        }
        std::cout << "With 15 additional starts per child on c20, r10 and r6\n";
        summarize(q, pool);
    }
}
