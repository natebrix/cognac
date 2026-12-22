#include <cstdlib>
#include "util.h"
#include "linalg.h"
#include "bnb.h"
#include "stats.h"
#include "solution.h"
#include "qpbnd.h"
#include "branch.h"


#include <fstream>
#include <algorithm>
#include <iomanip>
#include <vector>
#include "state.h"
#include <csignal>

// Saving state (driver flags -o, -k, -t, -r; see state.h).
const char *bnb_state_file = NULL;   // where to write state (-o)
double bnb_checkpoint_every = 0;     // CPU seconds between checkpoints (-k); 0 = never
double bnb_time_limit = 0;           // stop after this many CPU seconds (-t); 0 = never
bool bnb_resumed = false;            // stats were loaded from a state file (-r)
bool bnb_stopped = false;            // set when bnb() stops on the time limit
// Set by SIGUSR1 (see driver.C): save state and stop at the next node, like -t.
// bench/parallel.py uses it to take work back from a busy worker.
volatile sig_atomic_t bnb_stop_requested = 0;
// -U FILE (docs/distributed/plan.md 5.2): an incumbent published elsewhere,
// "obj [p0 .. p(n-1)]" in the state file's convention, re-read at node
// boundaries every bnb_incumbent_every nodes or at once after SIGUSR2, and
// adopted when lower. Any attained objective is a safe cutoff at any time.
const char *bnb_incumbent_file = NULL;
int bnb_incumbent_every = 50;
volatile sig_atomic_t bnb_incumbent_poke = 0;

static void read_incumbent_file(QAPSolution *s, int n)
{
  FILE *f = fopen(bnb_incumbent_file, "r");
  if (!f) return;
  double obj;
  if (fscanf(f, "%lf", &obj) == 1 && obj < s->getObjective()) {
    // "obj" alone is a value without its solution; "obj p0 .. p(n-1)" must be a
    // permutation (a partial or invalid one is a damaged file: the value is
    // not adopted either, since nothing says which objective it belongs to)
    std::vector<int> p(n), seen(n, 0);
    int given = 0;
    bool valid = true;
    for (int i = 0; i < n && valid; i++) {
      if (fscanf(f, "%d", &p[i]) != 1) break;
      given++;
      valid = p[i] >= 0 && p[i] < n && !seen[p[i]]++;
    }
    if (given == 0) {
      s->setObjective(obj);
      s->ifs_found = 0;   // the printed permutation would belong to an older objective
      std::cout << "incumbent from file: " << std::setprecision(17) << obj
                << std::setprecision(6) << " (no permutation)" << std::endl;
    } else if (valid && given == n) {
      s->setObjective(obj);
      s->setPermutation(p.data());
      s->ifs_found = 1;
      std::cout << "incumbent from file: " << std::setprecision(17) << obj << std::setprecision(6) << std::endl;
    } else {
      std::cerr << "incumbent file " << bnb_incumbent_file << ": " << obj
                << " with a partial or invalid permutation; ignored" << std::endl;
    }
  }
  fclose(f);
}

// QAP_GUIDE_FILE (settings.C, run class): target objective on the first non-comment
// line, then one 0-based permutation (perm[facility] = location) per line (the
// solution and its symmetry images). While the incumbent exceeds the target, a child
// compatible with an image is pushed last on the LIFO stack so it is explored first,
// and a stateful run (-o) returns cleanly as soon as it enumerates <= target so the
// coordinator can publish the tightened incumbent immediately. Purely search order:
// never changes bounds, branching choices or pruning.
#include <sstream>
struct Guide {
  double obj;
  std::vector<std::vector<int>> perms;
  Guide() : obj(0.0) {}
};

static Guide load_guide(const char *path, int n)
{
  Guide g;
  if (!path || !*path) return g;
  std::ifstream f(path);
  if (!f) {
    std::cerr << "guide file " << path << ": cannot open; ignored" << std::endl;
    return g;
  }
  std::string line;
  bool have_obj = false;
  while (std::getline(f, line)) {
    size_t pos = line.find('#');
    if (pos != std::string::npos) line.resize(pos);
    std::istringstream ss(line);
    if (!have_obj) {
      if (ss >> g.obj) have_obj = true;
      continue;
    }
    std::vector<int> perm, seen(n, 0);
    int v;
    bool ok = true;
    while (ss >> v) {
      if (v < 0 || v >= n || (int)perm.size() >= n || seen[v]++) { ok = false; break; }
      perm.push_back(v);
    }
    if (perm.empty() && ok) continue;
    if (!ok || (int)perm.size() != n) {
      std::cerr << "guide file " << path << ": invalid permutation line; ignored" << std::endl;
      continue;
    }
    g.perms.push_back(std::move(perm));
  }
  if (!have_obj || g.perms.empty()) {
    std::cerr << "guide file " << path << ": no target or permutations; ignored" << std::endl;
    g.perms.clear();
  }
  return g;
}

static bool guide_matches(const QAPAssignment &a, const Guide &g, int n)
{
  for (const auto &perm : g.perms) {
    bool ok = true;
    for (int r = 0; r < n; r++) {
      if (a.p[r] > NONE && (int)a.p[r] != perm[r]) { ok = false; break; }
    }
    if (ok) return true;
  }
  return false;
}

// The DNN bound: at the nodes QPB does not fathom whose block lists it (params.h) and whose
// relative gap (inc - QPB)/(inc - root QPB) is at most the block's dnn.maxgap, and under
// dnn.ext; with the block's dnn.* and cut.* values (until Dec 6, 2026 the globals that
// dnn.depths, the flag -x and the registry set for every node).
#ifdef HAVE_DNN
#include "dnn.h"
#include "dnncut.h"
#include "rcbound.h"
#include "geo.h"
#include <unistd.h>
static void free_dnn_warm(void *p) { delete (DNNWarm *)p; }
#endif
#include <math.h>
#include <cmath>
#include <string>
#include <map>
#include "settings.h"
#include "params.h"
//#include <time.h>

/*
 QAP_NODE_TRACE=file (settings.C, diagnostic): one line per node taken off
 the stack, appended where its fate is decided, so a node restored from a
 state file is traced by the process that decides it (not the nodes -d sets
 aside, not the estimator's dives):

   node <depth> <fixes> <qpb> <dnn> <cut> <cutoff> <outcome> <rule> <line> <kids> <cpu>

 fixes    facility:location pairs in the order they were made (history), "-"
          at the root: a node's parent has its fixes less the last pair
 qpb      the bound computed at the node (QPB, or GLB); dnn the DNN first
          solve's bound; cut the cut phase's best; "-" where not computed
 cutoff   incumbent - DELTA, against which the node was decided ("-": no
          incumbent yet)
 outcome  Q, D, C fathomed by QPB, the DNN first solve, the cut phase (as the
          fathoms-by-cause table counts them: Q is every other fathom); P
          discarded at pop or stack cleanup (pop_f_level); E enumerated (three or fewer
          free facilities); B branched
 rule     the block that chose the line, its index in the params file from 0 (pick_param;
          until Dec 6, 2026 the version-1 level); line r<facility>
          or c<location>; kids the children created; all three "-" unless B
 cpu      CPU seconds from the pop to the line
 The node counter counts every line but P's: lines = node + sum(pop_f_level).
*/
static std::string trace_fixes(const QAPAssignment &a)
{
  std::string fixes;
  char b[64];
  for (int k = 0; k < a.nfix; k++) {
    snprintf(b, sizeof b, "%s%d:%d", k ? "," : "", (int)a.history[k], (int)a.p[a.history[k]]);
    fixes += b;
  }
  return fixes.empty() ? "-" : fixes;
}

static void node_trace(const char *file, const QAPAssignment &a, char outcome,
		       double qpb, double dnn, double cut, double cutoff, double t0,
		       int rule = 0, bool row = true, int line = 0, int kids = 0)
{
  char vq[32] = "-", vd[32] = "-", vc[32] = "-", vu[32] = "-", vr[16] = "-", vl[16] = "-", vk[16] = "-";
  if (!std::isnan(qpb)) snprintf(vq, sizeof vq, "%.4f", qpb);
  if (!std::isnan(dnn)) snprintf(vd, sizeof vd, "%.4f", dnn);
  if (!std::isnan(cut)) snprintf(vc, sizeof vc, "%.4f", cut);
  if (cutoff < 1e99) snprintf(vu, sizeof vu, "%.4f", cutoff);   // (1e100 or inf before an incumbent)
  if (outcome == 'B') {
    snprintf(vr, sizeof vr, "%d", rule);
    snprintf(vl, sizeof vl, "%c%d", row ? 'r' : 'c', line);
    snprintf(vk, sizeof vk, "%d", kids);
  }
  double cpu = (clock() - t0) / CLOCKS_PER_SEC;
  if (cpu < 0) cpu += CLOCK_ROLLOVER;   // as stopIteration
  // one fprintf per line, appended: processes may share the file
  if (FILE *f = fopen(file, "a")) {
    fprintf(f, "node %d %s %s %s %s %s %c %s %s %s %.6f\n", a.depth, trace_fixes(a).c_str(),
	    vq, vd, vc, vu, outcome, vr, vl, vk, cpu);
    fclose(f);
  }
}

#ifdef HAVE_DNN
// A CP certificate belongs to this node alone. Reduce it once for both
// the parent bound and the chosen line, then release it before the next pop.
struct NodeRC {
  RCProbes probes;
  RCProbe frozen_probe;
  double frozen_cutoff = 0;
  double frozen = 0, probe_cutoff = 0;
  RCBound search;
  bool attempted = false, ready = false, updated = false;
  double base = 0, bound = 0, cpu = 0;
  long long parent_nodes = 0, parent_leaves = 0;
  long long scale = 0;
  int children = 0, excluded = 0;
  int child_solved = 0, child_limited = 0, child_invalid = 0;
  int best_row = -1, best_col = -1;
  long long child_best = 0;
  std::vector<int> child_perm;
  bool child_updated = false, probe_updated = false;
  int retry_budget = 0, retry_cap = 0, retry_pct = 0, retry_count = 0;
  int retry_excluded = 0, retry_solved = 0, retry_limited = 0, retry_invalid = 0;
  long long retry_visits = 0, retry_leaves = 0;
  double retry_cpu = 0;
  bool split = false, child_two_sided = false;

  // A completed search can prove the minimum *and* find a minimizer.
  // Restore the fixed pairs and check the full permutation independently
  // before handing it to the same incumbent path as leaf enumeration.
  static bool restore(const QAPAssignment &node, const std::vector<int> &local,
                      QAP *q, double value, std::vector<int> &perm) {
    std::vector<int> cols;
    perm.assign(node.p, node.p + node.n);
    for (int i = 0; i < node.n; ++i)
      if (node.pinv[i] == NONE) cols.push_back(i);
    if (cols.size() != local.size()) return false;
    size_t k = 0;
    for (int &x : perm) if (x == NONE) {
      if (k == local.size()) return false;
      int j = local[k++];
      if (j < 0 || j >= (int)cols.size() || cols[j] == NONE) return false;
      x = cols[j];
      cols[j] = NONE;
    }
    return k == local.size() && QAPobjective(q, perm.data(), node.n) == value;
  }

  void apply(const RCCertificate &cert, const QAP &qr, const QAPAssignment &node, QAP *q,
             QAPSolution *solution, int visits, DNNCutResult &phase, bool streamed) {
    attempted = true;
    const clock_t t = clock();
    const double cutoff = solution->getObjective() - DELTA;
    base = bound = std::max(node.bound, phase.best_lb);
    // A streamed reduction was initialized for the CP entry cutoff.
    // If an incumbent changed meanwhile, decline it rather than reusing it.
    ready = streamed ? cert.m > 0 && cutoff == probe_cutoff
                     : search.init(cert, qr.A, qr.B, qr.C, qr.shift, cutoff);
    if (ready) scale = cert.scale;
    if (ready && visits > 0) {
      std::vector<int> local, perm;
      bound = split ? search.improve_split(base, visits, &local)
                    : search.improve(base, visits, &local);
      if (!local.empty()) {
        if (restore(node, local, q, bound, perm)) {
          updated = bound < solution->getObjective();
          solution->update(bound, perm.data());
        } else {
          ready = false;  // inconsistent reconstruction: discard the entire attempt
          bound = base;
        }
      }
      if (bound > base || updated) phase.best_lb = bound;
      if (bound > solution->getObjective() - DELTA) phase.status = DNN_FATHOMED;
      parent_nodes = search.nodes;
      parent_leaves = search.leaves;
    }
    const double elapsed = double(clock() - t) / CLOCKS_PER_SEC;
    phase.cpu += elapsed;
    cpu = elapsed + cert.cpu;   // the fresh check was already timed by dnn_cut_cp
  }

  // Work in reduceQAP order, independently of the region side. Only
  // process children left after ordinary branching and any sb.reuse.
  void screen(const QAPAssignment &parent, QAPAssignment *kid, int &kids, int &kept,
              int m, int visits, bool use_witness, QAP *q, QAPSolution *solution) {
    if (!ready || visits <= 0 || !kids || kids > m || m > RCBound::max_free) return;
    const clock_t t = clock();
    bool row;
    int line;
    branch_last_line(row, line);
    if (line < 0 || line >= parent.n) return;
    children = kids;
    using Status = RCBound::ChildStatus;
    Status outcome[RCBound::max_free];
    std::vector<int> perm;
    auto examine = [&](int i, bool retry) {
      const int r = row ? line : kid[i].pinv[line];
      const int c = row ? kid[i].p[line] : line;
      if (r < 0 || r >= parent.n || c < 0 || c >= parent.n ||
          parent.p[r] != NONE || parent.pinv[c] != NONE) return Status::Invalid;
      int local_r = 0, local_c = 0;
      for (int j = 0; j < r; ++j) local_r += parent.p[j] == NONE;
      for (int j = 0; j < c; ++j) local_c += parent.pinv[j] == NONE;
      // A two-sided first pass uses the ordinary child budget. Only the
      // selective second pass spends retry visits or updates retry counts.
      auto result = (retry || child_two_sided)
        ? search.retry(local_r, local_c, retry ? retry_budget : visits)
        : search.screen(local_r, local_c, visits);
      if (result.status != Status::Solved) return result.status;
      if (!restore(parent, result.permutation, q, result.value, perm) || perm[r] != c)
        return Status::Invalid;
      // A forced minimum is an upper bound for the parent, never a lower bound.
      if (!child_solved || result.value < child_best) {
        child_best = result.value;
        best_row = r;
        best_col = c;
        child_perm.swap(perm);
      }
      ++child_solved;
      return Status::Solved;
    };

    // Decide from the complete first pass. m is the full line length even
    // when QPB, symmetry or strong branching eliminated candidates earlier.
    for (int i = 0; i < kids; ++i) {
      outcome[i] = examine(i, false);
      if (outcome[i] == Status::Limited) ++child_limited;
      if (outcome[i] == Status::Invalid) ++child_invalid;
    }
    // Cross-multiply the percentage test so the boundary is exact. Only
    // the absolute cap treats zero as unlimited. Retry all or none.
    if (retry_budget > 0 && !child_invalid && child_limited > 0 &&
        100 * child_limited <= m * retry_pct && (!retry_cap || child_limited <= retry_cap)) {
      const clock_t start = clock();
      const long long nodes = search.nodes, leaves = search.leaves;
      retry_count = child_limited;
      for (int i = 0; i < kids; ++i) if (outcome[i] == Status::Limited) {
        outcome[i] = examine(i, true);
        switch (outcome[i]) {
        case Status::Excluded: ++retry_excluded; break;
        case Status::Solved:   ++retry_solved; break;
        case Status::Limited:  ++retry_limited; break;
        case Status::Invalid:  ++retry_invalid; break;
        }
      }
      child_limited = retry_limited;
      child_invalid += retry_invalid;
      retry_visits = search.nodes - nodes;
      retry_leaves = search.leaves - leaves;
      retry_cpu = double(clock() - start) / CLOCKS_PER_SEC;
    }

    int w = 0;
    for (int i = 0; i < kids; ++i) {
      if (outcome[i] == Status::Excluded || (use_witness && outcome[i] == Status::Solved))
        continue;
      if (w != i) kid[w] = kid[i];
      ++w;
    }
    // All siblings used the original cutoff. Publish the best checked
    // witness once, before the remaining children go on the stack.
    if (use_witness && child_solved && child_best < solution->getObjective()) {
      solution->update(child_best, child_perm.data());
      child_updated = true;
    }
    excluded = kids - w;
    kept -= excluded;
    kids = w;
    cpu += double(clock() - t) / CLOCKS_PER_SEC;
  }

