#pragma once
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
        if (!(data >> n && sol >> m >> value) || m != n || (n != 60 && n != 80 && n != 100))
            throw std::runtime_error("Run from the Cognac root with the QAPLIB instance");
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
