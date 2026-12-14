// Experimental member functions of RCBound::Impl. See build.py.
// The RC certificate and true QAP are independent necessary conditions.
// All true costs below are in quarters, including the diagonal terms.
std::unique_ptr<Matrix[]> true_levels;
bool nonnegative;

void start_true()
{
  if (!true_levels) true_levels.reset(new Matrix[m + 1]);
  nonnegative = true;
  for (int i = 0; i < m; ++i)
    for (int j = 0; j < m; ++j) {
      if (i != j && (a2[i][j] < 0 || b2[i][j] < 0)) nonnegative = false;
      true_levels[m][i][j] = 4 * linear[i][j] + b2[i][i] * a2[j][j];
    }
}

template<class Bits>
void charge(int i, int j, Bits rows, Bits cols, int k)
{
  // k rows remain. Interactions with i are now linear in each future choice.
  for (Bits f = rows; f; f &= f - 1) {
    int r = first(f);
    for (Bits g = cols; g; g &= g - 1) {
      int c = first(g);
      true_levels[k][r][c] = true_levels[k+1][r][c] +
        b2[i][r] * a2[j][c] + b2[r][i] * a2[c][j];
    }
  }
}

// Only directed off-diagonal terms *among free indices*. In each row,
// opposite sorts minimize its interaction over all bijections of the rest.
// Both directions belong to the original objective, even for asymmetric B.
template<class Bits>
void gl_tail(Bits rows, Bits cols, int k, const Bits *domain, Matrix &q)
{
  constexpr int small = 16;
  I flows[small][small], distances[small][small];
  int ii[N], jj[N], n = 0;
  for (Bits f = rows; f; f &= f - 1) {
    int r = first(f), h = 0;
    ii[r] = n;
    for (Bits g = rows ^ (Bits(1)<<r); g; g &= g - 1)
      flows[n][h++] = b2[r][first(g)];
    std::sort(flows[n], flows[n] + h);
    ++n;
  }
  n = 0;
  for (Bits f = cols; f; f &= f - 1) {
    int c = first(f), h = 0;
    jj[c] = n;
    for (Bits g = cols ^ (Bits(1)<<c); g; g &= g - 1)
      distances[n][h++] = a2[c][first(g)];
    std::sort(distances[n], distances[n] + h);
    ++n;
  }
  for (Bits f = rows; f; f &= f - 1) {
    int r = first(f);
    for (Bits g = domain[r]; g; g &= g - 1) {
      int c = first(g);
      I v = true_levels[k][r][c];
      for (int t = 0; t < k-1; ++t)
        v += flows[ii[r]][t] * distances[jj[c]][k-2-t];
      q[r][c] = v;
    }
  }
}

// On an allowed graph, price each row, then each column net of the row
// prices. Sum is a dual-feasible LAP value. A selected edge must be able
// to pay its own reduced cost out of the slack. Signed costs are allowed.
template<class Bits>
bool filter(Bits rows, Bits cols, Bits *domain, const Matrix &a, I budget)
{
  I u[N], v[N], sum = 0;
  for (Bits g = cols; g; g &= g - 1) v[first(g)] = inf;
  for (Bits f = rows; f; f &= f - 1) {
    int r = first(f);
    I low = inf;
    for (Bits g = domain[r]; g; g &= g - 1)
      low = std::min(low, a[r][first(g)]);
    if (low == inf) return false;
    u[r] = low;
    sum += low;
    for (Bits g = domain[r]; g; g &= g - 1) {
      int c = first(g);
      v[c] = std::min(v[c], a[r][c] - low);
    }
  }
  if (sum > budget) return false;
  for (Bits g = cols; g; g &= g - 1) {
    I z = v[first(g)];
    if (z == inf || (sum += z) > budget) return false;
  }
  const I slack = budget - sum;
  Bits covered = 0;
  for (Bits f = rows; f; f &= f - 1) {
    int r = first(f);
    Bits ok = 0;
    for (Bits g = domain[r]; g; g &= g - 1) {
      int c = first(g);
      if (a[r][c] - u[r] - v[c] <= slack) ok |= g & -g;
    }
    if (!ok) return false;
    domain[r] = ok;
    covered |= ok;
  }
  return covered == cols;
}