  // Phase 1 exports the DNN trace but not the standalone RC trace.
  // A hit replaces the first bound, a retry can replace the whole solve,
  // and post-CP search can lower the incumbent before either trace is written.
  std::string frozen_fields() const {
    const auto &p = frozen_probe;
    if (!p.iteration) return {};
    char buf[320];
    snprintf(buf, sizeof buf, " frozen_it %d frozen_ready %d frozen_best %.17g frozen_gl %.17g"
             " frozen_visits %lld frozen_hit %d frozen_cpu %.6f frozen_cutoff %.17g",
             p.iteration, (int)p.ready, p.best, p.gl, p.visits, (int)p.proved, p.cpu, frozen_cutoff);
    if (!p.ready) return buf;
    char stats[96];
    snprintf(stats, sizeof stats, " frozen_scale %lld frozen_gl_loss %.17g", p.scale, p.gl_loss);
    return std::string(buf) + stats;
  }

  // Keep CP probe accounting in both the standalone and Phase 1 traces.
  std::string probe_fields() const {
    int hit = 0;
    double cpu = 0;
    std::string checks;
    char buf[256];
    for (const auto &p : probes) if (p.iteration) {
      cpu += p.cpu;
      if (p.proved || p.solved) hit = p.iteration;
      if (p.iteration > 50) {
        snprintf(buf, sizeof buf, " probe%d %lld leaves%d %lld cpu%d %.6f", p.iteration,
                 p.visits, p.iteration, p.leaves, p.iteration, p.cpu);
        checks += buf;
      }
      snprintf(buf, sizeof buf, " ready%d %d gl%d %.17g best%d %.17g", p.iteration, (int)p.ready,
               p.iteration, p.gl, p.iteration, p.best);
      checks += buf;
      if (p.skip) {
        snprintf(buf, sizeof buf, " skip%d %s", p.iteration, p.skip);
        checks += buf;
      }
      if (p.ready) {
        snprintf(buf, sizeof buf, " scale%d %lld gl_loss%d %.17g", p.iteration, p.scale,
                 p.iteration, p.gl_loss);
        checks += buf;
      }
    }
    if (checks.empty()) return {};
    snprintf(buf, sizeof buf, " frozen %.17g probe10 %lld probe50 %lld probe_hit %d probe_cpu %.6f probe_cutoff %.17g",
             frozen, probes[0].visits, probes[1].visits, hit, cpu, probe_cutoff);
    if (probe_updated) checks += " probe_updated 1";
    return std::string(buf) + checks;
  }

  void trace(const QAPAssignment &node, int m) const {
    static const char *file = setting_s("QAP_RC_TRACE");
    if (*file) {
      std::string extra = probe_fields();
      if (!attempted && extra.empty() && !frozen_probe.iteration) return;
      if (FILE *f = fopen(file, "a")) {
        extra += frozen_fields();
        if (ready) {
          char buf[96];
          snprintf(buf, sizeof buf, " scale %lld gl_loss %.17g", scale, search.gl_loss);
          extra += buf;
        }
        if (split && parent_nodes) extra += " parent_split 1";
        if (children) {
          if (retry_budget) {
            char buf[320];
            snprintf(buf, sizeof buf, " retry_count %d retry_visits %lld retry_leaves %lld retry_cpu %.6f"
                     " retry_excluded %d retry_solved %d retry_limited %d retry_invalid %d",
                     retry_count, retry_visits, retry_leaves, retry_cpu, retry_excluded, retry_solved,
                     retry_limited, retry_invalid);
            extra += buf;
          }
          extra += " child_solved " + std::to_string(child_solved)
                 + " child_limited " + std::to_string(child_limited)
                 + " child_invalid " + std::to_string(child_invalid)
                 + " child_updated " + std::to_string(child_updated);
          if (child_solved) {
            extra += " child_best " + std::to_string(child_best)
                   + " child_fix " + std::to_string(best_row) + ":" + std::to_string(best_col)
                   + " child_perm ";
            for (size_t i = 0; i < child_perm.size(); ++i) {
              if (i) extra += ',';
              extra += std::to_string(child_perm[i]);
            }
          }
        }
        fprintf(f, "pid %d depth %d m %d ready %d base %.17g bound %.17g parent_nodes %lld parent_leaves %lld"
                   " children %d excluded %d child_nodes %lld child_leaves %lld cpu %.6f updated %d%s fixes %s\n",
                (int)getpid(), node.depth, m, (int)ready, base, bound, parent_nodes, parent_leaves, children,
                excluded, search.nodes - parent_nodes, search.leaves - parent_leaves, cpu, (int)updated,
                extra.c_str(), trace_fixes(node).c_str());
        fclose(f);
      }
    }
  }
};
#endif

// DNN strong branching (sb.*; experiments/branching_lab/root): at the nodes whose block has
// strong = an [sb] section, with its values (params.h).

// Unique L >= 0 solving G(L) = exp(-L) + sum_i exp(-L * deltas[i]) = 1,
// where deltas[i] = 1 - s_i / dmax + eps >= eps > 0.
static double sb_char_root(const std::vector<double> &deltas, double eps)
{
  if (deltas.empty()) return 0.0;
  const double dmin = std::min(eps, 1.0);
  double lo = 0.0, hi = log((double)(deltas.size() + 1)) / dmin + 1e-9;
  double L = 0.5 * (lo + hi);
  for (int it = 0; it < 60; it++) {
    const double e0 = exp(-L);
    double g = e0 - 1.0, dg = -e0;
    for (double d : deltas) {
      const double e = exp(-L * d);
      g += e;
      dg -= d * e;
    }
    if (fabs(g) <= 1e-13) return L;
    if (g > 0.0) lo = L; else hi = L;
    if (hi - lo <= 1e-13 * (1.0 + hi)) break;
    double next = L - g / dg;
    if (!(next > lo && next < hi)) next = 0.5 * (lo + hi);
    L = next;
  }
  return 0.5 * (lo + hi);
}
#ifdef HAVE_DNN
// A strong-branching node's child solves, kept for the process: a node met again (the estimator's
// dives pass the same top nodes many times) costs nothing the second time. QAP_SB_PROGRESS=file
// (settings.C, run) also appends every child solve to the file and loads it at the first node, so a
// node whose process stopped mid-way (a kill, a restart) repeats only what is missing:
//   sb-child <settings hash> <root bound> <fixes> <row>:<col> iters <limit> cutoff <cutoff> lb <bound> fathomed <0|1> it <iterations> cpu <s>
// A child is reused only under the same settings (the hash covers the params file), root bound (the
// instance), node (its fixes, sorted), cell (original indices), iteration limit and cutoff.
struct SBChild { double lb; bool fathomed; };
static std::map<std::string, SBChild> sb_done;
static std::string sb_child_key(const std::string &run, const std::string &fixes, int row, int col, int limit, double cutoff)
{
  char b[96];
  snprintf(b, sizeof b, " %d:%d iters %d cutoff %.4f", row, col, limit, cutoff);
  return run + " " + fixes + b;
}
static void sb_progress_load(const char *file)
{
  FILE *f = fopen(file, "r");
  if (!f) return;
  char line[4096], hash[64], root[64], fixes[2048];
  while (fgets(line, sizeof line, f)) {
    int row, col, limit, fath, it;
    double cutoff, lb, cpu;
    if (sscanf(line, "sb-child %63s %63s %2047s %d:%d iters %d cutoff %lf lb %lf fathomed %d it %d cpu %lf",
	       hash, root, fixes, &row, &col, &limit, &cutoff, &lb, &fath, &it, &cpu) == 11)
      sb_done[sb_child_key(std::string(hash) + " " + root, fixes, row, col, limit, cutoff)] = {lb, fath != 0};
  }
  fclose(f);
}

// sb.screen's stage-1 child states during one dnn_strong_branch firing, for stage 2 to continue from:
// in RAM when m <= 20 (Z and Y in fp64, at most 2.1 MB a child), else in files under $TMPDIR (else /tmp):
// fp32 upper triangles (about 10 MB a child at m = 41), or with ship.bits = 64 the whole fp64 matrices
// (about 20 MB; fp64 in RAM at nug30's m = 29 was 10 MB a child, gigabytes a firing). With sb.early > 0
// the stage keeps only the states of lines still in contention (run_stage); with sb.early = 0 every
// state until the stage ends (keep_only). The files go when the firing ends, not on a kill.
struct SBStateStore {
  bool use_disk;
  int bits;
  std::string prefix;
  std::map<size_t, DNNWarm> ram;
  std::map<size_t, std::string> files;
  long saved = 0, peak = 0;   // states put, and the most held at once (the SB trace's "screen states")
  SBStateStore(int m_parent, int ship_bits) : use_disk(m_parent > 20), bits(ship_bits == 64 ? 64 : 32) {
    static unsigned long seq = 0;
    const char *td = getenv("TMPDIR");
    if (!td || !*td) td = "/tmp";
    char buf[256];
    snprintf(buf, sizeof buf, "%s/qap-sb-%ld-%lu", td, (long)getpid(), ++seq);
    prefix = buf;
  }
  ~SBStateStore() { clear(); }
  void clear() {
    ram.clear();
    for (auto &kv : files) remove(kv.second.c_str());
    files.clear();
  }
  void erase(size_t idx) {
    ram.erase(idx);
    auto it = files.find(idx);
    if (it != files.end()) { remove(it->second.c_str());  files.erase(it); }
  }
  bool has(size_t idx) const {
    return use_disk ? (files.find(idx) != files.end()) : (ram.find(idx) != ram.end());
  }
  void put(size_t idx, DNNWarm &&w) {
    erase(idx);
    if (!use_disk) ram[idx] = std::move(w);
    else {
      char path[320];
      snprintf(path, sizeof path, "%s-%zu.bin", prefix.c_str(), idx);
      if (dnn_warm_write_bin(path, w, bits)) files[idx] = path;
      else return;
    }
    saved++;
    peak = std::max(peak, (long)(ram.size() + files.size()));
  }
  bool take(size_t idx, DNNWarm &out) {
    if (!use_disk) {
      auto it = ram.find(idx);
      if (it == ram.end()) return false;
      out = std::move(it->second);
      ram.erase(it);
      return true;
    }
    auto it = files.find(idx);
    if (it == files.end()) return false;
    const bool ok = dnn_warm_read_bin(it->second.c_str(), out);
    remove(it->second.c_str());
    files.erase(it);
    return ok;
  }
  void keep_only(const std::vector<char> &mask) {
    if (!use_disk) {
      for (auto it = ram.begin(); it != ram.end(); )
        if (it->first >= mask.size() || !mask[it->first]) it = ram.erase(it);
        else ++it;
    } else {
      for (auto it = files.begin(); it != files.end(); )
        if (it->first >= mask.size() || !mask[it->first]) { remove(it->second.c_str());  it = files.erase(it); }
        else ++it;
    }
  }
};

// At a branching node whose block has strong = an [sb] section (params.h; sb below is its values) and
// that kept its DNN state (its bound ran and missed), the candidate lines are the sb.k rows and the
// sb.k columns with the largest marginal scores (the sum of squared x_ij over the line: rule 9's
// score), or every free line with sb.all = 1; columns only
// where no symmetry is left, and a row's children are the columns select() would create
// (branch_children). Every child of a candidate that QPB's U does not already drop is bounded with
// sb.iters ADMM iterations, warm from the node's state as its own first solve would be, and under the
// node's cut pool where it hands one on (pool.on); no give-up, no cut phase. A child's bound is never taken below
// QPB's for it (a pooled solve can end without a certificate). A line's score is the sum
// over its children of shortfall^P (shortfall: cutoff - the child's bound, 0 when it fathoms or QPB
// drops it), P = sb.power, or with sb.exp = L of exp(L shortfall / gap) - 1,
// gap the cutoff less the node's bound (experiments/line_truth: a subtree's work is exponential in its
// root's shortfall, and at wil50's and sko42's depth-2 nodes this form took the cheap line where the
// plain sum did not). The default is the power, 1 (version 1 gave the root 8, and its translations
// keep that in their root [sb] sections). At a root
// the children are all far from fathoming and a row is as bad as its worst ones: the plain sum picked
// the worst tree run at nug30 and at tho30, the 8th power the best row run at nug30 and production's
// at tho30. Below the root many children fathom or nearly, their number counts, and the sum did
// better (nug30 under r23: 3,020 nodes against 3,374 with the 8th power at depths 1 and 2). The node
// branches on the line with the least score, ties to the larger marginal score. sb.gap = G: only
// at nodes whose relative gap (inc - the node's last DNN bound) / (inc - root QPB bound) is at
// least G. (Until Dec 6, 2026, version 1's sb.depths, and sb.all, sb.power, sb.gap and sb.exp
// as lists by depth.)
// Returns whether it set bp to a line (BRANCH_FIXED). Its CPU is in the node's time (t_level) and in
// stats' sb_*_level; QAP_SB_TRACE=file gets a line per node with every candidate's score.
// Compute full-Y squared covariance line sums ||Y_(ij),: - x_ij x||_2^2 in one pass over Y.
static void compute_dnn_ycov(const DNNWarm &xs, int m, std::vector<double> &r_out, std::vector<double> &c_out)
{
  const int n1 = m * m + 1;
  if ((int)xs.Y.size() < n1 * n1) { r_out.clear(); c_out.clear(); return; }
  const int M = m * m;
  const double *Y = xs.Y.data();
  const double *x = Y + 1;
  double xnorm2 = 0.0;
  for (int q = 0; q < M; q++) xnorm2 += x[q] * x[q];
  r_out.assign(m, 0.0);
  c_out.assign(m, 0.0);
  for (int p = 0; p < M; p++) {
    const double *row = Y + (size_t)(p + 1) * n1 + 1;
    const double xp = x[p];
    double s2 = 0.0, sx = 0.0;
    for (int q = 0; q < M; q++) {
      const double ypq = row[q];
      s2 += ypq * ypq;
      sx += ypq * x[q];
    }
    const double cov2 = std::max(0.0, s2 - 2.0 * xp * sx + xp * xp * xnorm2);
    r_out[p / m] += cov2;
    c_out[p % m] += cov2;
  }
}

// A block's DNN values (params.h) into a solve's parameters: those every solve of a node takes, its
// own and strong branching's children's.
static void dnn_solver_params(const DNNBlock &db, DNNParams &dp)
{
  const SettingValues &v = db.v;
  dp.gamma1 = v.d("dnn.gamma1");
  dp.gamma = v.d("dnn.gamma");
  dp.cheb_degree = (int)v.i("dnn.cheb");
  dp.cheb_adapt = (int)v.i("dnn.cheb_adapt");
  dp.tight_lam = (int)v.i("dnn.tight_lam");
  dp.beta = v.d("dnn.beta");
  dp.refresh = (int)v.i("dnn.refresh");
  dp.beta_sched = v.s("dnn.beta_sched");
  dp.cross = (int)v.i("dnn.cross");
  dp.cross_first = (int)v.i("dnn.cross_first");
  dp.lazycert = (int)v.i("dnn.lazycert");
  dp.cp_lazycert = (int)v.i("cut.cp_lazycert");
}

