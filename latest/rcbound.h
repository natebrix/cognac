#ifndef RCBOUND_H
#define RCBOUND_H

#include "mat.h"
#include <memory>
#include <vector>

// At one fully certified iterate, for every admissible permutation with
// lifted indicator y=(1, vec(X)), f >= offset + y' matrix y / 256.
// matrix = floor(256 M), dense row-major, assignment i:j at 1 + i*m + j.
// poly is the unscaled exact-LAP GL value of M from that same iterate.
struct RCCertificate {
  int m = 0;
  std::vector<long long> matrix;
  long long offset = 0;
  double poly = 0;
  double cpu = 0;  // extra CP certificate time (included in the cut phase)
};

// A node-local, integer two-level GL postprocessor. Never shares state with
// the DNN solve. Pass exactly the reduced problem used for the certificate.
class RCBound {
public:
  static constexpr int max_free = 60;  // dimension of the reduced problem
  RCBound();
  ~RCBound();

  // False disables all searches. A successful init retains no input pointers.
  bool init(const RCCertificate &cert, const MAT *A, const MAT *B, const MAT *C,
            double shift, double cutoff);
  // Apply only finished stages within max_nodes visits, preserving base.
  // If a finished stage proves its own minimum below target, also
  // return a minimizing local A-row -> B-column permutation.
  double improve(double base, int max_nodes, std::vector<int> *completion = nullptr);
  // Test the final target directly, without a starting bound. True proves
  // every completion exceeds cutoff. An interrupted search returns false.
  bool fathom(int max_nodes);
  // True proves that every completion of this local A-row:B-column
  // assignment exceeds cutoff. A visit limit leaves the child open.
  bool exclude(int row, int col, int max_nodes);

  long long nodes = 0, leaves = 0;  // cumulative visits including interruptions
private:
  struct Impl;
  std::unique_ptr<Impl> impl;
};

#endif
