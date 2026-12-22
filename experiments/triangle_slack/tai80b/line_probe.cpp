// Offline feasible witnesses for possible root partitions. No solver input or pruning.
#include "line_probe.h"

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

// With --pool INSTANCE [rN cN ...], emit the distinct feasible witnesses
// for one instance, including perturbed starts on any requested lines.
int main(int argc, char **argv) {
    const bool dump = argc > 1;
    std::vector<std::string> names{"tai60b", "tai80b"}, lines{"c20", "r10", "r6"};
    if (dump) {
        if (argc < 3 || std::string(argv[1]) != "--pool") return 2;
        names = {argv[2]};
        lines.assign(argv + 3, argv + argc);
    }
    for (const auto& name : names) {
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
        if (!dump) {
            std::cout << name << " single swaps through 0.01% and 0.05% " << counts[0] << " " << counts[1]
                      << " of " << q.n*(q.n-1)/2 << ", rows touched at 0.05% "
                      << std::count(touched.begin(), touched.end(), true) << "\n";
            summarize(q, pool);
            if (q.n != 80) continue;
        }

        // Challenge the selected lines with perturbed starts. Keep every witness.
        std::uint32_t state = 12345;
        auto next = [&]() { state = 1664525u * state + 1013904223u; return int(state % q.n); };
        for (const auto& line : lines) {
            if (line.size() < 2 || (line[0] != 'r' && line[0] != 'c')) return 2;
            int id = std::stoi(line.substr(1));
            if (id < 0 || id >= q.n) return 2;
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
        if (dump) {
            for (const auto& [p, excess] : pool) {
                std::cout << excess;
                for (int col : p) std::cout << " " << col;
                std::cout << "\n";
            }
            continue;
        }
        std::cout << "With 15 additional starts per child on c20, r10 and r6\n";
        summarize(q, pool);
    }
}