// A block's cut-phase values into the phase's parameters, all but the node's own (the regions, the
// side, the pools). A value that does not parse stops the run with exit code 2; dnn_check_blocks
// parses every block's at the start.
static void dnn_cut_params(const DNNBlock &db, DNNCutParams &cp)
{
  const SettingValues &v = db.v;
  const std::string where = db.name == "dnn" ? "[settings] " : "[dnn " + db.name + "] ";
  // the phase's iteration limit is cut.cp_iters, or else cut.rounds x cut.iters +
  // cut.freeze; the stall rule's window cut.stall x cut.iters (names from the
  // phase's earlier form, rounds of solves, removed Dec 3, 2026)
  cp.rounds = (int)v.i("cut.rounds");
  cp.iters = (int)v.i("cut.iters");
  cp.freeze_iters = (int)v.i("cut.freeze");
  cp.stall_rounds = (int)v.i("cut.stall");
  cp.kcuts = (int)v.i("cut.k");   // cuts separated on the first solve's Y
  // cut.warmy = 1 (roadmap/convergence2): the phase starts from the first solve's Y as
  // well as its Z (same_node_continuation). Off by default
  cp.warm_primal = v.i("cut.warmy") ? 1 : 0;
  // cut.giveup = T:G,T:G,... (review_nov10/phase_stop): from iteration T the
  // phase stops when its gap to the cutoff is still above G (a block whose phases
  // should run on to equip their subtrees has a [dnn] section without it)
  if (const char *e = v.s("cut.giveup"); *e) {
    for (const char *p = e; *p; ) {
      char *q; long T = strtol(p, &q, 10);
      if (q == p || *q != ':') { std::cerr << where << "cut.giveup: expected T:G,T:G,... got '" << e << "'" << std::endl; exit(2); }
      double G = strtod(q + 1, &q);
      cp.giveup.push_back({(int)T, G});
      if (*q == ',') q++; else if (*q) { std::cerr << where << "cut.giveup: expected T:G,T:G,... got '" << e << "'" << std::endl; exit(2); }
      p = q;
    }
  }
  // cut.handover = N0:A:B[:PHI[:W[:P[:KAPPA]]]] (experiments/bound_lab/tho40_search/stop): the phase
  // stops when finishing at its present rate would cost more than its children would
  if (const char *e = v.s("cut.handover"); *e) {
    double x[7] = {0, 0, 0, 1.5, 200, 2, 0};
    int k = 0;
    for (const char *p = e; *p && k < 7; k++) {
      char *q; x[k] = strtod(p, &q);
      if (q == p || (*q && *q != ':')) { std::cerr << where << "cut.handover: expected N0:A:B[:PHI[:W[:P[:KAPPA]]]] got '" << e << "'" << std::endl; exit(2); }
      p = *q ? q + 1 : q;
    }
    if (k < 3 || x[0] < 0 || x[1] < 0 || x[2] < 0 || x[3] <= 0 || x[4] < 10 || x[5] < 1 || x[6] < 0) { std::cerr << where << "cut.handover: expected N0:A:B[:PHI[:W[:P[:KAPPA]]]] got '" << e << "'" << std::endl; exit(2); }
    cp.ho_n0 = x[0]; cp.ho_a = x[1]; cp.ho_b = x[2]; cp.ho_phi = x[3]; cp.ho_w = (int)x[4]; cp.ho_p = x[5]; cp.ho_kappa = x[6];
  }
  // cut.cp = k:K (roadmap/admm/cpadmm): the phase is one CP-ADMM solve (dnn_cut_cp):
  // the pool inside the ADMM's Y-step, K new triangles separated every k iterations on
  // its own iterate, from the inherited pool (its multipliers) plus cut.k cuts
  // separated on the first solve's Y, warm from its Z (and Y under cut.warmy),
  // stopped by cut.giveup, cut.handover or the stall rule. cut.cp_sweeps = S:P:
  // Dykstra sweeps and passes per iteration (1:1). Regional triangles on either side
  {
    const char *e = v.s("cut.cp");
    if (sscanf(e, "%d:%d", &cp.cp_every, &cp.cp_k) != 2 || cp.cp_every <= 0 || cp.cp_k <= 0) {
      std::cerr << where << "cut.cp: expected k:K with k, K > 0, got '" << e << "'" << std::endl;
      exit(2);
    }
  }
  // cut.hyper = K:S[:T]: at each separation also up to K rows on 4 to S members, searched from
  // T starts a region (dnncut.C, separate_hyper)
  if (const char *e = v.s("cut.hyper"); *e) {
    int used = 0;
    const int nf = sscanf(e, "%d:%d%n:%d%n", &cp.hyp_k, &cp.hyp_max, &used, &cp.hyp_starts, &used);
    if (nf < 2 || e[used] || cp.hyp_k < 0 || cp.hyp_max < 4 || cp.hyp_max > 16 || cp.hyp_starts < 1 || cp.hyp_starts > 100000) {
      std::cerr << where << "cut.hyper: expected K:S[:T] with K >= 0, 4 <= S <= 16 and 1 <= T <= 100000, got '" << e << "'" << std::endl;
      exit(2);
    }
  }
  cp.cp_iters = (int)v.i("cut.cp_iters");
  {
    const char *f = v.s("cut.cp_sweeps");
    cp.cp_sweeps = atoi(f);
    if (const char *c = strchr(f, ':')) cp.cp_passes = atoi(c + 1);
  }
  cp.cp_wc_gap = v.d("cut.cp_wc_gap");
  cp.cp_wc_deficit = v.d("cut.cp_wc_deficit");
  if (const char *x = v.s("cut.cp_extrap"); *x)
    sscanf(x, "%d:%lf:%d:%d", &cp.cp_extrap, &cp.cp_extrap_gamma, &cp.cp_extrap_guard, &cp.cp_extrap_mode);
  if (const char *x = v.s("cut.cc"); *x) {
    int kt = 0, kp = 0;
    if (sscanf(x, "%d:%d", &kt, &kp) != 2 || kt < 0 || kp < 0) {
      std::cerr << where << "cut.cc: expected K_TRI:K_PENT with non-negative integers, got '" << x << "'" << std::endl;
      exit(2);
    }
    cp.cc_tri = kt; cp.cc_pent = kp;
  }
  cp.reg_pent = (int)v.i("cut.pent");
  cp.warm_basis = v.i("cut.warm_basis") ? 1 : 0;
}

void dnn_check_blocks(const BNBParameters *params, int nblock)
{
  std::vector<const DNNBlock *> all = {params_ext_dnn()};
  for (int k = 0; k < nblock; k++)
    if (params[k].dnn) all.push_back(params[k].dnn);
  for (const DNNBlock *db : all) {
    DNNParams dp;
    DNNCutParams cp;
    dnn_solver_params(*db, dp);
    dnn_check_params(dp);
    dnn_cut_params(*db, cp);
  }
}

