#ifndef RCBOUND_H
#define RCBOUND_H

#include "mat.h"
#include <memory>
#include <vector>

// At one fully certified iterate, for every admissible permutation with
// lifted indicator y=(1, vec(X)), f >= offset + y' matrix y / scale.
// matrix = floor(scale M), dense row-major, assignment i:j at 1 + i*m + j.
// poly is the unscaled exact-LAP GL value of M from that same iterate.
struct RCCertificate {
  static constexpr long long limit = 1000000000000LL;
  static constexpr long long legacy_scale = 256;
  static constexpr long long max_scale = 1LL << 22;  // see budget bound in rcbound.C

  // Scale belongs to this iterate. dnn_scale converts Zc to objective units.
  bool pack(const std::vector<double> &objective, const double *Zc,
            double dnn_scale, bool auto_scale);

  int m = 0;
  long long scale = legacy_scale;
  std::vector<long long> matrix;
  long long offset = 0;
  double poly = 0;
  double cpu = 0;  // extra CP certificate time (included in the cut phase)
};

// A node-local, integer two-level GL postprocessor. Never shares state with
// the DNN solve. Pass exactly the reduced problem used for the certificate.
class RCBound {
public:
  static constexpr int max_free = 80;  // storage and arithmetic ceiling for cut.rc_max_free
  RCBound();
  ~RCBound();

  // False disables all searches. A successful init retains no input pointers.
  bool init(const RCCertificate &cert, const MAT *A, const MAT *B, const MAT *C,
            double shift, double cutoff);
  // Equivalent to pack() then init(), streaming rows from the same iterate.
  // Zc has objective.size() entries. chosen_scale receives zero on failure.
  bool init_packed(int m, const std::vector<double> &objective, const double *Zc,
                   double dnn_scale, long long offset, double poly, bool auto_scale,
                   const MAT *A, const MAT *B, const MAT *C, double shift, double cutoff,
                   long long *chosen_scale = nullptr);
  // True only when every pair cost fit in 32 bits without rounding or clipping.
  bool uses_compact_pairs() const;
  // Apply only finished stages within max_nodes visits, preserving base.
  // If a finished stage proves its own minimum below target, also
  // return a minimizing local A-row -> B-column permutation.
  double improve(double base, int max_nodes, std::vector<int> *completion = nullptr);
  // Spend one fifth on improve, then any unused visits directly at the
  // cutoff with two-sided branching and a separate QAP lower bound.
  double improve_split(double base, int max_nodes, std::vector<int> *completion = nullptr);
  // Test the final target directly, without a starting bound. True proves
  // every completion exceeds cutoff. An interrupted search returns false.
  bool fathom(int max_nodes);
  // A finished forced search either clears the cutoff, or proves the
  // minimum of this child. Only Solved exports a witness. Its indices
  // refer to the parent's reduced QAP, including the forced pair.
  enum class ChildStatus { Invalid, Excluded, Limited, Solved };
  struct ChildResult {
    ChildStatus status = ChildStatus::Invalid;
    long long value = 0;
    std::vector<int> permutation;
  };
  // The same outcomes without forcing a pair. Only a completed walk
  // may supply the exact minimum and a permutation below the target.
  ChildResult direct(int max_nodes);
  ChildResult screen(int row, int col, int max_nodes);
  // Start a fresh screen (first pass or retry) with the forced LAP duals and
  // two-sided branching. Same completion and witness rules as screen.
  ChildResult retry(int row, int col, int max_nodes);
  // Callers without an incumbent path can use cutoff proofs only.
  bool exclude(int row, int col, int max_nodes) {
    return screen(row, col, max_nodes).status == ChildStatus::Excluded;
  }

  // Diagnostics only, meaningful after successful init.
  double gl_loss = 0;
  long long nodes = 0, leaves = 0;  // cumulative visits including interruptions
private:
  bool init_impl(const RCCertificate &cert, const MAT *A, const MAT *B, const MAT *C,
                 double shift, double cutoff, const std::vector<double> *objective,
                 const double *Zc, double dnn_scale, bool auto_scale);
  struct Impl;
  std::unique_ptr<Impl> impl;
};

#endif
