#include "geo.h"
#include "branch.h"
#include "dnncut.h"

#include <algorithm>
#include <cmath>
#include <ctime>
#include <numeric>

GeoKind geo_select(const MAT *A, bool row, const std::vector<int> &ids,
                   const std::vector<double> &mass, std::vector<int> &members)
{
  members.clear();
  if (ids.size() < 3) return GeoKind::none;
  int peak = ids.front();
  double total = 0;
  for (int i : ids) {
    total += mass[i];
    if (mass[i] > mass[peak]) peak = i;
  }
  if (!(total > 0) || !std::isfinite(total)) return GeoKind::none;
  if (mass[peak] >= .90 * total) {
    for (int i : ids) if (i != peak) members.push_back(i);
    return GeoKind::cell;
  }
  if (row) return GeoKind::none;

  // Columns range over locations. Compute single-linkage components on
  // the original A so that a fixed location can still connect two others.
  const int n = A->m;
  double diameter = 0;
  for (int i = 0; i < n; ++i)
    for (int j = 0; j < i; ++j) {
      const double d = A->me[i][j];
      if (d != A->me[j][i] || d < 0 || !std::isfinite(d)) return GeoKind::none;
      diameter = std::max(diameter, d);
    }
  if (diameter == 0) return GeoKind::none;
  std::vector<int> label(n);
  std::iota(label.begin(), label.end(), 0);
  for (int i = 0; i < n; ++i)
    for (int j = 0; j < i; ++j)
      if (10 * A->me[i][j] <= diameter && label[i] != label[j]) {
        const int from = label[i], to = label[j];
        std::replace(label.begin(), label.end(), from, to);
      }
  std::vector<double> sums(n);
  for (int i : ids) sums[label[i]] += mass[i];
  const int home = std::max_element(sums.begin(), sums.end()) - sums.begin();
  if (sums[home] < .90 * total) return GeoKind::none;
  for (int i : ids) if (label[i] != home) members.push_back(i);
  if (members.size() >= 2) return GeoKind::region;
  members.clear();
  return GeoKind::none;
}

// With the branching line already chosen and RC finished, test one union
// of surviving children. Only a certificate for the entire union prunes.
void geo_screen(const MAT *A, const QAP &reduced, const QAPAssignment &node, BranchLine choice,
                const WarmStart *warm, QAPAssignment *kid, int &kids, int &kept,
                double cutoff, DNNParams par, FILE *trace)
{
  if (kids < 3 || !warm || !warm->dnn || warm->dnn_pool.empty()) return;
  const auto begin = std::clock();
  const bool row = choice.row;
  const int line = choice.index;
  const int n = node.n, m = n - node.nfix;
  const auto &start = *static_cast<const DNNWarm *>(warm->dnn);
  const size_t dim = size_t(m) * m + 1;
  if (start.m != m || start.Y.size() != dim*dim || start.Z.size() != dim*dim ||
      line < 0 || line >= n || !std::equal(node.p, node.p+n, warm->p)) return;

  std::vector<int> rows, cols, ids;
  for (int i = 0; i < n; ++i) {
    if (node.p[i] == NONE) rows.push_back(i);
    if (node.pinv[i] == NONE) cols.push_back(i);
  }
  const auto &axis = row ? rows : cols;
  const auto &domain = row ? cols : rows;
  const int l = std::find(axis.begin(), axis.end(), line) - axis.begin();
  if (l == m) return;
  auto cell = [&](int k) { return row ? l*m+k : k*m+l; };
  std::vector<double> mass(n);
  for (int k = 0; k < m; ++k) {
    const double y = start.Y[(1 + cell(k)) * (dim + 1)];
    if (!std::isfinite(y)) return;
    mass[domain[k]] = std::max(0., y);
  }
  for (int i = 0; i < kids; ++i) {
    const int id = row ? kid[i].p[line] : kid[i].pinv[line];
    if (std::find(domain.begin(), domain.end(), id) == domain.end()) return;
    ids.push_back(id);
  }
  std::vector<int> members;
  const auto kind = geo_select(A, row, ids, mass, members);
  if (kind == GeoKind::none) return;

  DNNPool pool;
  if (!dnn_pool_decode(warm->dnn_pool, pool) || pool.cuts.empty()) return;
  DNNCutParams cp;
  cp.pool_in = &pool;
  cp.side = pool.side;
  cp.other_orig = pool.side ? &rows : &cols;
  // A permutation in any tested child satisfies this mask, including
  // when RC or symmetry has already excluded other assignments.
  std::vector<unsigned char> inside(n), mask(m*m);
  for (int i : members) inside[i] = 1;
  for (int k = 0; k < m; ++k) mask[cell(k)] = !inside[domain[k]];
  par.elim = mask.data();
  par.max_iter = 200;
  par.hopeless_after = 0;
  par.warm_primal = 1;
  par.lazycert = 0;
  int used = 0;
  const auto r = dnn_pool_bound(reduced.A, reduced.B, reduced.C, reduced.shift, cutoff,
                                par, pool.side ? cols : rows, n, cp, &start, nullptr, &used);
  const bool hit = used > 0 && r.status == DNN_FATHOMED && r.certificates > 0 &&
                   std::isfinite(r.lb) && std::isfinite(r.margin) && r.lb > cutoff;
  if (hit) {
    int w = 0;
    for (int i = 0; i < kids; ++i) if (!inside[ids[i]]) {
      if (w != i) kid[w] = kid[i];
      ++w;
    }
    kept -= kids - w;
    kids = w;
  }
  if (trace) {
    fprintf(trace, " | geo %s line %c%d tested %zu removed %zu iters %d lb %.17g target %.17g cpu %.6f ids",
            kind == GeoKind::cell ? "cell" : "region", row ? 'r' : 'c', line, members.size(),
            hit ? members.size() : size_t(0), r.iterations, r.lb, cutoff,
            double(std::clock() - begin)/CLOCKS_PER_SEC);
    for (int i : members) fprintf(trace, " %d", i);
  }
}