static bool dnn_strong_branch(QAP *q, const QAPAssignment &node, int n, int m, const MAT *U, double qpb,
			      double inc, double node_lb, const DNNWarm &pw, const std::vector<double> &xbar,
			      const std::vector<double> &ycov_r, const std::vector<double> &ycov_c,
			      const std::string &pool_out, BranchParameters *bp, QAPStatistics *stats,
			      std::map<std::pair<int, int>, SBChild> *line_out, const SBBlock &sb, const DNNBlock &db)
{
  if (pw.m != m || m < 3 || inc >= 1e99 || (int)xbar.size() != m * m)
    return false;
  const double rel_gap = (inc - node_lb) / std::max(inc - stats->root_bound, 1e-9);
  if (sb.gap > 0 && rel_gap < sb.gap) return false;
  const double power = sb.power;
  const bool exp_auto = sb.exp_auto;
  const double exp_val = sb.exp_val;   // !exp_auto: L (0: the power); exp_auto: eps > 0
  const int sb_k = sb.k, sb_all = sb.all, sb_iters = sb.iters;
  static const int warm_y = (int)setting_i("dnn.warm_y");
  static const int pool_on = (int)setting_i("pool.on"), cut_side = (int)setting_i("cut.side");
  static const char *progress_file = *setting_s("QAP_SB_PROGRESS") ? setting_s("QAP_SB_PROGRESS") : NULL;
  static const char *trace_file = *setting_s("QAP_SB_TRACE") ? setting_s("QAP_SB_TRACE") : NULL;
  static bool progress_loaded = false;
  if (progress_file && !progress_loaded) { progress_loaded = true;  sb_progress_load(progress_file); }
  // this run in the progress keys: the settings' hash and the root bound
  static std::string run_key;
  if (run_key.empty()) {
    const std::string rec = settings_record();
    char b[64];
    snprintf(b, sizeof b, " %.6f", stats->root_bound);
    run_key = rec.substr(0, rec.find(' ')) + b;
  }

  const clock_t t0 = clock();
  std::vector<int> frow, fcol;   // original index of each local row / column
  for (int r = 0; r < n; r++) if (node.p[r] <= NONE) frow.push_back(r);
  for (int c = 0; c < n; c++) if (node.pinv[c] <= NONE) fcol.push_back(c);
  if ((int)frow.size() != m || (int)fcol.size() != m) return false;
  std::vector<char> col_child;
  const bool cols_ok = branch_children(node, col_child);

  // the candidates
  std::vector<double> rs(m, 0.0), cs(m, 0.0);
  for (int a = 0; a < m; a++)
    for (int b = 0; b < m; b++) {
      const double v = xbar[a * m + b] * xbar[a * m + b];
      rs[a] += v;  cs[b] += v;
    }
  struct Cand { bool row; int k; double marg; double prio; double score; int open; bool cut; };   // cut: left early (sb.early)
  std::vector<Cand> cand;
  const int take = sb_all ? m : std::min(sb_k, m);
  std::vector<int> by_r(m), by_c(m);
  for (int a = 0; a < m; a++) by_r[a] = by_c[a] = a;
  std::vector<double> r_prio = rs, c_prio = cs;
  if (sb.shortlist == 0) {
    std::sort(by_r.begin(), by_r.end(), [&](int a, int b) { return rs[a] != rs[b] ? rs[a] > rs[b] : a < b; });
    std::sort(by_c.begin(), by_c.end(), [&](int a, int b) { return cs[a] != cs[b] ? cs[a] > cs[b] : a < b; });
  } else {
    // Compute U_dB over active cells (respecting symmetry mask col_child)
    std::vector<double> udb_r(m, 0.0), udb_c(m, 0.0), us_r(m, 0.0), us_c(m, 0.0);
    if (sb.shortlist == 1 || sb.shortlist == 3) {
      const double cut = inc - DELTA;
      std::vector<double> uvals;
      uvals.reserve((size_t)m * m);
      for (int a = 0; a < m; a++)
        for (int b = 0; b < m; b++) {
          if (!col_child[fcol[b]]) continue;
          if (U->me[a][b] + qpb < cut) uvals.push_back(std::max(0.0, (double)U->me[a][b]));
        }
      double medU = 1e-6;
      if (!uvals.empty()) {
        std::nth_element(uvals.begin(), uvals.begin() + uvals.size() / 2, uvals.end());
        medU = std::max(uvals[uvals.size() / 2], 1e-6);
      }
      const double kU = 0.5 * log((double)std::max(m, 2)) / medU;
      for (int a = 0; a < m; a++)
        for (int b = 0; b < m; b++) {
          if (!col_child[fcol[b]]) continue;
          const double u = std::max(0.0, (double)U->me[a][b]);
          us_r[a] += u; us_c[b] += u;
          if (u + qpb < cut) {
            const double e = exp(std::max(-700.0, -kU * u));
            udb_r[a] += e; udb_c[b] += e;
          }
        }
    }
    const bool have_yc = ((int)ycov_r.size() == m && (int)ycov_c.size() == m);
    const double cut_br = inc - DELTA_BRANCH;
    const bool loose_qpb = (inc < 1e50 && (cut_br - qpb) > 0.28 * std::max(fabs(cut_br), 1.0));
    if (sb.shortlist == 1 || !have_yc) {
      std::sort(by_r.begin(), by_r.end(), [&](int a, int b) {
        if (udb_r[a] != udb_r[b]) return udb_r[a] < udb_r[b];
        return us_r[a] != us_r[b] ? us_r[a] > us_r[b] : a < b;
      });
      std::sort(by_c.begin(), by_c.end(), [&](int a, int b) {
        if (udb_c[a] != udb_c[b]) return udb_c[a] < udb_c[b];
        return us_c[a] != us_c[b] ? us_c[a] > us_c[b] : a < b;
      });
      for (int a = 0; a < m; a++) { r_prio[a] = -udb_r[a]; c_prio[a] = -udb_c[a]; }
    } else if (sb.shortlist == 2 || (sb.shortlist == 3 && loose_qpb)) {
      std::sort(by_r.begin(), by_r.end(), [&](int a, int b) { return ycov_r[a] != ycov_r[b] ? ycov_r[a] > ycov_r[b] : a < b; });
      std::sort(by_c.begin(), by_c.end(), [&](int a, int b) { return ycov_c[a] != ycov_c[b] ? ycov_c[a] > ycov_c[b] : a < b; });
      r_prio = ycov_r; c_prio = ycov_c;
    } else {
      // hybrid: interleave y_cov_l2 and U_dB
      std::vector<int> yr(m), yc(m), ur(m), uc(m);
      for (int a = 0; a < m; a++) yr[a] = yc[a] = ur[a] = uc[a] = a;
      std::sort(yr.begin(), yr.end(), [&](int a, int b) { return ycov_r[a] != ycov_r[b] ? ycov_r[a] > ycov_r[b] : a < b; });
      std::sort(yc.begin(), yc.end(), [&](int a, int b) { return ycov_c[a] != ycov_c[b] ? ycov_c[a] > ycov_c[b] : a < b; });
      std::sort(ur.begin(), ur.end(), [&](int a, int b) {
        if (udb_r[a] != udb_r[b]) return udb_r[a] < udb_r[b];
        return us_r[a] != us_r[b] ? us_r[a] > us_r[b] : a < b;
      });
      std::sort(uc.begin(), uc.end(), [&](int a, int b) {
        if (udb_c[a] != udb_c[b]) return udb_c[a] < udb_c[b];
        return us_c[a] != us_c[b] ? us_c[a] > us_c[b] : a < b;
      });
      auto merge_vec = [&](const std::vector<int> &a, const std::vector<int> &b, std::vector<int> &out, std::vector<double> &pr) {
        std::vector<char> seen(m, 0);
        out.clear();
        for (int t = 0; t < m && (int)out.size() < m; t++) {
          if (!seen[a[t]]) { seen[a[t]] = 1; pr[a[t]] = -(double)out.size(); out.push_back(a[t]); }
          if ((int)out.size() < m && !seen[b[t]]) { seen[b[t]] = 1; pr[b[t]] = -(double)out.size(); out.push_back(b[t]); }
        }
      };
      merge_vec(yr, ur, by_r, r_prio);
      merge_vec(yc, uc, by_c, c_prio);
    }
  }
  for (int t = 0; t < take; t++) cand.push_back({true, by_r[t], rs[by_r[t]], r_prio[by_r[t]], 0.0, 0, false});
  if (cols_ok)
    for (int t = 0; t < take; t++) cand.push_back({false, by_c[t], cs[by_c[t]], c_prio[by_c[t]], 0.0, 0, false});

  std::string fixes;   // the node's key in the progress file and the trace: its fixes, sorted
  {
    char b[32];
    for (int r = 0; r < n; r++)
      if (node.p[r] > NONE) { snprintf(b, sizeof b, "%s%d:%d", fixes.empty() ? "" : ",", r, (int)node.p[r]);  fixes += b; }
    if (fixes.empty()) fixes = "-";
  }

  // the children's bounds: a cell's shortfall is shared by its row and its column
  const double cutoff = inc - DELTA;
  DNNPool pool;
  const bool pooled = pool_on && !pool_out.empty() && dnn_pool_decode(pool_out, pool) &&
    pool.side == cut_side && !pool.cuts.empty();
  std::vector<SBChild> cell_res((size_t)m * m, SBChild{-HUGE_VAL, false});   // tightest certified DNN result per cell
  std::vector<char> cell_have((size_t)m * m, 0);
  std::vector<char> fath_known((size_t)m * m, 0);   // cells already certified fathomed (e.g. in stage 1)
  std::vector<double> stage1_lb((size_t)m * m, -HUGE_VAL);   // certified Stage-1 lb per cell for continuation max
  long solves = 0, iters = 0, reused = 0, retried = 0, failed = 0;
  const int dnn_retry = (int)db.v.i("dnn.retry");
  static const int ship_bits = (int)setting_i("ship.bits");
  auto record_cell = [&](size_t idx, const SBChild &res) {
    if (!cell_have[idx] || res.fathomed || (!cell_res[idx].fathomed && res.lb > cell_res[idx].lb)) {
      cell_res[idx] = res;
      cell_have[idx] = 1;
    }
    if (res.fathomed) fath_known[idx] = 1;
  };
  // the shortfall of the child at cell (a, b) at iteration cap `limit`: QPB's drop, stage-1 fathom, cache, or DNN solve.
  // When prev_store holds a Stage-1 state at prev_limit < limit, continues that cell for (limit - prev_limit) iterations
  // with lp.warm_primal = 1 instead of restarting from 0. When save_store != NULL, saves surviving retry==0 states.
  auto eval_at = [&](const int a, const int b, const int limit, std::vector<double> &memo_stage,
		     SBStateStore *save_store, SBStateStore *prev_store, int prev_limit) -> double {
      const size_t idx = (size_t)a * m + b;
      double &sh = memo_stage[idx];
      if (!std::isnan(sh)) return sh;
      if (fath_known[idx]) { sh = 0.0;  return sh; }   // already certified fathomed in stage 1
      const double qpb_child = U->me[a][b] + qpb;   // QPB's bound for the child
      if (qpb_child >= inc - DELTA_BRANCH) { sh = 0.0;  return sh; }   // QPB drops this child
      // the child's bound before its solve: QPB's for it, or the node's (node.bound, what branch() hands a
      // child, and the node's last DNN bound), which holds for every child
      const double inherited = std::max(qpb_child, std::max(node_lb, (double)node.bound));
      // a solve that failed: unfathomed and below QPB's bound for the child, or no certificate (-inf, NaN).
      // Not dnn.retry's test at a node (1% of |incumbent| below the inherited bound): a child solve stops at
      // limit, and one that is only short of converged ends between QPB's bound and the inherited one
      // (tai15b's root: 52 to 196 of 222 children are 1% below at 150 to 1 iterations, none below QPB's),
      // while the failures dnn.retry is for end far below QPB's (sko42 -36,269, tai35b -3.1e11, -inf)
      auto fails = [&](double lb, bool fath) { return !fath && !(lb >= qpb_child); };
      // the child's shortfall from its DNN bound, never below the inherited one (and so finite whatever the solve returned)
      auto shortfall = [&](double lb, bool fath) {
	if (fails(lb, fath)) failed++;
	double best = inherited;
	if (lb > best) best = lb;
	return fath ? 0.0 : std::max(0.0, cutoff - best);
      };
      const std::string key = sb_child_key(run_key, fixes, frow[a], fcol[b], limit, cutoff);
      {
	auto it = sb_done.find(key);
	if (it != sb_done.end()) {
	  sh = shortfall(it->second.lb, it->second.fathomed);
	  record_cell(idx, it->second);
	  reused++;
	  return sh;
	}
      }
      const clock_t tc = clock();
      QAPAssignment kid = node;
      kid.fix(frow[a], fcol[b]);
      QAP qc;
      reduceQAP(q, &qc, kid);
      DNNParams lp;
      dnn_solver_params(db, lp);
      lp.hopeless_after = 0;  lp.hopeless_after_warm = 0;  lp.max_iter = limit;
      DNNWarm cw, saved_w;
      const DNNWarm *sp = NULL;
      bool continued = false;
      if (prev_store && prev_limit > 0 && limit > prev_limit && prev_store->take(idx, cw)) {
	sp = &cw;
	lp.warm_primal = !cw.Y.empty() ? 1 : 0;
	lp.max_iter = limit - prev_limit;
	continued = true;
      } else {
	if (warm_y > 0 && dnn_warm_child(pw, a, b, cw, warm_y) && !cw.Y.empty()) { sp = &cw;  lp.warm_primal = 1; }
	else if (dnn_warm_child(pw, a, b, cw)) sp = &cw;
      }
      DNNWarm *save_ptr = save_store ? &saved_w : NULL;
      DNNResult rr;
      if (pooled) {
	std::vector<int> fo, oo, at(n);
	for (int z = 0; z < n; z++) {
	  if ((cut_side == 0 ? kid.p[z] : kid.pinv[z]) == NONE) fo.push_back(z);
	  if ((cut_side == 0 ? kid.pinv[z] : kid.p[z]) == NONE) oo.push_back(z);
	  at[z] = cut_side == 0 ? kid.pinv[z] : kid.p[z];
	}
	DNNPool mid;
	DNNCutParams pc;
	pc.side = cut_side;  pc.pool_in = &pool;  pc.pool_out = &mid;
	pc.other_orig = &oo;  pc.other_at = &at;  pc.pool_check = 0;
	// cut.swap: the pool's interchange rows as the child itself will have them
	DNNSwapData swap_data = {q->A, q->B, q->C, {}};
	if (db.v.i("cut.swap") > 0) { swap_data.p.assign(kid.p, kid.p + n);  pc.swap = &swap_data; }
	rr = dnn_pool_bound(qc.A, qc.B, qc.C, qc.shift, cutoff, lp, fo, n, pc, sp, save_ptr);
      } else
	rr = dnn_bound(qc.A, qc.B, qc.C, qc.shift, cutoff, lp, sp, save_ptr);
      if (continued && rr.status != DNN_FATHOMED && stage1_lb[idx] > rr.lb) rr.lb = stage1_lb[idx];
      // dnn.retry = 1, the two retries of a node's own first solve: a pooled solve that failed again without the
      // pool, and a solve from the node's state that failed again cold (each with limit); the best certified
      // bound counts
      int retry = 0;
      auto again = [&](const DNNWarm *from) {
	DNNResult r2 = dnn_bound(qc.A, qc.B, qc.C, qc.shift, cutoff, lp, from, NULL);
	r2.iterations += rr.iterations;
	if (r2.status != DNN_FATHOMED && !(r2.lb > rr.lb)) { r2.lb = rr.lb;  r2.status = rr.status; }
	rr = r2;
	solves++;
      };
      if (dnn_retry && (pooled || sp) && fails(rr.lb, rr.status == DNN_FATHOMED)) {
	// If a Stage-2 continuation failed, restore full limit and parent warm start before retrying
	if (continued) {
	  lp.max_iter = limit;  lp.warm_primal = 0;  sp = NULL;  cw = DNNWarm();
	  if (warm_y > 0 && dnn_warm_child(pw, a, b, cw, warm_y) && !cw.Y.empty()) { sp = &cw;  lp.warm_primal = 1; }
	  else if (dnn_warm_child(pw, a, b, cw)) sp = &cw;
	}
	if (pooled && fails(rr.lb, rr.status == DNN_FATHOMED)) { retry |= 1;  again(sp); }
	if (sp && fails(rr.lb, rr.status == DNN_FATHOMED)) { retry |= 2;  lp.warm_primal = 0;  again(NULL); }
      }
      if (retry) retried++;
      const bool fath = rr.status == DNN_FATHOMED;
      if (save_store && !fath && retry == 0 && saved_w.m == m - 1 && !saved_w.Z.empty()) {
	save_store->put(idx, std::move(saved_w));
	if (!continued) stage1_lb[idx] = rr.lb;
      }
      sh = shortfall(rr.lb, fath);
      solves++;  iters += rr.iterations;
      const SBChild res{rr.lb, fath};
      sb_done[key] = res;
      record_cell(idx, res);
      if (progress_file)
	if (FILE *f = fopen(progress_file, "a")) {   // one fprintf per line: processes share the file
	  fprintf(f, "sb-child %s %s %d:%d iters %d cutoff %.4f lb %.4f fathomed %d it %d cpu %.2f retry %d\n", run_key.c_str(),
		  fixes.c_str(), frow[a], fcol[b], limit, cutoff, rr.lb, fath ? 1 : 0, rr.iterations,
		  (double)(clock() - tc) / CLOCKS_PER_SEC, retry);
	  fclose(f);
	}
      return sh;
  };
  // a candidate line's cells: for a row, the columns select() would make children (symmetry)
  std::vector<std::pair<int, int> > cl;
  auto cells = [&](const Cand &c) {
    cl.clear();
    for (int t = 0; t < m; t++) {
      const int a = c.row ? c.k : t, b = c.row ? t : c.k;
      if (c.row && !col_child[fcol[b]]) continue;
      cl.push_back(std::make_pair(a, b));
    }
  };
  const int sb_early = sb.early, sb_reuse = sb.reuse;
  double smax = 0.0;
  // the largest shortfall a child of this node can have (the cutoff less the node's bound), known before any
  // solve: the unit of sb.early's scores and of sb.exp's
  const double dmax = std::max(cutoff - std::max(node_lb, (double)node.bound), 1e-9);
  // a child's term in its line's score (for power or fixed sb.exp = L > 0)
  auto term = [&](double sh, double unit) { return (!exp_auto && exp_val > 0.0) ? expm1(exp_val * sh / dmax) : pow(sh / unit, power); };

  // Score candidate lines in `order` at iteration cap `limit`, returning the best `keep_k` indices
  // ordered by (score asc, prio desc, cand index asc). With sb.early > 0, uses exact top-K pruning
  // (for power, fixed expm1, and Bellman characteristic root) so the returned set is identical to sb.early = 0.
  auto run_stage = [&](const std::vector<int> &order, int limit, int keep_k,
		       const std::vector<double> *prev_memo, std::vector<double> &memo_stage,
		       SBStateStore *save_store, SBStateStore *prev_store, int prev_limit) -> std::vector<int> {
    for (int idx : order) { cand[idx].score = 0.0;  cand[idx].open = 0;  cand[idx].cut = false; }
    if (sb_early <= 0) {
      for (int idx : order) {
	cells(cand[idx]);
	for (size_t t = 0; t < cl.size(); t++)
	  eval_at(cl[t].first, cl[t].second, limit, memo_stage, save_store, prev_store, prev_limit);
      }
      double stage_smax = 0.0;
      for (double v : memo_stage) if (!std::isnan(v)) stage_smax = std::max(stage_smax, v);
      for (int idx : order) {
	Cand &c = cand[idx];
	cells(c);
	if (exp_auto) {
	  std::vector<double> deltas;
	  for (size_t t = 0; t < cl.size(); t++) {
	    const double sh = memo_stage[(size_t)cl[t].first * m + cl[t].second];
	    if (std::isnan(sh) || sh <= 0.0) continue;
	    deltas.push_back(1.0 - std::min(sh / dmax, 1.0) + exp_val);
	  }
	  c.open = (int)deltas.size();
	  c.score = sb_char_root(deltas, exp_val);
	} else {
	  for (size_t t = 0; t < cl.size(); t++) {
	    const double sh = memo_stage[(size_t)cl[t].first * m + cl[t].second];
	    if (std::isnan(sh) || sh <= 0.0) continue;
	    c.score += term(sh, stage_smax);
	    c.open++;
	  }
	}
      }
    } else {
      // Exact top-K early pruning: a line is out once its partial score strictly passes the K-th best
      // complete line's score (or for char_root, once G(thresh) = exp(-thresh) + sum exp(-thresh * d_i) > 1).
      std::vector<double> top_scores;
      double thresh = HUGE_VAL;
      // Saving states (stage 1 of sb.screen): a line is in contention until it is cut or falls out of the
      // provisional top K (a complete line's score does not change, and one pushed out never returns; ties go
      // to the earlier line, as surv's order does). A cell's state is kept while a line through it is still
      // to come or in the top K: stage 2 runs the K lines that remain, so a dropped state is never wanted.
      std::vector<std::vector<size_t>> line_at;
      std::vector<std::pair<double, size_t>> top_lines;   // (score, position in order) of the provisional top K
      if (save_store)
	for (int idx : order) {
	  cells(cand[idx]);
	  line_at.emplace_back();
	  for (const auto &ab : cl) line_at.back().push_back((size_t)ab.first * m + ab.second);
	}
      for (size_t pos = 0; pos < order.size(); pos++) {
	const int idx = order[pos];
	Cand &c = cand[idx];
	cells(c);
	auto known = [&](const std::pair<int, int> &ab) {
	  const size_t at = (size_t)ab.first * m + ab.second;
	  return !std::isnan(memo_stage[at]) || fath_known[at] != 0;
	};
	auto base_key = [&](const std::pair<int, int> &ab) {
	  return sb_early == 2 ? -(double)U->me[ab.first][ab.second] : xbar[(size_t)ab.first * m + ab.second];
	};
	std::stable_sort(cl.begin(), cl.end(), [&](const std::pair<int, int> &x, const std::pair<int, int> &y) {
	  const bool kx = known(x), ky = known(y);
	  if (kx != ky) return kx;
	  if (prev_memo) {
	    const double vx = (*prev_memo)[(size_t)x.first * m + x.second];
	    const double vy = (*prev_memo)[(size_t)y.first * m + y.second];
	    const double px = std::isnan(vx) ? -1.0 : vx, py = std::isnan(vy) ? -1.0 : vy;
	    if (px != py) return px > py;
	  }
	  return base_key(x) > base_key(y);
	});
	if (exp_auto) {
	  std::vector<double> deltas;
	  double partial = (thresh < HUGE_VAL) ? exp(-thresh) : 0.0;
	  for (size_t t = 0; t < cl.size(); t++) {
	    const double sh = eval_at(cl[t].first, cl[t].second, limit, memo_stage, save_store, prev_store, prev_limit);
	    if (sh > 0.0) {
	      const double d = 1.0 - std::min(sh / dmax, 1.0) + exp_val;
	      deltas.push_back(d);
	      c.open++;
	      if (thresh < HUGE_VAL) {
		partial += exp(-thresh * d);
		if (partial > 1.0 + 1e-12) { c.cut = true;  c.score = sb_char_root(deltas, exp_val);  break; }
	      }
	    }
	  }
	  if (!c.cut) c.score = sb_char_root(deltas, exp_val);
	} else {
	  for (size_t t = 0; t < cl.size(); t++) {
	    const double sh = eval_at(cl[t].first, cl[t].second, limit, memo_stage, save_store, prev_store, prev_limit);
	    if (sh > 0.0) { c.score += term(sh, dmax);  c.open++; }
	    if (c.score > thresh) { c.cut = true;  break; }
	  }
	}
	if (!c.cut) {
	  top_scores.push_back(c.score);
	  std::sort(top_scores.begin(), top_scores.end());
	  if ((int)top_scores.size() > keep_k) top_scores.resize((size_t)keep_k);
	  if ((int)top_scores.size() >= keep_k) thresh = top_scores[(size_t)(keep_k - 1)];
	}
	if (save_store) {
	  if (!c.cut) {
	    top_lines.push_back(std::make_pair(c.score, pos));
	    std::sort(top_lines.begin(), top_lines.end());
	    if ((int)top_lines.size() > keep_k) top_lines.resize((size_t)keep_k);
	  }
	  std::vector<char> keep((size_t)m * m, 0);
	  for (size_t q = pos + 1; q < order.size(); q++) for (size_t at : line_at[q]) keep[at] = 1;
	  for (const auto &tl : top_lines) for (size_t at : line_at[tl.second]) keep[at] = 1;
	  save_store->keep_only(keep);
	}
      }
    }
    std::vector<int> surv;
    for (int idx : order) if (!cand[idx].cut) surv.push_back(idx);
    std::sort(surv.begin(), surv.end(), [&](int x, int y) {
      if (cand[x].score != cand[y].score) return cand[x].score < cand[y].score;
      if (cand[x].prio != cand[y].prio) return cand[x].prio > cand[y].prio;
      return x < y;
    });
    if ((int)surv.size() > keep_k) surv.resize((size_t)keep_k);
    return surv;
  };

  std::vector<int> all_order(cand.size());
  for (size_t t = 0; t < all_order.size(); t++) all_order[t] = (int)t;
  if (sb_early > 0)
    std::stable_sort(all_order.begin(), all_order.end(), [&](int x, int y) { return cand[x].prio > cand[y].prio; });

  std::vector<int> final_surv;
  long screen_saved = -1, screen_peak = 0;
  if (sb.screen_iters > 0 && (int)cand.size() >= 2 * sb.screen_keep) {
    SBStateStore stage1_store(m, ship_bits);
    std::vector<double> memo1((size_t)m * m, NAN);
    std::vector<int> surv = run_stage(all_order, sb.screen_iters, sb.screen_keep, NULL, memo1, &stage1_store, NULL, 0);
    // Keep Stage-1 ADMM states only for cells of the surviving top-K lines; free/unlink all others immediately
    std::vector<char> keep_mask((size_t)m * m, 0);
    for (int idx : surv) {
      cells(cand[idx]);
      for (size_t t = 0; t < cl.size(); t++) keep_mask[(size_t)cl[t].first * m + cl[t].second] = 1;
    }
    stage1_store.keep_only(keep_mask);
    std::vector<double> memo2((size_t)m * m, NAN);
    screen_saved = stage1_store.saved;  screen_peak = stage1_store.peak;
    final_surv = run_stage(surv, sb_iters, 1, &memo1, memo2, NULL, &stage1_store, sb.screen_iters);
    for (double v : memo2) if (!std::isnan(v)) smax = std::max(smax, v);
    if (smax == 0.0) for (double v : memo1) if (!std::isnan(v)) smax = std::max(smax, v);
  } else {
    std::vector<double> memo((size_t)m * m, NAN);
    final_surv = run_stage(all_order, sb_iters, 1, NULL, memo, NULL, NULL, 0);
    for (double v : memo) if (!std::isnan(v)) smax = std::max(smax, v);
  }
  const Cand *best = &cand[final_surv[0]];
  // sb.reuse: the chosen line's children as bounded here, for the caller (a child fathomed here is not
  // created; the others start from their bound here)
  long line_fath = 0, line_have = 0;
  if (line_out && sb_reuse > 0) {
    cells(*best);
    for (size_t t = 0; t < cl.size(); t++) {
      const size_t at = (size_t)cl[t].first * m + cl[t].second;
      if (!cell_have[at]) continue;
      (*line_out)[std::make_pair(frow[cl[t].first], fcol[cl[t].second])] = cell_res[at];
      line_have++;  line_fath += cell_res[at].fathomed ? 1 : 0;
    }
  }
  bp->how = BRANCH_FIXED;
  bp->choose_row = best->row;
  bp->fixed_index_in_U = best->k;
  bp->fixed_index_in_assign = best->row ? frow[best->k] : fcol[best->k];

  const double cpu = (double)(clock() - t0) / CLOCKS_PER_SEC;
  stats->anotherStrongBranch(node.depth, solves, iters, cpu);
  if (trace_file) {
    char buf[256];
    snprintf(buf, sizeof buf, "sb depth %d fixes ", node.depth);
    std::string msg = buf + fixes;   // (the fixes of a deep node are longer than buf)
    snprintf(buf, sizeof buf, " gap %.4f | chose %c%d score %.6g open %d | %ld solves%s, %ld reused, %ld retried, %ld failed, %ld iterations, %.2f CPU s, largest shortfall %.4f |",
	     rel_gap, best->row ? 'r' : 'c', bp->fixed_index_in_assign, best->score,
	     best->open, solves, pooled ? " (pooled)" : "", reused, retried, failed, iters, cpu, smax);
    msg += buf;
    for (const Cand &c : cand) {   // line:marginal score:score:children still open
      snprintf(buf, sizeof buf, " %c%d:%.4f:%s%.6g:%d", c.row ? 'r' : 'c', c.row ? frow[c.k] : fcol[c.k], c.marg,
	       c.cut ? ">" : "", c.score, c.open);
      msg += buf;
    }
    if (line_out && sb_reuse > 0) {
      snprintf(buf, sizeof buf, " | reuse %ld children, %ld fathomed", line_have, line_fath);
      msg += buf;
    }
    if (screen_saved >= 0) {   // sb.screen: the stage-1 states saved for stage 2, and the most held at once
      snprintf(buf, sizeof buf, " | screen states %ld, peak %ld", screen_saved, screen_peak);
      msg += buf;
    }
    if (FILE *f = fopen(trace_file, "a")) { fprintf(f, "%s\n", msg.c_str());  fclose(f); }
  }
  return true;
}
#endif

