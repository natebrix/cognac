// One experiment per process. Only the subspace filter degree can change.
struct Study {
  int mode = 3;   // 2 or 3 fixed, 23 finish at 3, 32 finish at 2
  double start = 0;
  int degree = 3, switched = 0;
  struct Sample { int it, degree; double certified, proxy, elapsed; };
  std::vector<Sample> trace;
  void check(int it, int limit, bool regular, double certified, double proxy,
             double cutoff, double elapsed) {
    trace.push_back({it, degree, certified, proxy, elapsed});
    // Once the cut phase recovers the incoming bound and closes 5% of its
    // initial gap, switch on the next step. Reserve at least half the budget
    // for the second degree. A lazy estimate may pick a degree, never a prune.
    if ((mode == 23 || mode == 32) && !switched && regular && it < limit &&
        (proxy >= start + 0.05 * (cutoff - start) || 2 * it >= limit)) {
      switched = it;
      degree = mode % 10;
    }
  }
};
extern Study study;
