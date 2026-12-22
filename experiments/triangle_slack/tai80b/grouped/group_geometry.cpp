// Read gzip-decoded c7-pool.txt.gz on stdin. Offline diagnostics only.
// All scores are attained excesses over the reference, never pruning bounds.
#include "line_probe.h"
#include <random>

using Witness = std::pair<Cost, Perm>;
using Table = std::vector<std::vector<Witness>>;
using Blocks = std::vector<std::vector<int>>;
constexpr Cost gap = 16454412;

void verify(const Instance& q, const Witness& w, int i, int j) {
    auto sorted = w.second;
    std::sort(sorted.begin(), sorted.end());
    if ((int)sorted.size() != q.n) throw std::runtime_error("Incomplete witness");
    for (int r=0; r<q.n; ++r)
        if (sorted[r] != r) throw std::runtime_error("Bad permutation");
    if (w.second[i] != j || q.cost(w.second)-q.value != w.first)
        throw std::runtime_error("Fix or score mismatch");
}

// Force every assignment by one exchange from each witness. A swap
// gives both directed fixes. Keep the first attaining permutation on a tie.
Table sweep(const Instance& q) {
    Table best(q.n, std::vector<Witness>(q.n, {INT64_MAX, {}}));
    int count = 0;
    Perm p(q.n);
    while (std::cin >> p[0]) {
        for (int k=1; k<q.n; ++k) if (!(std::cin >> p[k])) throw std::runtime_error("Short input");
        for (int k:p) if (k < 0 || k >= q.n) throw std::runtime_error("Range");
        Cost e = q.cost(p) - q.value;
        verify(q, {e,p}, 0, p[0]);
        ++count;
        for (int i=0; i<q.n; ++i) for (int j=i; j<q.n; ++j) {
            Cost cost = e + (i==j ? 0 : q.delta(p,i,j));
            auto &a = best[i][p[j]], &b = best[j][p[i]];
            if (cost >= a.first && cost >= b.first) continue;
            std::swap(p[i], p[j]);
            if (cost < a.first) a = {cost,p};
            if (cost < b.first) b = {cost,p};
            std::swap(p[i], p[j]);
        }
    }
    if (count != 14711) throw std::runtime_error("Pool size");
    for (int i=0; i<q.n; ++i) for (int j=0; j<q.n; ++j) verify(q,best[i][j],i,j);
    return best;
}

// Hold i:j for another 1,500 tabu moves, keeping the input if none improves.
// For disjoint swaps only the terms through the two moved rows change.
Witness refine(const Instance& q, int i, int j, Witness best) {
    std::mt19937 rng(54321 + i*q.n + j);
    Perm free, p = best.second;
    for (int r=0; r<q.n; ++r) if (r!=i) free.push_back(r);
    Cost value = best.first;
    Matrix d(q.n,std::vector<Cost>(q.n)), until(d);
    for (int a:free) for (int b:free) if (a<b) d[a][b] = q.delta(p,a,b);
    for (int t=1; t<=1500; ++t) {
        Cost change = INT64_MAX;
        int a = -1, b = -1;
        for (int r:free) for (int s:free) if (r<s && d[r][s] < change) {
            if (value+d[r][s] >= best.first && (until[r][p[s]]>=t || until[s][p[r]]>=t)) continue;
            change=d[r][s]; a=r; b=s;
        }
        if (a < 0) break;
        until[a][p[a]] = t+5+rng()%13;
        until[b][p[b]] = t+5+rng()%13;
        value += change;
        const auto &x=q.flow[p[a]], &y=q.flow[p[b]];
        std::swap(p[a], p[b]);
        if (value < best.first) best={value,p};
        for (int r:free) for (int s:free) if (r<s) {
            if (r==a || r==b || s==a || s==b) d[r][s]=q.delta(p,r,s);
            else d[r][s] += (q.a[r][a]-q.a[s][a]-q.a[r][b]+q.a[s][b]) *
                            (y[p[s]]-x[p[s]]-y[p[r]]+x[p[r]]);
        }
    }
    verify(q,{value,p},i,j);
    verify(q,best,i,j);
    return best;
}

Blocks components(const Instance& q, int threshold) {
    Perm id(q.n);
    std::iota(id.begin(),id.end(),0);
    for (int i=0; i<q.n; ++i) for (int j=0; j<i; ++j)
        if (q.a[i][j] <= threshold && id[i]!=id[j]) {
            int from=std::max(id[i],id[j]), to=std::min(id[i],id[j]);
            std::replace(id.begin(),id.end(),from,to);
        }
    Blocks blocks;
    for (int i=0; i<q.n; ++i) if (id[i]==i) {
        blocks.emplace_back();
        for (int j=0; j<q.n; ++j) if (id[j]==i) blocks.back().push_back(j);
    }
    return blocks;
}

// Count all rows in each block containing at least one near witness.
int coverage(const Table& best, int j, const Blocks& blocks) {
    int count=0;
    for (const auto& rows:blocks)
        if (std::any_of(rows.begin(),rows.end(),[&](int i){return best[i][j].first <= gap;}))
            count += rows.size();
    return count;
}

int main() {
    Instance q("tai80b");
    if (q.value-801960631 != gap) return 2;
    auto best = sweep(q);
    std::cout << "distance ceiling | blocks | minimum covered rows | columns | c7 c25 c30\n";
    for (int threshold:{0,42,58,91,139,140,168,267}) {
        auto blocks = components(q,threshold);
        std::map<int,Perm> counts;
        for (int j=0; j<q.n; ++j) counts[coverage(best,j,blocks)].push_back(j);
        std::cout << threshold << " | " << blocks.size() << " | " << counts.begin()->first << " |";
        for (int j:counts.begin()->second) std::cout << " " << j;
        std::cout << " |";
        for (int j:{7,25,30}) std::cout << " " << coverage(best,j,blocks);
        std::cout << "\n";
    }
    auto blocks = components(q,91);
    // Maximum over unions of whole blocks containing at least 20 rows
    // of the smallest observed excess in the union.
    std::vector<std::pair<Cost,int>> margins;
    for (int j=0; j<q.n; ++j) {
        std::vector<Cost> v;
        for (const auto& rows:blocks) {
            Cost lo = INT64_MAX;
            for (int i:rows) lo=std::min(lo,best[i][j].first);
            v.insert(v.end(), rows.size(), lo);
        }
        std::sort(v.rbegin(),v.rend());
        margins.emplace_back(v[19],j);
    }
    std::sort(margins.rbegin(),margins.rend());
    std::cout << "best packet margins at 20 or more rows\n";
    for (int k=0; k<3; ++k)
        std::cout << "c" << margins[k].second << " " << margins[k].first << "\n";
    for (int j:{7,25}) {
        std::cout << "column " << j << ", minimum before tabu, minimum and maximum after, rows\n";
        for (const auto& rows:blocks) {
            Cost before=INT64_MAX, lo=INT64_MAX, hi=INT64_MIN;
            for (int i:rows) {
                before=std::min(before,best[i][j].first);
                auto w=refine(q,i,j,best[i][j]);
                lo=std::min(lo,w.first); hi=std::max(hi,w.first);
                if (i==4 && j==7) std::cout << "4:7 after tabu " << w.first << "\n";
            }
            std::cout << before << " " << lo << " " << hi << " |";
            for (int i:rows) std::cout << " " << i;
            std::cout << "\n";
        }
    }
}