//extern stopwatch s_init,s_fw,s_update,s_lap,s_dir;


/*
============================================================

 solveSmallQAP(q,a,obj,p);

 A node with at most three unassigned facilities: try every
 assignment of the free facilities (rows, in order) to the free
 locations, the permutations of the locations in lexicographic
 order, and keep the first with the smallest objective. The
 search enumerates its size-3 nodes; a smaller node is the root
 of an n <= 2 problem, which the bound code cannot handle.
 (It replaced solveSize3QAP, the 2000 code's six cases written
 out in the same order with the same tie rule, Dec 3, 2026.)

============================================================
 */
void solveSmallQAP(QAP *q,const QAPAssignment &a,double &obj_save,
		   int *p_save)
{
  int rows[3], cols[3], m = 0, k = 0;
  Index *p = copy_array<Index>(a.p,a.n);

  for(int i=0;i<a.n;i++) if(a.p[i] < 0)    rows[m++] = i;
  for(int j=0;j<a.n;j++) if(a.pinv[j] < 0) cols[k++] = j;

  obj_save = 1e100;
  std::sort(cols, cols + m);
  do {
    for(int i=0;i<m;i++) p[rows[i]] = cols[i];
    double obj = QAPobjective(q,p,a.n);
    if(obj < obj_save) {
      obj_save = obj;
      for(int i=0;i<a.n;i++) p_save[i] = p[i];
    }
  } while(std::next_permutation(cols, cols + m));
  delete [] p;
}

/*
============================================================

  param = pick_param(...);

  the node's block (params.h): the first whose condition its depth and
  relative gap meet, the gap from the larger of its inherited and
  predicted bounds (rel_gap, which the statistics keep). No memory is
  allocated.

============================================================
 */
BNBParameters *pick_param(const QAPAssignment &node,double root,double opt,
			  BNBParameters *params,int &i,double &rel_gap,
			  int nlevel)
{
  const double bnd = std::max(node.bound, node.predicted_bound);
  rel_gap = computeRelativeGap(opt,root,bnd);
  i = params_select(params, nlevel, node.depth, rel_gap);
  return &params[i];
}

double root_qpb_bound(QAP *q, BNBParameters *params, int nlevel)
{
  QAPAssignment root(q->A->m);
  return node_qpb_bound(q, root, &params[params_select(params, nlevel, 0, 1.0)]);
}

/*
  node_qpb_bound(q, node, param): the node's bound of param's kind with its
  iteration budget, cold and run to that budget (no early exit at an
  incumbent), as the root's. The estimator scores children with it
  (QAP_EST_CHILD_QPB). (Until Dec 6, 2026 GLB and QP/GLB blocks ran the
  parametric QPB here; no run had one at the root.)
*/
double node_qpb_bound(QAP *q, const QAPAssignment &node, BNBParameters *param)
{
  QAP *qr = new QAP(q->A->m);
  reduceQAP(q, qr, node);
  const int n = qr->A->m;
  MAT *X = m_get(n, n), *U = m_get(n, n);
  QPBParameters qpbp;
  qpbp.shift = qr->shift;
  qpbp.inc = 1.0e100;          // no early exit: the full iteration budget, as at the root of a run
  qpbp.maxier = param->maxier_bnd;
  qpbp.maxier_nofathom = param->maxier_nofathom;
  qpbp.step = param->param_step;
  qpbp.save_best = true;
  qpbp.feasible = true;
  double bound = 0;
  init_X(X, n);
  switch (param->which_bound) {
  case PB_BND:
  case QP_BND:
    bound = qpbnd(qr->A, qr->B, qr->C, X, U, &qpbp);
    break;
  case QP_BND_PARAM:
    bound = qpbnd_parametric(qr->A, qr->B, qr->C, X, U, &qpbp);
    break;
  case QP_GLB_BND:
    bound = qp_glb_bnd(qr->A, qr->B, qr->C, X, U, &qpbp);
    break;
  case GLB_BND:
    bound = glbnd(qr->A, qr->B, qr->C, U, qr->shift);
    break;
  }
  m_free(X); m_free(U);
  delete qr;
  return bound;
}


/*
============================================================
 init_X_warm(node, X);

 Starting point for node's Frank-Wolfe bound: its parent's X with the
 row and column the node fixed removed (init_X_from_parent), when the
 node carries one (see WarmStart in assign.h) and differs from that
 parent by exactly one assignment; otherwise the uniform matrix.
 Fathomed nodes need far fewer iterations from there.
============================================================
 */
static void init_X_warm(const QAPAssignment &node, MAT *X)
{
  int di, dj;
  if (node.warm && (int)node.warm->X->m == (int)X->m + 1 &&
      warm_child_offsets(node, di, dj))
    init_X_from_parent(X, node.warm->X, di, dj);
  else
    init_X(X, X->m);
}

/*
============================================================

 bnb(q,stack,soln,stats,max_CPU,max_bnds,params,nlevel,
     max_depth, dive);

 Solve a quadratic assignment problem q using a branch-and-
 bound algorithm.  See qap.h for a description of the 
 format of the QAP data structure q.

 soln may contain an initial feasible point to the QAP,
 along with an associated objective value.  Upon return
 from bnb(), it will contain the optimal solution to the
 QAP.

 stats contains information about the number of nodes 
 processed, see stats.h for more info.

 max_CPU, max_bnds, max_returned_depth: unused. They stopped the search
          early in the old MW (master-worker) build, whose code paths were
          removed in Nov 2026; -t and -d are the standalone equivalents.

 params: An array of BNBParameters structures.  params[i]
         contains branching rules and parameters to be used
         for a certain section of the tree.

 nlevel: size of params

 max_depth: if nonnegative, do not process any node deeper
            than max_depth.  A list of nodes of depth max_depth
            will be returned in stack.

 dive: if true, perform a single 'dive' down the tree, i.e.
       rather than adding all children to the todo list, 
       randomly select one.  Used to estimate size of branch
       and bound tree.

============================================================
 */