// 2: both RC duals and sides, 3: add the true linear relaxation,
// 4: additionally use directed GL on small tails.
// 5, 6 and 7 repeat those three tests with the flow tie break.
template<int mode, class Bits>
bool joint(Bits rows, Bits cols, I remaining, const Matrix &cost, I fixed,
           I &best, int &left, RCBound &stats)
{
  if (!left) return false;
  --left;
  ++stats.nodes;
  if (remaining < 0) return true;
  if (!rows) {
    ++stats.leaves;
    const I q = evaluate();
    if (q < best) {
      best = q;
      for (int r = 0; r < m; ++r) minimizing[chosen[r]] = r;
    }
    return true;
  }
  Bits domain[N];
  const int k = size_of_mask(rows);
  for (Bits f = rows; f; f &= f - 1) domain[first(f)] = cols;
  if (!filter(rows, cols, domain, cost, remaining)) return true;
  if constexpr (mode % 3 != 2) {
    I room = 4 * (best - 1) - fixed;
    if (nonnegative && !filter(rows, cols, domain, true_levels[k], room)) return true;
    if (mode % 3 == 1 && k > 1 && k <= 16 && k <= trial_tail) {
      // levels[0] is scratch at k >= 2. It never aliases this node's cost.
      gl_tail(rows, cols, k, domain, levels[0]);
      if (!filter(rows, cols, domain, levels[0], room)) return true;
    }
  }
  int pick = -1, count = m + 1;
  I high = -1;
  bool column = false;
  Bits options = 0;
  for (Bits f = rows; f; f &= f - 1) {
    int r = first(f), n = size_of_mask(domain[r]);
    if (n > count) continue;
    // For a tie on the B side, move the largest remaining interaction
    // into fixed-to-free costs first. This changes order, never feasibility.
    I strength = 0;
    if constexpr (mode >= 5) {
      for (Bits g = rows ^ (Bits(1)<<r); g; g &= g - 1) {
        int t = first(g);
        strength += std::abs(b2[r][t]) + std::abs(b2[t][r]);
      }
    }
    if (n < count || strength > high) {
      pick = r; count = n; options = domain[r]; high = strength;
    }
  }
  if (count > 1) {
    Bits inverse[N];
    for (Bits g = cols; g; g &= g - 1) inverse[first(g)] = 0;
    for (Bits f = rows; f; f &= f - 1)
      for (Bits g = domain[first(f)]; g; g &= g - 1)
        inverse[first(g)] |= f & -f;
    for (Bits g = cols; g; g &= g - 1) {
      int c = first(g), n = size_of_mask(inverse[c]);
      if (n < count) { pick = c; count = n; options = inverse[c]; column = true; }
    }
  }
  Matrix &next = levels[k-1];
  for (Bits g = options; g; g &= g - 1) {
    int i = column ? first(g) : pick, j = column ? pick : first(g);
    Bits rest = rows ^ (Bits(1)<<i), free = cols ^ (Bits(1)<<j);
    fix(i, j, rest, free, cost, next);
    I next_fixed = fixed;
    if constexpr (mode % 3 != 2) {
      next_fixed += true_levels[k][i][j];
      charge(i, j, rest, free, k-1);
    }
    if (!joint<mode>(rest, free, remaining - cost[i][j], next, next_fixed,
                     best, left, stats)) return false;
  }
  return true;
}

template<class Bits>
bool visit_trial(Bits rows, Bits cols, I remaining, const Matrix &cost,
                 I &best, int &left, RCBound &stats, int row, int col)
{
  if (trial_mode < 2) return visit(rows, cols, remaining, cost, best, left, stats);
  if (trial_mode == 2)
    return joint<2>(rows, cols, remaining, cost, 0, best, left, stats);
  if (trial_mode == 5)
    return joint<5>(rows, cols, remaining, cost, 0, best, left, stats);
  try {
    start_true();
  } catch (const std::bad_alloc &) {
    return visit(rows, cols, remaining, cost, best, left, stats);
  }
  I fixed = 4 * shift;
  if (row >= 0) {
    fixed += true_levels[m][col][row];
    charge(col, row, rows, cols, m-1);
  }
  if (trial_mode == 3)
    return joint<3>(rows, cols, remaining, cost, fixed, best, left, stats);
  if (trial_mode == 6)
    return joint<6>(rows, cols, remaining, cost, fixed, best, left, stats);
  if (trial_mode == 7)
    return joint<7>(rows, cols, remaining, cost, fixed, best, left, stats);
  return joint<4>(rows, cols, remaining, cost, fixed, best, left, stats);
}