void bnb(QAP *q,Node *&stack,QAPSolution *s,QAPStatistics *stats,
         int max_CPU, int max_computed_bounds,
	 BNBParameters *params, int nlevel, int max_depth,
	 bool dive, int max_returned_depth)
{
  int i,j;

  int kids, strat;
  int loc_in_row, loc_kept;
  int *p;
  int n = q->A->m, m;
  double obj, bound, rel_gap;

  BNBParameters *param;
  QAPAssignment a(n),kid[n],node;
  QPBParameters *qpbp;    
  BranchParameters *bp = new BranchParameters();
  
  QAP *qr;
  MAT *X,*U;

  Node *too_deep = NULL; // list of nodes that were too deep to process.

  double factor = params->est_factor;

  double val, sum_of_scores, sum_so_far, importance;

  // ************ initialization **********************
  if (max_depth < 0)
    max_depth = 100000;

  {
    QAPStatistics::ctr_type fw0 = stats->fw_iter;
    stats->start();                    // (which zeroes fw_iter)
    if (bnb_resumed) stats->fw_iter = fw0;
  }
  const double session_start = stats->total_time;
  double next_checkpoint = stats->total_time + bnb_checkpoint_every;
  bnb_stopped = false;

  qpbp = new QPBParameters();
  qpbp->compute_lapU = false;  
  qpbp->lapU = 0.0;   qpbp->lap_scale = 1.0;  
  qpbp->save_best = true;
  qpbp->feasible = true;

  X = m_get(n,n);
  U = m_get(n,n);
  p = new int[n];
  qr = new QAP(n);

  static const char *node_trace_file = *setting_s("QAP_NODE_TRACE") ? setting_s("QAP_NODE_TRACE") : NULL;
  const char *trace = dive ? NULL : node_trace_file;   // node_trace above
  const int dnn_warm = (int)setting_i("dnn.warm");   // a child's DNN starts from its parent's final state
  const Guide guide = dive ? Guide() : load_guide(setting_s("QAP_GUIDE_FILE"), n);
  bool guide_return = false;

  // *********** branch and bound *********************
  while (stack != NULL)
    {
      // Checkpoints and the time limit are taken here, before the next node
      // is popped, so a saved stack never loses a node.
      if (bnb_state_file) {
	if (bnb_stop_requested || guide_return ||
	    (bnb_time_limit > 0 &&
	     stats->total_time - session_start >= bnb_time_limit)) {
	  while (too_deep != NULL) {         // keep nodes set aside by -d
	    list_head_insert(stack, too_deep->data);
	    list_head_remove(too_deep);
	  }
	  // driver.C writes the final state once, after list_clean_up.
	  bnb_stopped = true;
	  break;
	}
	if (bnb_checkpoint_every > 0 && stats->total_time >= next_checkpoint) {
	  // the nodes set aside by -d belong to the saved state too (the stop
	  // path above moves them for good; here they go back afterwards so
	  // the run continues unchanged, in the same order)
	  int moved = 0;
	  for (Node *t = too_deep; t != NULL; t = t->link) {
	    list_head_insert(stack, t->data);
	    moved++;
	  }
	  if (!write_state(bnb_state_file, stack, s, stats)) exit(1);
	  for (; moved > 0; moved--) list_head_remove(stack);
	  next_checkpoint = stats->total_time + bnb_checkpoint_every;
	}
      }
      if (bnb_incumbent_file) {
	static long inc_tick = 0;
	if (bnb_incumbent_poke || inc_tick++ % std::max(1, bnb_incumbent_every) == 0) {
	  bnb_incumbent_poke = 0;
	  read_incumbent_file(s, n);
	}
      }
      const bool had_guide_target = !guide.perms.empty() && s->getObjective() <= guide.obj + 1e-9;

      pop(stack, node, stats);
      stats->startIteration(node.depth);


      if (node.depth > max_depth) {
	if (save_too_deep) {
	    list_head_insert(too_deep,node);
	}
	continue;
      }

      // It may happen that the incumbent value was updated
      // since this node was put on the stack.  Check to see if the
      // new incumbent value is low enough to fathom this node: by the
      // bound it inherited or by the one its parent predicted for it
      // (parent bound + U_ij, a valid lower bound; branch.C fathomed on it
      // against the incumbent of that time).
      if (std::max(node.bound, node.predicted_bound) > s->getObjective() - DELTA) {
	//std::cout << "Fathomed due to updated incumbent (" 
	//     << s->getObjective() << ")" << std::endl;
	stats->anotherDiscard(node.depth);
	if (trace) node_trace(trace, node, 'P', NAN, NAN, NAN, s->getObjective() - DELTA, stats->ier_start_time);
	continue;
      }

      // determine how far down the tree we are, and choose
      // the appropriate parameters object.
      param = pick_param(node,stats->root_bound,s->getObjective(),
			 params,strat,rel_gap, nlevel);

      if (!dive) {
	stats->updateRelativeGap(node.depth,rel_gap);
	stats->anotherNode(node.depth,strat);
      }
      else {
	/*	std::cout << "depth = " << node.depth
	     << ", rel gap = " << rel_gap 
	     << ", factor = " << factor << std::endl;
	*/
	stats->updateRelativeGap(node.depth,rel_gap,factor);
	stats->anotherNode(node.depth,strat,factor);
      }

      if (stats->node % PRINT_MESSAGE_EVERY == 0) {
	print_time();
        std::cout << "nodes = " << stats->node << "  "
             << "stack size = " << stats->stack_size << "  "
             << "cpu time = " << stats->total_time << "  "
             << std::endl;
      }

      /*
      if(node.depth >= 0) {
	std::cout << "*** Node #" << stats->node 
		  << ", Level = " << node.n - node.nfix 
		  << ", Depth = " << node.depth
		  << "  stack size = " << stats->stack_size 
		  << std::endl;
	node.print(std::cout);
      }
      */

      // three or fewer free facilities: enumerated by one of the three below
      if (trace && node.n - node.nfix <= 3)
	node_trace(trace, node, 'E', NAN, NAN, NAN, s->getObjective() - DELTA, stats->ier_start_time);

      // If the assignment corresponds to a permutation, there is no
      // need to compute a bound: just compute the objective value
      // corresponding to the permutation, update, and continue.
      if (node.isPermutation()) {
	stats->anotherEnumeration();
	obj = QAPobjective(q,node);
	s->update(obj,node.p);
	if (!had_guide_target && !guide.perms.empty() && s->getObjective() <= guide.obj + 1e-9)
	  guide_return = true;
	continue;
      }

      // At most three unassigned facilities: enumerate the (at most six)
      // completions and keep the best.
      if (node.n - node.nfix <= 3) {
	stats->anotherEnumeration();
	solveSmallQAP(q,node,obj,p);
	s->update(obj,p);
	if (!had_guide_target && !guide.perms.empty() && s->getObjective() <= guide.obj + 1e-9)
	  guide_return = true;
	continue;
      }

      // If k assignments have already been made, then we can
      // reduce the problem of computing a bound on (A,B,C) to
      // the problem of computing a bound on (A',B',C') where
      // (A',B',C') are (n-k) x (n-k) matrices.

      reduceQAP(q, qr, node);

      m  = qr->A->m;             // m = size of reduced QAP = n - k
      X = m_resize(X,m,m);
      U = m_resize(U,m,m);

      // ************* bound computation *************

      qpbp->shift = qr->shift;
      qpbp->inc = s->getObjective();
      qpbp->cutoff_slack = DELTA;   // this node is fathomed at inc - DELTA: FW may stop there

      qpbp->maxier = param->maxier_bnd;
      qpbp->maxier_nofathom = param->maxier_nofathom;
      qpbp->step = param->param_step;
      qpbp->fw_iter = 0;

      switch(param->which_bound) {

      case PB_BND:
	init_X(X,m);
	bound = qpbnd(qr->A,qr->B,qr->C,X,U,qpbp);
	break;

      case QP_BND_PARAM:
	init_X_warm(node, X);
	bound = qpbnd_parametric(qr->A,qr->B,qr->C,X,U,qpbp);

	break;
      case QP_BND:

	init_X(X,m);
	bound = qpbnd(qr->A,qr->B,qr->C,X,U,qpbp);
	break;
      case QP_GLB_BND:

	init_X(X,m);
	bound = qp_glb_bnd(qr->A,qr->B,qr->C,X,U,qpbp);
	break;

      case GLB_BND:

	bound = glbnd(qr->A,qr->B,qr->C,U,qr->shift);
	break;
      }


      /*
      if((node.depth >= 8)&&(node.p[0]==11)) {
	printf("%d Bnd = %.2f, Parent = %.2f, Predicted = %.2f, Depth = %d\n",
	       strat,bound,node.bound,node.predicted_bound,node.depth);
      }
      */
      node.bound = std::max(std::max(bound, node.bound), node.predicted_bound);
      if (node.depth == 0) stats->root_bound = bound;

      // ************** DNN bound (-x) **************
      // A much stronger, much more expensive bound for nodes near the top
      // that QPB cannot fathom (see dnn.h, experiments/dnn_bound). It is used
      // only to fathom and in node.bound: branch() below still gets the QPB
      // bound, since bound + U_ij is only valid with the QPB value and U.
      // (node.bound also feeds pick_param, the children's inherited bounds and
      // some branching scores, so the search differs from a QPB-only run even
      // where the DNN bound does not fathom.) Skipped until there is a real
      // incumbent: against 1e100 nothing fathoms and every call runs to its limit.
      bool dnn_fathomed = false, dnn_ran = false;
      double dnn_lb = NAN, cut_lb = NAN;   // for the node trace (NAN: not run)
      char dnn_fate = 0;                   // 'D' or 'C' when one of them fathomed
      void *dnn_keep = NULL;   // this node's DNN state, for its children
      std::vector<double> dnn_xbar;   // its primal marginals, for rule 8
      std::vector<double> dnn_ycov_r, dnn_ycov_c;   // full-Y covariance line sums, for rule 12
      std::vector<double> sb_xbar;    // the same for strong branching's shortlist: dnn_xbar keeps its rule 8/9 meaning (est.xbar reads it)
      std::vector<double> sb_ycov_r, sb_ycov_c;
      std::string dnn_pool_out;       // its cut pool for its children (QAP_DNN_POOL)
      // dnn.ext=k: below the anchor (the deepest depth at which a block lists
      // DNN, params_dnn_anchor) a node whose parent's DNN bound ran and did not
      // fathom keeps the DNN bound, up to k levels down, with [settings]' DNN
      // values; under a fathomed or a QPB-only node nothing changes. The count
      // travels with the parent's warm start and is kept in state files (version
      // 4). Without it a last-level miss hands its whole subtree to QPB alone
      // (580,000 nodes under two depth-7 misses in the laptop nug30 run; Goux's D8).
      static const int dnn_ext = (int)setting_i("dnn.ext");
      const int dnn_ext_in = node.warm ? node.warm->dnn_ext : 0;
#ifdef HAVE_DNN
      NodeRC rc;
      FILE *geo_trace = nullptr;
      int rc_child_visits = 0;
      bool rc_child_witness = false;
      // the node's DNN values: its block's, or [settings]' under dnn.ext
      const DNNBlock *db = param->dnn ? param->dnn : dnn_ext_in > 0 ? params_ext_dnn() : NULL;
      // node.bound, not the raw QPB value: a node the inherited or predicted
      // bound already fathoms needs no DNN solve
      if (node.bound <= s->getObjective() - DELTA && m >= 2 && s->getObjective() < 1e99 && db) {
	const double inc = s->getObjective();
	const double gap = (inc - node.bound) / std::max(inc - stats->root_bound, 1e-9);
	if (gap <= db->v.d("dnn.maxgap")) {
	  DNNParams dp;
	  // giving up early on a node that would fathom costs its whole subtree
	  dp.hopeless_after = (int)db->v.i("dnn.giveup");
	  dp.hopeless_after_warm = (int)db->v.i("dnn.giveup_warm");
	  // The DNN parameters come from the node's block (params.h; [settings] and
	  // its [dnn] section), whose registry defaults (settings.C) are the nug30
	  // record recipe of Nov 7 2026 (experiments/
	  // nug30_solve/README.md; RUNNING.md "The nug30 record setting"; the old
	  // defaults, for reproducing earlier controls: gamma1 0, gamma 1.6, cheb 2,
	  // tight_lam 0, gu_zone 0, beta 0.3, refresh 20, warm_y 0, ext 0).
	  // Peaceman-Rachford first dual step and Chebyshev filter degree of the
	  // subspace eigensolver (experiments/eigensolver); tight lam_hi for the
	  // filter (wil50_feasibility/solvers/accel); the gap-ratio give-up rule
	  // (wil50_feasibility/tuning); a give-up within GU_ZONE of the cutoff
	  // confirmed 100 iterations later (Goux's D6); the ADMM penalty (0.21 =
	  // Goux's 0.3 x 0.7; dnn.py's is 1); a full eigendecomposition every
	  // REFRESH iterations.
	  dnn_solver_params(*db, dp);
	  dp.hopeless_gap_ratio = db->v.d("dnn.gap_ratio");
	  dp.hopeless_zone = db->v.d("dnn.gu_zone");
	  // cut phase (cut.zone, experiments/wil50_feasibility/stronger_bounds,
	  // roadmap/admm/cpadmm): when the uncut bound ends within this fraction of
	  // |incumbent| of the cutoff, one CP-ADMM solve with regional triangle cuts
	  // separated on its own iterates (cut.k first, then cut.cp's K every k
	  // iterations), stopping at the cutoff (dnn_cut_cp). Regions: the prefixes
	  // of the cut.grid=R:C grid over the original indices of side cut.side (0:
	  // the first matrix; wil50 5:10, nug30 5:6 on side 1), cut.regions, or the
	  // prefixes of the free elements. Every value is certified.
	  // (a block's [dnn] section with cut.zone = 0 has no phase: on nug30 the
	  // depth-2 phases pay and the depth-3 ones do not, experiments/
	  // wil50_feasibility/tuning, refine/; version 1 had cut.maxdepth)
	  const double cut_zone = db->v.d("cut.zone");
	  // warm start from the parent's final multiplier, when the parent's
	  // DNN bound ran and missed and this node fixes one more facility
	  DNNWarm start, *save = (dnn_warm || param->rule == BRANCH_DNN_XBAR || param->rule == BRANCH_XBAR_LOOKAHEAD || param->rule == BRANCH_SIZE_XBAR_LOOKAHEAD || param->rule == BRANCH_HYBRID_LA || cut_zone > 0) ? new DNNWarm : NULL;
	  const DNNWarm *sp = NULL;
	  int di, dj;
	  // QAP_DNN_WARM_Y=2 (default; experiments/wil50_feasibility/warm_y): the
	  // child also starts from the parent's final Y conditioned on its new
	  // assignment (1: restricted); 0 the parent's Z only. Falls back to Z
	  // only when the parent's Y is missing.
	  static const int warm_y = (int)setting_i("dnn.warm_y");
	  if (dnn_warm && node.warm && node.warm->dnn &&
	      ((DNNWarm *)node.warm->dnn)->m == m + 1 && warm_child_offsets(node, di, dj)) {
	    const DNNWarm &pw = *(DNNWarm *)node.warm->dnn;
	    if (warm_y > 0 && dnn_warm_child(pw, di, dj, start, warm_y) && !start.Y.empty()) {
	      sp = &start;
	      dp.warm_primal = 1;
	    } else if (dnn_warm_child(pw, di, dj, start)) {
	      sp = &start;
	    }
	  }
	  // QAP_DNN_POOL=1 (experiments/pool_inheritance, wil50_feasibility/
	  // pool_search): a node whose cut phase ran hands its cut pool (the
	  // cuts with a positive multiplier in the solve its children start from,
	  // at those multipliers) to its children with that solve's state. A child
	  // with a pool solves with it frozen in place of the uncut solve (same
	  // iteration limit and give-up rule); its cut phase, if it runs, starts
	  // from the pool and that solve, and hands on its own pool; without a cut
	  // phase the child hands on the inherited pool. The pool travels in state
	  // files (the DNN state does not). QAP_DNN_POOL_CHECK=K checks each
	  // assembled term on K random permutations; QAP_DNN_TRACE=file appends a
	  // line per DNN node.
	  static const int dnn_pool = (int)setting_i("pool.on");
	  static const int pool_check = (int)setting_i("QAP_DNN_POOL_CHECK");
	  static const char *dnn_trace = *setting_s("QAP_DNN_TRACE") ? setting_s("QAP_DNN_TRACE") : NULL;
	  static const int dnn_trace_hist = (int)setting_i("QAP_DNN_TRACE_HIST");
	  static const int dnn_trace_first = (int)setting_i("QAP_DNN_TRACE_FIRST");
	  static const int cut_side = (int)setting_i("cut.side");
	  std::vector<int> free_orig, other_orig, other_at(n);   // other_at: where the other side's fixed elements are
	  for (int a = 0; a < n; a++) {
	    if ((cut_side == 0 ? node.p[a] : node.pinv[a]) == NONE) free_orig.push_back(a);
	    if ((cut_side == 0 ? node.pinv[a] : node.p[a]) == NONE) other_orig.push_back(a);
	    other_at[a] = cut_side == 0 ? node.pinv[a] : node.p[a];
	  }
	  DNNPool pool_in, pool_mid;
	  bool have_pool = dnn_pool && node.warm && !node.warm->dnn_pool.empty() &&
	    dnn_pool_decode(node.warm->dnn_pool, pool_in) && pool_in.side == cut_side && !pool_in.cuts.empty();
	  // kept4: inherited rows of four or more members (cut.hyper); kept_swap: inherited interchange rows (cut.swap)
	  int pool_kept = 0, pool_dropped = 0, pool_kept4 = 0, pool_kept_swap = 0;
	  // cut.swap = K (dnncut.h, DNNSwapData): interchange rows, optimality cuts built from the whole
	  // problem and the node's assignment. Every bound below then holds for the global optima inside
	  // the node (which is all a fathom needs), not for the node's own minimum.
	  const int cut_swap = (int)db->v.i("cut.swap");
	  DNNSwapData swap_data = {q->A, q->B, q->C, {}};
	  if (cut_swap > 0 && m < n) swap_data.p.assign(node.p, node.p + n);
	  const DNNSwapData *const swap_ptr = swap_data.p.empty() ? NULL : &swap_data;
	  // Apply the node's policy before any RC certificate allocation.
	  const bool rc_enabled = DELTA > 0 && m <= db->v.i("cut.rc_max_free");
	  dp.rc_compact = rc_enabled && db->v.i("cut.rc_compact") != 0;
	  dp.rc_auto_scale = rc_enabled && db->v.i("cut.rc_auto_scale") != 0;
	  dp.save_basis = (cut_zone > 0 && save && db->v.i("cut.warm_basis") != 0) ? 1 : 0;
	  DNNResult r;
	  // QAP_DNN_TRACE_FIRST: the first solve's value at each check (a retry's checks follow the failed solve's)
	  std::vector<std::pair<int, double>> first_hist;
	  if (dnn_trace && dnn_trace_first) dp.check_log = &first_hist;
	  if (have_pool) {
	    DNNCutParams pc;
	    pc.side = cut_side; pc.pool_in = &pool_in; pc.pool_out = &pool_mid;
	    pc.other_orig = &other_orig; pc.other_at = &other_at; pc.pool_check = pool_check;
	    pc.swap = swap_ptr;
	    if (rc_enabled)
	      pc.rc_frozen_nodes = (int)db->v.i("cut.rc_frozen_nodes");
	    r = dnn_pool_bound(qr->A, qr->B, qr->C, qr->shift, inc - DELTA, dp, free_orig, n, pc, sp, save,
	                       &pool_kept, &pool_dropped, &pool_kept4, &pool_kept_swap);
	    // A retry can replace r. Retain the first attempt for the trace.
	    rc.frozen_probe = r.frozen_probe;
	    if (rc.frozen_probe.iteration) {
	      rc.frozen_cutoff = inc - DELTA;
	      rc.base = std::max(node.bound, rc.frozen_probe.best);
	      rc.bound = std::max(node.bound, r.lb);
	    }
	    if (pool_kept == 0) have_pool = false;
	  } else
	    r = dnn_bound(qr->A, qr->B, qr->C, qr->shift, inc - DELTA, dp, sp, save);
	  // tai_solves (pool_retry.patch): a pooled first solve can fail outright: its frozen pool no longer fits the
	  // child and the certified value ends far below the bound the node inherited (tai35b, depth 7: -3.1e11
	  // against 2.8e8), or there is no certificate at all (-inf). Such a node was then outside cut.zone, got
	  // no phase, and handed the failed state and pool to its children, none of which certified either.
	  // When the pooled solve ends unfathomed more than 1% of |incumbent| below the inherited bound, solve the
	  // node again without the pool (the plain first solve from the parent's state); the phase then starts
	  // from that solve with no inherited pool. The iterations and CPU of the failed solve are kept in the counts.
	  // dnn.retry = 1 turns both retries on (off by default: cognac's behaviour, and the settings record shows
	  // it); each one is in the DNN trace as "retry S rlb X" (S: 1 without the pool, 2 cold, 3 both; X the
	  // first failed bound), since the line's warm and pool fields describe the node, not the solve that counted.
	  const int dnn_retry = (int)db->v.i("dnn.retry");
	  int retry_steps = 0;
	  double retry_lb = 0;
	  if (dnn_retry && have_pool && r.status != DNN_FATHOMED && !(r.lb >= node.bound - 0.01 * std::max(1.0, fabs(inc)))) {
	    const DNNResult failed = r;
	    retry_steps |= 1; retry_lb = failed.lb;
	    r = dnn_bound(qr->A, qr->B, qr->C, qr->shift, inc - DELTA, dp, sp, save);
	    r.iterations += failed.iterations; r.cpu += failed.cpu;
	    have_pool = false; pool_kept = 0;
	    static long retries = 0;
	    if (++retries <= 20) std::cerr << "pool retry: depth " << node.depth << ", pooled first solve " << failed.lb
	                                   << " against the inherited " << node.bound << "; without the pool " << r.lb << std::endl;
	  }
	  // ... and when the solve from the parent's state fails the same way with no pool in it (tai35b's second
	  // route, depth 7: -inf and -2.2e11 after the retry above), the parent's state itself does not fit the
	  // child: solve the node cold.
	  if (dnn_retry && sp && r.status != DNN_FATHOMED && !(r.lb >= node.bound - 0.01 * std::max(1.0, fabs(inc)))) {
	    const DNNResult failed = r;
	    if (!retry_steps) retry_lb = failed.lb;
	    retry_steps |= 2;
	    dp.warm_primal = 0;
	    r = dnn_bound(qr->A, qr->B, qr->C, qr->shift, inc - DELTA, dp, NULL, save);
	    r.iterations += failed.iterations; r.cpu += failed.cpu;
	    have_pool = false; pool_kept = 0;
	    static long cold = 0;
	    if (++cold <= 20) std::cerr << "cold retry: depth " << node.depth << ", warm first solve " << failed.lb
	                                << " against the inherited " << node.bound << "; cold " << r.lb << std::endl;
	  }
	  dp.warm_primal = 0;   // the cut phase below sets its own
	  dp.save_basis = 0;
	  // Release the child warm start and parent's DNN state before dnn_cut_cp (saves ~1.2 GiB at m = 79).
	  start = DNNWarm();
	  node.set_warm(NULL);
	  const bool xbar_rule = param->rule == BRANCH_DNN_XBAR || param->rule == BRANCH_XBAR_LOOKAHEAD ||
	    param->rule == BRANCH_SIZE_XBAR_LOOKAHEAD || param->rule == BRANCH_HYBRID_LA;
	  const bool ycov_rule = param->rule == BRANCH_HYBRID_LA;
	  const bool xbar_sb = param->sb != NULL;   // strong branching shortlists by them
	  const bool ycov_sb = xbar_sb && (param->sb->shortlist == 2 || param->sb->shortlist == 3);
	  dp.check_log = NULL;  // the first solve's only: the phase has its own history
	  DNNWarm *cut_state = NULL;   // the cut phase's state for the children (QAP_DNN_POOL)
	  DNNCutResult cr_trace;
	  bool cut_ran = false;
	  bool cut_inplace = false;
	  std::vector<double> first_xbar, first_ycov_r, first_ycov_c;
	  dnn_ran = true;
	  dnn_lb = r.lb;
	  stats->anotherDNN(node.depth, r.status == DNN_FATHOMED, r.status == DNN_HOPELESS,
	                    r.iterations, r.cpu);
	  node.bound = std::max(node.bound, r.lb);
	  if (r.status == DNN_FATHOMED) { dnn_fathomed = true; dnn_fate = 'D'; }
	  if (!dnn_fathomed && cut_zone > 0 && save && save->m == m && r.lb > -HUGE_VAL &&
	      (inc - DELTA) - r.lb <= cut_zone * std::max(1.0, fabs(inc))) {
	    DNNCutParams cp;
	    // every value from the settings registry (settings.C has the ranges
	    // and one-line descriptions; the defaults are DNNCutParams's)
	    if (const char *e = setting_s("cut.grid"); *e) sscanf(e, "%d:%d", &cp.grid_rows, &cp.grid_cols);
	    // cut.regions = FILE: arbitrary regions, one per line, original indices of cut.side
	    // (experiments/bound_lab/regions: the cluster and line-prefix regions of tai*b)
	    {
	      static const std::vector<std::vector<int>> region_sets = [] {
	        std::vector<std::vector<int>> out;
	        const char *e = setting_s("cut.regions");
	        if (!*e) return out;
	        FILE *f = fopen(e, "r");
	        if (!f) { std::cerr << "cut.regions: cannot read " << e << std::endl; exit(2); }
	        char line[1 << 14];
	        while (fgets(line, sizeof line, f)) {
	          if (char *h = strchr(line, '#')) *h = 0;
	          std::vector<int> r; char *q = line;
	          for (;;) { char *end; long x = strtol(q, &end, 10); if (end == q) break; r.push_back((int)x); q = end; }
	          if (!r.empty()) out.push_back(r);
	        }
	        fclose(f);
	        if (out.empty()) { std::cerr << "cut.regions: no regions in " << e << std::endl; exit(2); }
	        return out;
	      }();
	      cp.regions = region_sets;
	    }
	    // cut.clusters = FILE or auto:K: disjoint cluster partition on cut.side
	    {
	      static const std::pair<int, std::vector<std::vector<int>>> cluster_cfg = [] {
	        std::pair<int, std::vector<std::vector<int>>> out = {0, {}};
	        const char *e = setting_s("cut.clusters");
	        if (!*e) return out;
	        if (strncmp(e, "auto:", 5) == 0) {
	          out.first = atoi(e + 5);
	          return out;
	        }
	        FILE *f = fopen(e, "r");
	        if (!f) { std::cerr << "cut.clusters: cannot read " << e << std::endl; exit(2); }
	        char line[1 << 14];
	        while (fgets(line, sizeof line, f)) {
	          if (char *h = strchr(line, '#')) *h = 0;
	          std::vector<int> r; char *q = line;
	          for (;;) { char *end; long x = strtol(q, &end, 10); if (end == q) break; r.push_back((int)x); q = end; }
	          if (!r.empty()) out.second.push_back(r);
	        }
	        fclose(f);
	        return out;
	      }();
	      cp.auto_clusters = cluster_cfg.first;
	      cp.clusters = cluster_cfg.second;
	    }
	    cp.side = (int)setting_i("cut.side");
	    dnn_cut_params(*db, cp);   // the block's: limits, stops, the CP-ADMM form
	    cp.trace_hist = dnn_trace && dnn_trace_hist;
	    if (cp.grid_rows == 0 && cp.regions.empty()) cp.prefix = true;
	    DNNPool pool_out;
	    if (dnn_pool && cp.side == cut_side) {
	      cp.pool_in = have_pool ? &pool_in : NULL;
	      cp.pool_out = &pool_out;
	      cp.other_orig = &other_orig; cp.other_at = &other_at; cp.pool_check = pool_check;
	    }
	    cp.swap = swap_ptr; cp.swap_k = cut_swap; cp.swap_eff = db->v.d("cut.swap_eff");
	    // Only exact integral objectives admit the integer target test.
	    const int rc_visits = rc_enabled ? (int)db->v.i("cut.rc_nodes") : 0;
	    rc_child_visits = rc_enabled ? (int)db->v.i("cut.rc_child_nodes") : 0;
	    rc_child_witness = db->v.i("cut.rc_child_witness") != 0;
	    rc.child_two_sided = db->v.i("cut.rc_child_two_sided") != 0;
	    rc.retry_budget = rc_child_visits ? (int)db->v.i("cut.rc_child_retry") : 0;
	    rc.retry_cap = (int)db->v.i("cut.rc_child_retry_cap");
	    rc.retry_pct = (int)db->v.i("cut.rc_child_retry_pct");
	    rc.split = rc_visits && db->v.i("cut.rc_split");
	    RCCertificate cert;
	    if (rc_visits || rc_child_visits) {
	      dp.rc_out = &cert;
	      if (dp.rc_compact) dp.rc_exit = &rc.search;
	    }
	    if (rc_enabled && have_pool && m <= db->v.i("cut.rc_probe_max")) {
	      dp.rc_probe_nodes = (int)db->v.i("cut.rc_probe_nodes");
	      dp.rc_probe_late = db->v.i("cut.rc_probe_late") != 0;
	      if (dp.rc_probe_nodes && dp.rc_probe_late) {
	        dp.rc_policy.cp_gap = db->v.d("cut.rc_probe_cp_gap");
	        dp.rc_policy.gl_gap = db->v.d("cut.rc_probe_gl_gap");
	        dp.rc_policy.record = db->v.i("cut.rc_probe_record") != 0;
	        dp.rc_accept = [&](double value, const std::vector<int> &local) {
	          std::vector<int> perm;
	          if (value < std::max(node.bound, r.lb) || value >= s->getObjective() ||
	              !NodeRC::restore(node, local, q, value, perm)) return false;
	          s->update(value, perm.data());
	          rc.probe_updated = true;
	          return true;
	        };
	      }
	    }
	    // Under pool.on=1 (or when children do not inherit warm states), avoid copying the 600 MB
	    // DNNWarm before dnn_cut_cp by extracting the 50 KB row-0 marginals/ycov first and reusing *save.
	    cut_inplace = (dnn_pool || !dnn_warm);
	    if (cut_inplace && (xbar_rule || ycov_rule || xbar_sb) && (int)save->Y.size() >= m * m + 1) {
	      first_xbar.assign(save->Y.begin() + 1, save->Y.begin() + (m * m + 1));
	      if (ycov_rule || ycov_sb) compute_dnn_ycov(*save, m, first_ycov_r, first_ycov_c);
	    }
	    DNNWarm *wc = cut_inplace ? save : new DNNWarm(*save);
	    DNNCutResult cr = dnn_cut_cp(qr->A, qr->B, qr->C, qr->shift, inc - DELTA, dp, free_orig, n, cp, wc, r.lb, r.primal);
	    rc.probes = cr.probes;
	    rc.probe_cutoff = inc - DELTA;  // The final trace cutoff can include a new incumbent.
	    rc.frozen = r.lb;
	    rc.base = std::max(node.bound, r.lb);
	    rc.bound = std::max(node.bound, cr.best_lb);
	    if (dp.rc_out && cr.status != DNN_ERROR && cr.status != DNN_FATHOMED && cr.iterations > 0 && cr.best_lb <= inc - DELTA)
	      rc.apply(cert, *qr, node, q, s, rc_visits, cr, dp.rc_exit != nullptr);
	    if ((rc.updated || rc.probe_updated) && !had_guide_target && !guide.perms.empty() && s->getObjective() <= guide.obj + 1e-9)
	      guide_return = true;
	    cut_ran = true; cr_trace = cr; cut_lb = cr.best_lb;
	    if (dnn_pool && cr.status != DNN_FATHOMED && !pool_out.cuts.empty() && wc->m == m) {
	      dnn_pool_out = dnn_pool_encode(pool_out);
	      cut_state = wc;
	    } else if (!cut_inplace)
	      delete wc;
	    stats->anotherCut(node.depth, cr.status == DNN_FATHOMED, cr.cpu);
	    node.bound = std::max(node.bound, cr.best_lb);
	    if (cr.status == DNN_FATHOMED) { dnn_fathomed = true; dnn_fate = 'C'; }
	  }
	  if (save && !dnn_fathomed && save->m == m && (xbar_rule || ycov_rule || xbar_sb)) {
	    // x_ij = Y_0,(ij) of the final primal iterate (row 0 of the lifted
	    // matrix, after the leading 1), m x m row-major in local indices;
	    // cut.xbar = 1: the cut phase's final iterate when a phase ran
	    const int cut_xbar = (int)db->v.i("cut.xbar");
	    const bool use_cut_xbar = cut_xbar && cut_state && cut_state->m == m && (int)cut_state->Y.size() >= m * m + 1;
	    const int n1 = m * m + 1;
	    if (!use_cut_xbar && cut_inplace && !first_xbar.empty()) {
	      if (xbar_rule) dnn_xbar = first_xbar;
	      if (xbar_sb) sb_xbar = first_xbar;
	      if (ycov_rule) { dnn_ycov_r = first_ycov_r; dnn_ycov_c = first_ycov_c; }
	      if (ycov_sb) { sb_ycov_r = first_ycov_r; sb_ycov_c = first_ycov_c; }
	    } else {
	      const DNNWarm *xs = use_cut_xbar ? cut_state : save;
	      if (xbar_rule) dnn_xbar.assign(xs->Y.begin() + 1, xs->Y.begin() + n1);
	      if (xbar_sb) sb_xbar.assign(xs->Y.begin() + 1, xs->Y.begin() + n1);
	      if (ycov_rule || ycov_sb) {
	        std::vector<double> yr, yc;
	        compute_dnn_ycov(*xs, m, yr, yc);
	        if (ycov_rule) { dnn_ycov_r = yr; dnn_ycov_c = yc; }
	        if (ycov_sb) { sb_ycov_r = std::move(yr); sb_ycov_c = std::move(yc); }
	      }
	    }
	  }
	  if (have_pool && dnn_pool_out.empty() && !dnn_fathomed && !pool_mid.cuts.empty())
	    dnn_pool_out = dnn_pool_encode(pool_mid);   // no cut phase: hand on the inherited pool
	  if (cut_state && cut_state != save && save && !dnn_fathomed) { *save = std::move(*cut_state); }
	  if (cut_state != save) delete cut_state;
	  if (save) {
	    save->K = save->kb = 0;
	    save->Xs.clear(); save->Xs.shrink_to_fit();
	    save->vtop.clear(); save->vtop.shrink_to_fit();
	  }
	  if (dnn_trace) {
	    if (FILE *tf = fopen(dnn_trace, "a")) {
	      fprintf(tf, "pid %d depth %d fixes", (int)getpid(), node.depth);
	      for (int a = 0; a < n; a++) if (node.p[a] != NONE) fprintf(tf, " %d:%d", a, (int)node.p[a]);
	      fprintf(tf, " | first lb %.4f primal %.4f status %s iters %d cpu %.2f warm %d pool %d kept %d dropped %d",
	              r.lb, r.primal, dnn_status_name(r.status), r.iterations, r.cpu, sp ? 1 : 0,
	              have_pool ? 1 : 0, pool_kept, pool_dropped);
	      if (pool_kept4) fprintf(tf, " kept4 %d", pool_kept4);
	      if (pool_kept_swap) fprintf(tf, " kept_swap %d", pool_kept_swap);   // the first lb is then not the node's minimum
	      if (retry_steps) fprintf(tf, " retry %d rlb %.4f", retry_steps, retry_lb);
	      if (rc.frozen_probe.iteration) fputs(rc.frozen_fields().c_str(), tf);
	      fprintf(tf, " | cut %d", cut_ran ? 1 : 0);
	      if (cut_ran) fprintf(tf, " best %.4f rounds %d iters %d cpu %.2f status %s cp 1 active %d stalled %d gaveup %d",
	                           cr_trace.best_lb, cr_trace.rounds, cr_trace.iterations, cr_trace.cpu,
	                           dnn_status_name(cr_trace.status), cr_trace.active, cr_trace.stalled, cr_trace.gaveup);
	      if (cut_ran && cr_trace.hyp_rows >= 0) fprintf(tf, " hyper %d active %d", cr_trace.hyp_rows, cr_trace.hyp_active);
	      if (cut_ran && cut_swap > 0) fprintf(tf, " swap %d/%d", cr_trace.swap_active, cr_trace.swaps);
	      if (cut_ran) fputs(rc.probe_fields().c_str(), tf);
	      fprintf(tf, " | cutoff %.4f fathomed %d pool_out %zu", s->getObjective() - DELTA, dnn_fathomed ? 1 : 0, dnn_pool_out.size());
	      if (dnn_trace_hist && cut_ran && !cr_trace.hist.empty()) {
	        // the phase's running best at each check, for replaying stop rules offline
	        fprintf(tf, " | hist");
	        for (const auto &h : cr_trace.hist) fprintf(tf, " %d:%.4f", h.first, h.second);
	      }
	      if (!first_hist.empty()) {
	        // the first solve's value at each check: how far a warm child has climbed back when it stops
	        fprintf(tf, " | fhist");
	        for (const auto &h : first_hist) fprintf(tf, " %d:%.4f", h.first, h.second);
	      }
	      // Include any packet proof in this node's one DNN trace record.
	      if (db->v.i("dnn.packet_geo")) geo_trace = tf;
	      else { fputc('\n', tf); fclose(tf); }
	    }
	  }
	  if (save && !dnn_fathomed && save->m == m && dnn_warm) dnn_keep = save;
	  else delete save;
	}
      }
#endif
      node.set_warm(NULL);    // done with the parent's X and DNN state
    
      // ************** fathom / branch **************

      kids = 0;
      importance = 1.0;  // no sampling weight if the node closes or screening removes every child
      char fate;   // for the node trace

      /*
      */
      if (node.bound <= s->getObjective() - DELTA && !dnn_fathomed) {
	
	// kids = the number of child nodes formed,
	// kid[0]..kid[kids-1] hold the child nodes.
	
	const double branch_inc = s->getObjective();
	qpbp->inc = branch_inc;
	qpbp->cutoff_slack = 0;   // the children's bounds are scores here, not fathom tests
	qpbp->maxier = param->maxier_br;
	qpbp->maxier_nofathom = param->maxier_br;
	qpbp->step = param->param_step;
	qpbp->save_best = true;
	set_branch_parameters(bp, param);
#ifdef HAVE_DNN
	// DNN strong branching (sb.*) chooses the line in place of the level's rule where it applies
	std::map<std::pair<int, int>, SBChild> sb_line;   // sb.reuse: the chosen line's children as bounded there
	bool sb_chose = false;
	if (param->sb && dnn_keep)
	  sb_chose = dnn_strong_branch(q, node, n, m, U, bound + qpbp->lapU, s->getObjective(),
				       std::isnan(cut_lb) ? dnn_lb : cut_lb, *(DNNWarm *)dnn_keep, sb_xbar, sb_ycov_r, sb_ycov_c,
				       dnn_pool_out, bp, stats, &sb_line, *param->sb, *param->dnn);
	const bool sb_row = bp->choose_row;
	const int sb_index = bp->fixed_index_in_assign;
#endif
	// every bound but GLB leaves its Frank-Wolfe point in X; the
	// children start from it (copied first: branch() may use X)
	WarmStart *warm = (param->which_bound != GLB_BND)
	  ? new_warm_start(node.p, n, X) : NULL;
#ifdef HAVE_DNN
	if (warm && dnn_keep) {
	  warm->dnn = dnn_keep;
	  warm->dnn_free = free_dnn_warm;
	  dnn_keep = NULL;
	}
	// the DNN extension below the anchor, the deepest depth at which a block
	// lists DNN: k levels from a miss at that depth, one fewer per level below it
	if (warm && dnn_ran && !dnn_fathomed) {
	  static const int anchor = params_dnn_anchor();
	  warm->dnn_ext = node.depth < anchor ? 0 : (node.depth == anchor ? dnn_ext : dnn_ext_in - 1);
	}
	if (warm && !dnn_pool_out.empty()) warm->dnn_pool.swap(dnn_pool_out);
#endif
#ifdef HAVE_DNN
	branch_set_dnn_marginals(dnn_xbar.empty() ? NULL : dnn_xbar.data(), m);
	branch_set_dnn_ycov(dnn_ycov_r.empty() ? NULL : dnn_ycov_r.data(), dnn_ycov_c.empty() ? NULL : dnn_ycov_c.data(), m);
#endif
	branch(q, node, X, U, kid, kids, bound + qpbp->lapU,
	       qpbp, bp, loc_in_row, loc_kept);
	fate = 'B';
#ifdef HAVE_DNN
	branch_set_dnn_marginals(NULL, 0);
	branch_set_dnn_ycov(NULL, NULL, 0);
	if (sb_chose && !sb_line.empty()) {
	  // sb.reuse: strong branching bounded these children already. One it fathomed (a certified bound
	  // at the cutoff, which the incumbent can only lower) is not created, and counts with the children
	  // eliminated at branching; the others start from the bound they reached there, a certified lower
	  // bound like the one they inherit. Only on the line strong branching chose, as branch() took it.
	  bool row;
	  int line;
	  branch_last_line(row, line);
	  if (row == sb_row && line == sb_index) {
	    int w = 0;
	    for (i = 0; i < kids; i++) {
	      const int r = row ? line : (int)kid[i].pinv[line], c = row ? (int)kid[i].p[line] : line;
	      std::map<std::pair<int, int>, SBChild>::const_iterator it = sb_line.find(std::make_pair(r, c));
	      if (it != sb_line.end() && it->second.fathomed) continue;
	      if (it != sb_line.end() && it->second.lb > kid[i].bound) kid[i].bound = it->second.lb;
	      if (w != i) kid[w] = kid[i];
	      w++;
	    }
	    loc_kept -= kids - w;
	    kids = w;
	  }
	}
	rc.screen(node, kid, kids, loc_kept, m, rc_child_visits, rc_child_witness, q, s);
	if (db && kids >= 3 && std::isfinite(cut_lb) && db->v.i("dnn.packet_geo")) {
	  DNNParams gp;
	  dnn_solver_params(*db, gp);
	  geo_screen(q->A, *qr, node, warm, kid, kids, loc_kept, s->getObjective() - DELTA, gp, geo_trace);
	}
	if (rc.child_updated && !had_guide_target && !guide.perms.empty() && s->getObjective() <= guide.obj + 1e-9)
	  guide_return = true;
#endif
	for (i = 0; i < kids; i++)
	  kid[i].set_warm(warm);
	warm_start_release(warm);

	if (dive) {
	  stats->l_level[node.depth] += qs_int(factor*(loc_in_row));
	  stats->e_level[node.depth] += 
	    qs_int(factor*(loc_in_row - loc_kept));
	  
	  if(kids > 0) {
	    // Sampling probability of each child. Default: the QPB score of its
	    // predicted bound. QAP_EST_XBAR=a: when the node has DNN marginals
	    // (rules 8 and 9), child (i,j) gets (1-mix) x_ij^a / sum + mix/kids
	    // (QAP_EST_XBAR_MIX, default 0.1; the uniform part keeps every
	    // child's probability positive, so the estimate stays unbiased).
	    static const double est_xbar_pow =
	      setting_d("est.xbar");
	    static const double est_xbar_mix =
	      setting_d("est.xbar_mix");
	    std::vector<double> prob(kids, 0.0);
	    bool by_xbar = false;
	    // QAP_EST_CHILD_QPB=1: score each child by its own QPB bound, not by
	    // its predicted bound (the parent's bound plus U_ij, which underrates
	    // how far apart siblings are): (1-mix) g^q / sum + mix/kids, mix =
	    // est.xbar_mix, so every child keeps a positive probability and the
	    // estimate stays unbiased. Only the probabilities change: the children
	    // are searched as they are (their predicted bounds untouched), and the
	    // clock of these bounds is the estimator's, not the tree's.
	    static const long est_child_qpb = setting_i("QAP_EST_CHILD_QPB");
#ifdef HAVE_DNN
	    if (est_xbar_pow > 0.0 && (int)dnn_xbar.size() == m * m) {
	      // local index of a free row/column = its rank among the free ones
	      std::vector<int> lrow(n, -1), lcol(n, -1);
	      for (int r = 0, k = 0; r < n; r++) if (node.p[r] <= NONE) lrow[r] = k++;
	      for (int c = 0, k = 0; c < n; c++) if (node.pinv[c] <= NONE) lcol[c] = k++;
	      double wsum = 0.0;
	      for (int k = 0; k < kids; k++) {
		double x = 0.0;
		for (int r = 0; r < n; r++)   // the pair this child fixes
		  if (node.p[r] <= NONE && kid[k].p[r] > NONE) {
		    x = dnn_xbar[lrow[r] * m + lcol[kid[k].p[r]]];
		    break;
		  }
		prob[k] = pow(std::max(x, 0.0), est_xbar_pow);
		wsum += prob[k];
	      }
	      if (wsum > 0.0) {
		by_xbar = true;
		for (int k = 0; k < kids; k++)
		  prob[k] = (1.0 - est_xbar_mix) * prob[k] / wsum + est_xbar_mix / kids;
	      }
	    }
#endif
	    if (!by_xbar && est_child_qpb && kids > 1) {
	      const double c0 = clock();
	      double wsum = 0.0;
	      for (int k = 0; k < kids; k++) {
		const double b = node_qpb_bound(q, kid[k], param);
		// a bound at or above the incumbent: the mix share alone (the gap
		// is negative there, and an even q would make it a large score)
		prob[k] = b < s->getObjective() ? score(s->getObjective(), stats->root_bound, b, params->score_exponent) : 0.0;
		if (!(prob[k] > 0.0)) prob[k] = 0.0;
		wsum += prob[k];
	      }
	      for (int k = 0; k < kids; k++)
		prob[k] = wsum > 0.0 ? (1.0 - est_xbar_mix) * prob[k] / wsum + est_xbar_mix / kids : 1.0 / kids;
	      by_xbar = true;   // the probabilities are set
	      const double dc = clock() - c0;
	      stats->start_time += dc;
	      stats->ier_start_time += dc;
	    }
	    if (!by_xbar) {
	      for(sum_of_scores=0.0,i=0;i<kids;i++) {
		// Score against the incumbent used to generate the predictions.
		// A child witness may have since closed every predicted gap.
		prob[i] = score(branch_inc,stats->root_bound,
				kid[i].predicted_bound,
				params->score_exponent);
		sum_of_scores += prob[i];
	      }
	      for(i=0;i<kids;i++) prob[i] /= sum_of_scores;
	    }
	    val = drand();

	    sum_so_far = 0.0; i=0;
	    do {
	      sum_so_far += prob[i];
	      if(sum_so_far >= val) break;
	      i++;
	    } while(i<kids-1);

	    importance = prob[i];

	    push(stack,kid[i],stats);
	  }
	}
	else {
	  stats->l_level[node.depth] += loc_in_row;
	  stats->e_level[node.depth] += loc_in_row - loc_kept;

	  int guide_idx = -1;
	  if (!guide.perms.empty() && s->getObjective() > guide.obj + 1e-9) {
	    for (i = 0; i < kids; i++) {
	      if (guide_matches(kid[i], guide, n)) { guide_idx = i; break; }
	    }
	  }
	  for (i = 0; i < kids; i++) {
	    if (i != guide_idx) push(stack, kid[i], stats);
	  }
	  if (guide_idx >= 0) push(stack, kid[guide_idx], stats);
	}
	for (i = 0; i < kids; i++)
	  kid[i].set_warm(NULL);    // the stack holds the references now
      }
      else {
	fate = dnn_fate ? dnn_fate : 'Q';
	if(dive)
	  stats->anotherFathom(node.depth,factor);
	else
	  stats->anotherFathom(node.depth);
      }
      if (trace) {
	bool row;
	int line;
	branch_last_line(row, line);
	node_trace(trace, node, fate, bound, dnn_lb, cut_lb, s->getObjective() - DELTA,
		   stats->ier_start_time, strat, row, line, kids);
      }
#ifdef HAVE_DNN
      if (geo_trace) { fputc('\n', geo_trace); fclose(geo_trace); }
      rc.trace(node, m);
      if (dnn_keep) free_dnn_warm(dnn_keep);   // not handed to children
#endif
      
      if (dive) {
	stats->stopIteration(node.depth,strat,qpbp->fw_iter,factor);
	/*
	  std::cout << "factor: " << factor 
	  << "\tnew_factor: " << factor/importance
	  << "\tkids: " << kids
	  << "\timp: " << importance
	  << std::endl;
	*/
	
	factor = factor / importance;
      }
      else {
	stats->stopIteration(node.depth,strat,qpbp->fw_iter);
      }
    }

  // *************** shutdown *************************
  /*
  printf("init up fw lap dir [%.4f %.4f %.4f %.4f %.4f]\n",
	 s_init.elapsed(),s_update.elapsed(),
	 s_fw.elapsed()-(s_lap.elapsed()+s_dir.elapsed()),
	 s_lap.elapsed(),s_dir.elapsed());
  */

  if (dive) {
    params->est_factor = factor;
  }

  list_clean_up(stack, s->getObjective(), stats, trace);

  if (stack == NULL) {
    stack = too_deep;
    stats->stack_size = list_length(stack);
  }

  M_FREE(X);  M_FREE(U);
  delete [] p;
  delete qr;
  delete qpbp;
  delete bp;

  stats->stop();  
}

/*
============================================================
 remove all nodes whose bound is >= val.
============================================================
 */
void list_clean_up(Node *&todo, double val, QAPStatistics *stats, const char *trace)
{
  // A stopped worker returns only the surviving stack. Account for these
  // discards before driver.C writes the final state, just as at a normal
  // pop. The worker uses node + sum(pop_f_level) to trim the trace.
  Node **link = &todo;
  while (*link) {
    const QAPAssignment &node = (*link)->data;
    if (node.bound >= val) {
      stats->anotherDiscard(node.depth);
      if (trace) node_trace(trace, node, 'P', NAN, NAN, NAN, val - DELTA, clock());
      list_head_remove(*link);
      stats->stack_size--;
    } else {
      link = &(*link)->link;
    }
  }
}

/*
============================================================
  stack_setup(stack,id,n);

  Initializes the stack.  Normally, we initialize the stack
  to a single problem, in which all possible assignments
  are permitted.

============================================================
 */
void stack_setup(Node *&stack,QAPStatistics *stats,int &id,int n)
{
  QAPAssignment a(n);

  list_head_insert(stack,a);
  stats->stack_size = 1;
}

/*
============================================================
  pop(stack,node,stats);

  Remove the first item in the stack and store it in the
  given QAPAssignment.
============================================================
 */
void pop(Node *&stack,QAPAssignment &a, QAPStatistics *stats)
{
  if(stack!=NULL)
    {
      a = stack->data;
      list_head_remove(stack);
      stats->stack_size--;
    }
  else
    stats->stack_size=0;
}

/*
============================================================
  push(stack,node,stats);

============================================================
 */
void push(Node *&stack,const QAPAssignment &node, QAPStatistics *stats)
{
  list_head_insert(stack,node);
  stats->stack_size++;
}
