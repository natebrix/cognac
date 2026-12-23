// Params files, version 2: see params.h and docs/params_v2_design.md. tools/params_v1_to_v2.py
// has the same reader in Python (V2Model), the definition of a faithful translation.
#include "params.h"

#include <algorithm>
#include <cctype>
#include <cerrno>
#include <climits>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <vector>

namespace {

struct Entry { std::string key, value; int line; };
struct Section { std::string type, name; int line; std::vector<Entry> kv; };

std::string file_name;

[[noreturn]] void fail(int line, const std::string &msg)
{
  std::cerr << "params: " << file_name;
  if (line > 0) std::cerr << ":" << line;
  std::cerr << ": " << msg << std::endl;
  exit(2);
}

std::string trim(const std::string &s)
{
  const size_t a = s.find_first_not_of(" \t\r\n");
  if (a == std::string::npos) return "";
  const size_t b = s.find_last_not_of(" \t\r\n");
  return s.substr(a, b - a + 1);
}

bool valid_name(const std::string &n)
{
  if (n.empty() || !isalnum((unsigned char)n[0])) return false;
  for (char c : n)
    if (!isalnum((unsigned char)c) && c != '.' && c != '_' && c != '+' && c != '-') return false;
  return true;
}

bool is_word(const std::string &t)
{
  if (t.empty()) return false;
  for (char c : t)
    if (!isalnum((unsigned char)c) && c != '_') return false;
  return true;
}

const char *SECTION_TYPES[] = {"block", "branch", "sb", "qpb", "dnn", NULL};

const char *V1_MESSAGE = "a version-2 params file is a list of sections, and this line is outside one: a version-1 "
                         "file (positional levels)? tools/params_v1_to_v2.py translate FILE translates one, and the "
                         "solver at git tag params-v1 reads it (docs/params_v2_design.md)";

std::vector<Section> parse(const char *path)
{
  std::string text;
  const std::string hash = settings_hash_file(path, text);
  if (hash.empty()) {
    std::cerr << "error: cannot open parameters file [" << path << "]" << std::endl;
    exit(1);
  }
  settings_set("par.hash", hash, SRC_PAR);
  std::istringstream f(text);
  std::vector<Section> out;
  std::set<std::string> names;
  bool settings_seen = false;
  std::string raw;
  int n = 0;
  while (std::getline(f, raw)) {
    n++;
    const std::string t = trim(raw);
    if (t.empty() || t[0] == '#') continue;
    if (t[0] == '[') {
      std::istringstream in(t.back() == ']' ? t.substr(1, t.size() - 2) : std::string());
      std::string type, name, more;
      in >> type >> name >> more;
      if (t.back() != ']' || !is_word(type) || !more.empty())
        fail(n, "a section header is [type NAME] or [settings], not " + t);
      if (type == "settings") {
        if (!name.empty()) fail(n, "[settings] has no name");
        if (settings_seen) fail(n, "a second [settings]");
        settings_seen = true;
      } else {
        bool known = false;
        for (const char **p = SECTION_TYPES; *p; p++) known = known || type == *p;
        if (!known) fail(n, "unknown section type " + type + " (settings, block, branch, sb, qpb, dnn)");
        if (!valid_name(name)) fail(n, "[" + type + " NAME] needs a name of letters, digits and . _ + -");
        if (names.count(name) || name == "dnn") fail(n, "the name " + name + " is taken");
        names.insert(name);
      }
      out.push_back({type, name, n, {}});
      continue;
    }
    if (out.empty()) fail(n, V1_MESSAGE);
    const size_t eq = t.find('=');
    if (eq == std::string::npos) fail(n, "expected key = value, got `" + t + "`");
    const std::string key = trim(t.substr(0, eq));
    std::string value = trim(t.substr(eq + 1));
    const size_t hash = value.find(" #");   // a trailing comment
    if (hash != std::string::npos) value = trim(value.substr(0, hash));
    for (const Entry &e : out.back().kv)
      if (e.key == key) fail(n, key + " is set twice in this section");
    out.back().kv.push_back({key, value, n});
  }
  return out;
}

bool parse_long(const std::string &v, long &out)
{
  if (v.empty()) return false;
  errno = 0;
  char *end = NULL;
  out = strtol(v.c_str(), &end, 10);
  return !*end && !errno;
}

// `depth A`, `depth A:B` or `depth A:`, then optionally `, gap > G` and/or `, gap <= H`
void parse_when(const std::string &text, int line, BNBParameters &b)
{
  std::vector<std::string> parts;
  for (size_t pos = 0;;) {
    const size_t c = text.find(',', pos);
    parts.push_back(trim(text.substr(pos, c == std::string::npos ? std::string::npos : c - pos)));
    if (c == std::string::npos) break;
    pos = c + 1;
  }
  const std::string bad = "when needs depth A, depth A:B or depth A: first, not `" + text + "`";
  const std::string &d = parts[0];
  if (d.compare(0, 5, "depth") != 0 || d.size() < 7 || !isspace((unsigned char)d[5])) fail(line, bad);
  const char *p = d.c_str() + 5;
  while (isspace((unsigned char)*p)) p++;
  if (!isdigit((unsigned char)*p)) fail(line, bad);
  char *end;
  const long a = strtol(p, &end, 10);
  p = end;
  while (isspace((unsigned char)*p)) p++;
  long z = a;
  if (*p == ':') {
    p++;
    while (isspace((unsigned char)*p)) p++;
    if (!*p) z = INT_MAX;
    else {
      if (!isdigit((unsigned char)*p)) fail(line, bad);
      z = strtol(p, &end, 10);
      p = end;
    }
  }
  if (*p || a > INT_MAX / 2 || (z != INT_MAX && z > INT_MAX / 2)) fail(line, bad);
  if (z < a) fail(line, "when: depth " + std::to_string(a) + ":" + std::to_string(z) + " is empty");
  double lo = -HUGE_VAL, hi = HUGE_VAL;
  for (size_t k = 1; k < parts.size(); k++) {
    const std::string &g = parts[k];
    const std::string badg = "when: expected gap > G or gap <= H, not `" + g + "`";
    if (g.compare(0, 3, "gap") != 0) fail(line, badg);
    const char *q = g.c_str() + 3;
    while (isspace((unsigned char)*q)) q++;
    bool gt;
    if (q[0] == '>') { gt = true;  q++; }
    else if (q[0] == '<' && q[1] == '=') { gt = false;  q += 2; }
    else fail(line, badg);
    while (isspace((unsigned char)*q)) q++;
    errno = 0;
    const double v = strtod(q, &end);
    if (end == q || *end || errno || !std::isfinite(v)) fail(line, badg);
    if (gt) {
      if (lo != -HUGE_VAL) fail(line, "when: gap > is given twice");
      lo = v;
    } else {
      if (hi != HUGE_VAL) fail(line, "when: gap <= is given twice");
      hi = v;
    }
  }
  if (!(lo < hi)) fail(line, "when: no gap is above " + std::to_string(lo) + " and at most " + std::to_string(hi));
  b.catch_all = false;
  b.dmin = (int)a;
  b.dmax = (int)z;
  b.gap_gt = lo;
  b.gap_le = hi;
}

// the shortest text that reads back as x: canonical, so that 0.2 hashes and prints as 0.2
std::string num(double x)
{
  char b[40];
  for (int p = 1; p <= 17; p++) {
    snprintf(b, sizeof b, "%.*g", p, x);
    if (strtod(b, NULL) == x) break;
  }
  return b;
}

std::string canon_value(const Setting &s)
{
  return s.type == 'i' ? std::to_string(s.i) : s.type == 'd' ? num(s.d) : s.text;
}

const char *KIND_NAMES[] = {"qp", "qp-param", "qp-glb", NULL, "glb", "pb"};
bool fw_kind(int k) { return k == QP_BND || k == QP_BND_PARAM || k == QP_GLB_BND; }
bool step_kind(int k) { return k == QP_BND_PARAM || k == QP_GLB_BND; }
bool la_rule(int r) { return r == 3 || r == 4 || (r >= 7 && r <= 12); }

// the resolved file, for params_select's callers, the dump and the hash
struct Resolved {
  bool read = false;
  std::vector<BNBParameters> blocks;
  std::vector<std::string> branch_name, qpb_name;
  std::vector<SettingValues> branch_values;
  SettingValues base;               // the registry after [settings]
  DNNBlock ext;                     // [settings]' DNN values
  std::map<std::string, DNNBlock> dnn;
  std::map<std::string, SBBlock> sb;
  int anchor = -1;
};
Resolved R;

// the keys of `scope` in `v`, all of them or those that differ from [settings]
std::string values_text(const SettingValues &v, SettingScope scope, bool diff_only, const char *sep)
{
  std::vector<std::pair<std::string, std::string>> kv;   // by key, so that the text does not depend on the table's order
  bool swap_on = false;   // cut.swap > 0: cut.swap_eff has no effect without it
  for (const Setting &s : v.v) swap_on = swap_on || (s.key && !strcmp(s.key, "cut.swap") && s.i > 0);
  for (size_t k = 0; k < v.v.size(); k++) {
    const Setting &s = v.v[k];
    if (!s.key || settings_scope(s) != scope) continue;
    const std::string val = canon_value(s);
    // Keep existing checkpoints compatible when geographic screening is off.
    if (!diff_only && !strcmp(s.key, "dnn.packet_geo") && !s.i) continue;
    if (!diff_only && (!strcmp(s.key, "cut.pent") || !strcmp(s.key, "dnn.cheb_adapt") ||
                       !strcmp(s.key, "cut.warm_basis")) && !s.i) continue;
    if (!diff_only && !strcmp(s.key, "cut.cc") && val.empty()) continue;
    // The same for the count rows and the interchange rows (Dec 20, 2026): off, they are not hashed.
    if (!diff_only && !strcmp(s.key, "cut.hyper") && val.empty()) continue;
    if (!diff_only && !swap_on && (!strcmp(s.key, "cut.swap") || !strcmp(s.key, "cut.swap_eff"))) continue;
    if (diff_only && val == canon_value(R.base.v[k])) continue;
    kv.push_back({s.key, val.empty() ? "\"\"" : val});
  }
  std::sort(kv.begin(), kv.end());
  std::string out;
  for (const auto &x : kv) out += (out.empty() ? "" : sep) + x.first + "=" + x.second;
  return out;
}

SBBlock make_sb(const std::string &name, const SettingValues &v, int line)
{
  SBBlock b{};
  b.name = name;
  b.k = (int)v.i("sb.k");
  b.all = (int)v.i("sb.all");
  b.iters = (int)v.i("sb.iters");
  b.early = (int)v.i("sb.early");
  b.reuse = (int)v.i("sb.reuse");
  b.power = v.d("sb.power");
  b.gap = v.d("sb.gap");
  const std::string where = "[sb " + name + "] ";
  const char *sl = v.s("sb.shortlist");
  if (strcmp(sl, "xbar") == 0) b.shortlist = 0;
  else if (strcmp(sl, "udb") == 0) b.shortlist = 1;
  else if (strcmp(sl, "ycov") == 0) b.shortlist = 2;
  else if (strcmp(sl, "hybrid") == 0) b.shortlist = 3;
  else fail(line, where + "sb.shortlist needs xbar, udb, ycov or hybrid, not " + sl);
  b.screen_iters = b.screen_keep = 0;
  if (const char *scr = v.s("sb.screen"); *scr) {
    int si = 0, sk = 0;
    char tail;
    if (sscanf(scr, "%d:%d%c", &si, &sk, &tail) != 2 || si < 1 || si >= b.iters || sk < 1)
      fail(line, where + "sb.screen needs I:K with 1 <= I < sb.iters (" + std::to_string(b.iters) +
                 ") and K >= 1, not " + scr);
    b.screen_iters = si;
    b.screen_keep = sk;
  }
  // sb.exp: L >= 0 (0: the power), auto (eps 0.10), or auto:eps (0 < eps <= 10)
  b.exp_auto = false;
  b.exp_val = 0;
  if (const char *e = v.s("sb.exp"); *e) {
    char tail;
    double x = 0;
    const std::string bad = where + "sb.exp needs L >= 0, auto or auto:eps (0 < eps <= 10), not " + e;
    if (strcmp(e, "auto") == 0) { b.exp_auto = true;  b.exp_val = 0.10; }
    else if (strncmp(e, "auto:", 5) == 0) {
      if (sscanf(e + 5, "%lf%c", &x, &tail) != 1 || !(x > 0 && x <= 10)) fail(line, bad);
      b.exp_auto = true;
      b.exp_val = x;
    } else {
      if (sscanf(e, "%lf%c", &x, &tail) != 1 || !(x >= 0)) fail(line, bad);
      b.exp_val = x;
    }
  }
  return b;
}

std::string sb_text(const SBBlock &b)
{
  std::ostringstream o;
  static const char *SL[] = {"xbar", "udb", "ycov", "hybrid"};
  o << "k=" << b.k << " all=" << b.all << " iters=" << b.iters << " early=" << b.early << " reuse=" << b.reuse
    << " shortlist=" << SL[b.shortlist] << " screen=" << b.screen_iters << ":" << b.screen_keep << " power=" << num(b.power)
    << " gap=" << num(b.gap) << " exp=" << (b.exp_auto ? "auto:" + num(b.exp_val) : num(b.exp_val));
  return o.str();
}

// a block every node of which earlier blocks take is an error: the cells of the depth x gap
// plane that the conditions' ends cut out, taken in file order
void check_reachable(const std::vector<BNBParameters> &bl, const std::vector<int> &lines)
{
  std::set<long> ds = {0};
  std::set<double> gs;
  for (const BNBParameters &b : bl) {
    if (b.catch_all) continue;
    ds.insert(b.dmin);
    if (b.dmax != INT_MAX) ds.insert((long)b.dmax + 1);
    if (std::isfinite(b.gap_gt)) gs.insert(b.gap_gt);
    if (std::isfinite(b.gap_le)) gs.insert(b.gap_le);
  }
  const std::vector<long> D(ds.begin(), ds.end());
  const std::vector<double> G(gs.begin(), gs.end());
  std::set<std::pair<size_t, size_t>> taken;
  for (size_t k = 0; k < bl.size(); k++) {
    const BNBParameters &b = bl[k];
    bool fresh = false;
    for (size_t i = 0; i < D.size(); i++) {
      const long da = D[i], db = i + 1 < D.size() ? D[i + 1] - 1 : (long)INT_MAX;
      for (size_t j = 0; j <= G.size(); j++) {
        const double ga = j == 0 ? -HUGE_VAL : G[j - 1], gb = j < G.size() ? G[j] : HUGE_VAL;
        if (!b.catch_all && !(b.dmin <= da && db <= b.dmax && b.gap_gt <= ga && gb <= b.gap_le)) continue;
        if (taken.insert({i, j}).second) fresh = true;
      }
    }
    if (!fresh) fail(lines[k], "[block " + b.name + "] is unreachable: earlier blocks take every node it describes");
  }
}

std::string when_text(const BNBParameters &b)
{
  if (b.catch_all) return "every other node";
  std::string o = "depth " + std::to_string(b.dmin);
  if (b.dmax == INT_MAX) o += ":";
  else if (b.dmax != b.dmin) o += ":" + std::to_string(b.dmax);
  if (b.gap_gt != -HUGE_VAL) o += ", gap > " + num(b.gap_gt);
  if (b.gap_le != HUGE_VAL) o += ", gap <= " + num(b.gap_le);
  return o;
}

std::string qpb_text(const BNBParameters &b)
{
  std::string o = KIND_NAMES[b.which_bound];
  if (fw_kind(b.which_bound)) o += " fw " + std::to_string(b.maxier_bnd) + " fw_giveup " + std::to_string(b.maxier_nofathom);
  if (step_kind(b.which_bound)) o += " param_step " + std::to_string(b.param_step);
  return o;
}

std::string rule_text(const BNBParameters &b)
{
  std::string o = "rule " + std::to_string(b.rule);
  if (la_rule(b.rule)) {
    o += " candidates " + (b.use_best >= (1 << 30) ? std::string("all") : std::to_string(b.use_best));
    if (fw_kind(b.which_bound)) o += " lookahead_fw " + std::to_string(b.maxier_br);
  }
  return o;
}

// Original indices on cut.side. The cut phase maps these to each node.
struct CutGeometry {
  std::vector<std::vector<int>> regions, clusters;
  int auto_clusters = 0;
};

// Geometry is run-wide. Hash the original bytes (including comments) for
// checkpoint identity and keep the parsed sets for every cut phase.
void read_sets(const char *key, int n, bool disjoint, std::vector<std::vector<int>> &sets)
{
  const char *path = setting_s(key);
  if (!*path) return;
  std::string bytes;
  const std::string hash = settings_hash_file(path, bytes);
  if (hash.empty()) fail(0, std::string(key) + ": cannot read " + path);
  settings_set((std::string(key) + ".hash").c_str(), hash, SRC_PAR);
  if (!n) return;

  std::istringstream input(bytes);
  std::vector<char> seen(n);
  std::string line;
  int lineno = 0;
  while (std::getline(input, line)) {
    lineno++;
    const auto comment = line.find('#');
    if (comment != std::string::npos) line.resize(comment);
    const std::string where = std::string(key) + ": " + path + " line " + std::to_string(lineno) + ": ";
    std::vector<int> group;
    const char *p = line.c_str();
    while (p != line.data() + line.size()) {
      if (std::isspace((unsigned char)*p)) { ++p; continue; }
      char *end;
      const long x = strtol(p, &end, 10);
      if (p == end) fail(0, where + "not an index: " + p);
      if (x < 0 || x >= n) fail(0, where + "index " + std::to_string(x) + " is outside 0.." + std::to_string(n - 1));
      if (disjoint && seen[x]) fail(0, where + "duplicate index " + std::to_string(x) + " (clusters must be disjoint)");
      seen[x] = 1;
      group.push_back((int)x);
      p = end;
    }
    if (!group.empty()) sets.push_back(std::move(group));
  }
  if (disjoint && sets.size() < 2)
    fail(0, std::string("cut.clusters: need at least 2 disjoint clusters in ") + path);
  if (sets.empty()) fail(0, std::string("cut.regions: no regions in ") + path);
}

void read_geometry(int n, CutGeometry &g)
{
  read_sets("cut.regions", n, false, g.regions);
  const char *clusters = setting_s("cut.clusters");
  if (strncmp(clusters, "auto:", 5) == 0) {
    char *end;
    long k = strtol(clusters + 5, &end, 10);
    if (*end || k < 2 || k > INT_MAX || (n > 0 && k > n))
      fail(0, std::string("cut.clusters: expected auto:K with 2 <= K <= n, got '") + clusters + "'");
    g.auto_clusters = (int)k;
  } else {
    read_sets("cut.clusters", n, true, g.clusters);
  }
}

#ifdef HAVE_DNN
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

// Cut settings are stored verbatim for hashing. Parse the entire value, including
// optional fields, so a typo cannot silently select a different stopping rule.
struct CutFields {
  const std::string &where;
  const char *key, *syntax, *text;
  const char *p = text;

  [[noreturn]] void fail() const {
    std::cerr << where << key << ": expected " << syntax << ", got '" << text << "'" << std::endl;
    exit(2);
  }

  bool take(char c) {
    if (*p != c) return false;
    ++p;
    return true;
  }
  void colon() { if (!take(':')) fail(); }
  void end() const { if (*p) fail(); }

  int integer(int lo = 0, int hi = INT_MAX) {
    char *q;
    errno = 0;
    long n = strtol(p, &q, 10);
    if (p == q || errno || n < lo || n > hi) fail();
    p = q;
    return (int)n;
  }

  double number(double lo = 0) {
    char *q;
    errno = 0;
    double x = strtod(p, &q);
    if (p == q || errno || !std::isfinite(x) || x < lo) fail();
    p = q;
    return x;
  }
};

// A block's cut-phase values into the phase's parameters, all but the node's own (the regions, the
// side, the pools). Malformed values stop the run with exit code 2.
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
    CutFields f{where, "cut.giveup", "T:G,T:G,... with T, G >= 0", e};
    do {
      int t = f.integer();
      f.colon();
      cp.giveup.emplace_back(t, f.number());
    } while (f.take(','));
    f.end();
  }
  // cut.handover = N0:A:B[:PHI[:W[:P[:KAPPA]]]] (experiments/bound_lab/tho40_search/stop): the phase
  // stops when finishing at its present rate would cost more than its children would
  if (const char *e = v.s("cut.handover"); *e) {
    CutFields f{where, "cut.handover", "N0:A:B[:PHI[:W[:P[:KAPPA]]]] with nonnegative values, PHI > 0, W >= 10 and P >= 1", e};
    cp.ho_n0 = f.number();
    f.colon();
    cp.ho_a = f.number();
    f.colon();
    cp.ho_b = f.number();
    if (f.take(':')) cp.ho_phi = f.number();
    if (cp.ho_phi == 0) f.fail();
    cp.ho_w = f.take(':') ? f.integer(10) : 200;  // the constructor's zero disables handover
    if (f.take(':')) cp.ho_p = f.number(1);
    if (f.take(':')) cp.ho_kappa = f.number();
    f.end();
  }
  // cut.cp = k:K (roadmap/admm/cpadmm): the phase is one CP-ADMM solve (dnn_cut_cp):
  // the pool inside the ADMM's Y-step, K new triangles separated every k iterations on
  // its own iterate, from the inherited pool (its multipliers) plus cut.k cuts
  // separated on the first solve's Y, warm from its Z (and Y under cut.warmy),
  // stopped by cut.giveup, cut.handover or the stall rule. cut.cp_sweeps = S:P:
  // Dykstra sweeps and passes per iteration (1:1). Regional triangles on either side
  {
    CutFields f{where, "cut.cp", "k:K with k, K > 0", v.s("cut.cp")};
    cp.cp_every = f.integer(1);
    f.colon();
    cp.cp_k = f.integer(1);
    f.end();
  }
  // cut.hyper = K:S[:T]: at each separation also up to K rows on 4 to S members, searched from
  // T starts a region (dnncut.C, separate_hyper)
  if (const char *e = v.s("cut.hyper"); *e) {
    CutFields f{where, "cut.hyper", "K:S[:T] with K >= 0, 4 <= S <= 16 and 1 <= T <= 100000", e};
    cp.hyp_k = f.integer();
    f.colon();
    cp.hyp_max = f.integer(4, 16);
    if (f.take(':')) cp.hyp_starts = f.integer(1, 100000);
    f.end();
  }
  cp.cp_iters = (int)v.i("cut.cp_iters");
  {
    CutFields f{where, "cut.cp_sweeps", "S[:P] with S, P > 0", v.s("cut.cp_sweeps")};
    cp.cp_sweeps = f.integer(1);
    if (f.take(':')) cp.cp_passes = f.integer(1);
    f.end();
  }
  cp.cp_wc_gap = v.d("cut.cp_wc_gap");
  cp.cp_wc_deficit = v.d("cut.cp_wc_deficit");
  if (const char *e = v.s("cut.cp_extrap"); *e) {
    CutFields f{where, "cut.cp_extrap", "E:GAMMA[:GUARD[:MODE]] with E = 0 or E >= 2, GAMMA, GUARD >= 0 and MODE in 1..3", e};
    cp.cp_extrap = f.integer();
    if (cp.cp_extrap == 1) f.fail();  // the checkpoint is half a period earlier
    f.colon();
    cp.cp_extrap_gamma = f.number();
    if (f.take(':')) cp.cp_extrap_guard = f.integer();
    if (f.take(':')) cp.cp_extrap_mode = f.integer(1, 3);
    f.end();
  }
  if (const char *e = v.s("cut.cc"); *e) {
    CutFields f{where, "cut.cc", "K_TRI:K_PENT with non-negative integers", e};
    cp.cc_tri = f.integer();
    f.colon();
    cp.cc_pent = f.integer();
    f.end();
  }
  if (const char *e = setting_s("cut.grid"); *e) {  // run-wide
    CutFields f{"[settings] ", "cut.grid", "R:C with R, C > 0", e};
    cp.grid_rows = f.integer(1);
    f.colon();
    cp.grid_cols = f.integer(1);
    f.end();
  }
  cp.reg_pent = (int)v.i("cut.pent");
  cp.warm_basis = v.i("cut.warm_basis") ? 1 : 0;
}

void prepare_dnn(DNNBlock &db, const CutGeometry &geometry)
{
  dnn_solver_params(db, db.solver);
  dnn_check_params(db.solver);
  DNNCutParams &cp = db.cuts;
  dnn_cut_params(db, cp);
  cp.regions = geometry.regions;
  cp.clusters = geometry.clusters;
  cp.auto_clusters = geometry.auto_clusters;
  cp.side = (int)setting_i("cut.side");
  cp.prefix = cp.grid_rows == 0 && cp.regions.empty();
}
#endif

}  // namespace

// the canonical form the settings hash covers: each block's condition and the values that act
std::string params_canonical()
{
  std::string o;
  for (const BNBParameters &b : R.blocks) {
    o += "block " + (b.catch_all ? std::string("*") : std::to_string(b.dmin) + ":" + std::to_string(b.dmax) + " " +
                                                      num(b.gap_gt) + ":" + num(b.gap_le));
    o += " | " + rule_text(b) + " | " + qpb_text(b) + " | ";
    o += "weighted=" + std::to_string(b.weighted ? 1 : 0) + " weight=" + num(b.weight) + " xbar_lines=" +
         std::to_string(b.xbar_lines) + " la_exp=" + num(b.la_exp);
    o += " | dnn " + (b.dnn ? values_text(b.dnn->v, SCOPE_DNN, false, " ") : std::string("-"));
    o += " | sb " + (b.sb ? sb_text(*b.sb) : std::string("-")) + "\n";
  }
  if (R.anchor >= 0 && R.anchor != INT_MAX) o += "ext " + values_text(R.ext.v, SCOPE_DNN, false, " ") + "\n";
  return o;
}


void params_read(const char *path, BNBParameters *&params, int &nblock, int n)
{
  file_name = path;
  const std::vector<Section> secs = parse(path);
  std::map<std::string, const Section *> by;
  for (const Section &s : secs) {
    if (s.type != "settings") { by[s.name] = &s; continue; }
    for (const Entry &e : s.kv) {
      const std::string why = settings_par_set(e.key, e.value);
      if (!why.empty()) fail(e.line, "[settings] " + why);
    }
  }
  R = Resolved();
  R.read = true;
  R.base = settings_values();
  R.ext.name = "dnn";
  R.ext.v = R.base;

  auto ref = [&](const std::string &name, const char *type, const BNBParameters &blk, int line) -> const Section & {
    auto it = by.find(name);
    if (it == by.end() || it->second->type != type)
      fail(line, "[block " + blk.name + "] names " + type + " " + name + ", which the file does not define");
    return *it->second;
  };
  // a section's keys of `scope` over [settings]' values
  auto own = [&](const Section &s, SettingScope scope, const std::set<std::string> &skip) {
    SettingValues v = R.base;
    for (const Entry &e : s.kv) {
      if (skip.count(e.key)) continue;
      const std::string why = settings_values_set(v, e.key, e.value, scope);
      if (!why.empty()) fail(e.line, "[" + s.type + " " + s.name + "] " + why);
    }
    return v;
  };

  std::set<std::string> used;
  std::vector<int> lines;
  for (const Section &s : secs) {
    if (s.type != "block") continue;
    BNBParameters b;
    b.name = s.name;
    const Entry *when = NULL, *branch = NULL, *bounds = NULL, *strong = NULL;
    for (const Entry &e : s.kv) {
      if (e.key == "when") when = &e;
      else if (e.key == "branch") branch = &e;
      else if (e.key == "bounds") bounds = &e;
      else if (e.key == "strong") strong = &e;
      else fail(e.line, "[block " + s.name + "] unknown key " + e.key + " (when, branch, bounds, strong)");
    }
    if (!branch) fail(s.line, "[block " + s.name + "] needs branch");
    if (!bounds) fail(s.line, "[block " + s.name + "] needs bounds");
    if (when) parse_when(when->value, when->line, b);

    // bounds = QPB[, DNN]
    std::vector<std::string> names;
    for (size_t pos = 0;;) {
      const size_t c = bounds->value.find(',', pos);
      names.push_back(trim(bounds->value.substr(pos, c == std::string::npos ? std::string::npos : c - pos)));
      if (c == std::string::npos) break;
      pos = c + 1;
    }
    bool blank = false;
    for (const std::string &x : names) blank = blank || x.empty();
    if (names.size() > 2 || blank) fail(bounds->line, "[block " + s.name + "] bounds = QPBNAME[, DNNNAME]");
    {
      const Section &q = ref(names[0], "qpb", b, bounds->line);
      used.insert(names[0]);
      R.qpb_name.push_back(names[0]);
      const std::string where = "[qpb " + q.name + "] ";
      const Entry *kind = NULL, *fw = NULL, *fwg = NULL, *step = NULL;
      for (const Entry &e : q.kv) {
        if (e.key == "qpb.kind") kind = &e;
        else if (e.key == "qpb.fw") fw = &e;
        else if (e.key == "qpb.fw_giveup") fwg = &e;
        else if (e.key == "qpb.param_step") step = &e;
        else fail(e.line, where + "unknown key " + e.key + " (qpb.kind, qpb.fw, qpb.fw_giveup, qpb.param_step)");
      }
      int k = -1;
      for (int i = 0; i < 6; i++)
        if (kind && KIND_NAMES[i] && kind->value == KIND_NAMES[i]) k = i;
      if (k < 0) fail(kind ? kind->line : q.line, where + "qpb.kind is one of qp, qp-param, qp-glb, glb, pb");
      b.which_bound = k;
      struct { const Entry *e; const char *key; bool wanted; int lo; int *out; } f[] = {
        {fw, "qpb.fw", fw_kind(k), 0, &b.maxier_bnd},
        {fwg, "qpb.fw_giveup", fw_kind(k), 0, &b.maxier_nofathom},
        {step, "qpb.param_step", step_kind(k), 1, &b.param_step}};
      for (auto &x : f) {
        if (x.wanted) {
          long v;
          if (!x.e) fail(q.line, where + "qpb.kind " + kind->value + " needs " + x.key);
          if (!parse_long(x.e->value, v)) fail(x.e->line, where + x.key + " = " + x.e->value + " is not an integer");
          if (v < x.lo || v > INT_MAX) fail(x.e->line, where + x.key + " = " + x.e->value + " is out of range");
          *x.out = (int)v;
        } else if (x.e)
          fail(x.e->line, where + "qpb.kind " + kind->value + " does not use " + x.key +
                          (k == PB_BND ? " (pb is the first Frank-Wolfe bound from J/n: no budgets)" : ""));
      }
      if (k == PB_BND) b.maxier_bnd = b.maxier_nofathom = 1;   // qpbnd from J/n, one iteration: PB
    }
    if (names.size() == 2) {
      if (names[1] == "dnn") b.dnn = &R.ext;
      else {
        const Section &d = ref(names[1], "dnn", b, bounds->line);
        used.insert(names[1]);
        if (!R.dnn.count(d.name)) {
          DNNBlock &db = R.dnn[d.name];
          db.name = d.name;
          db.v = own(d, SCOPE_DNN, {});
        }
        b.dnn = &R.dnn.at(d.name);
      }
    }

    // branch
    {
      const Section &br = ref(branch->value, "branch", b, branch->line);
      used.insert(br.name);
      R.branch_name.push_back(br.name);
      const std::string where = "[branch " + br.name + "] ";
      const Entry *rule = NULL, *laf = NULL, *cand = NULL;
      for (const Entry &e : br.kv) {
        if (e.key == "rule") rule = &e;
        else if (e.key == "lookahead_fw") laf = &e;
        else if (e.key == "candidates") cand = &e;
      }
      if (!rule) fail(br.line, where + "needs rule");
      long r;
      if (!parse_long(rule->value, r)) fail(rule->line, where + "rule = " + rule->value + " is not an integer");
      if (r < 1 || r > 12 || r == 5) fail(rule->line, where + "rule " + rule->value + " does not exist (1-4, 6-12)");
      b.rule = (int)r;
      const SettingValues v = own(br, SCOPE_BRANCH, {"rule", "lookahead_fw", "candidates"});
      b.weighted = v.i("branch.weighted") > 0;
      b.weight = v.d("branch.weight");
      b.xbar_lines = (int)v.i("branch.xbar_lines");
      b.la_exp = v.d("branch.la_exp");
      R.branch_values.push_back(v);
      struct { const Entry *e; const char *key; bool needed; int *out; } f[] = {
        {laf, "lookahead_fw", fw_kind(b.which_bound), &b.maxier_br},
        {cand, "candidates", true, &b.use_best}};
      for (auto &x : f) {
        if (x.e) {
          if (!la_rule(b.rule)) fail(x.e->line, where + "rule " + std::to_string(b.rule) + " does not read " + x.key);
          long n;
          if (strcmp(x.key, "candidates") == 0 && x.e->value == "all") n = 1 << 30;
          else if (!parse_long(x.e->value, n)) fail(x.e->line, where + x.key + " = " + x.e->value + " is not an integer");
          if (n < 0 || n > INT_MAX) fail(x.e->line, where + x.key + " = " + x.e->value + " is out of range");
          *x.out = (int)n;
        } else if (la_rule(b.rule) && x.needed)
          fail(s.line, "[block " + s.name + "] rule " + std::to_string(b.rule) + " needs " + x.key + " in [branch " +
                       br.name + "]");
      }
      if ((b.rule == BRANCH_SIZE_LOOKAHEAD || b.rule == BRANCH_SIZE_XBAR_LOOKAHEAD) && !(b.la_exp > 0))
        fail(s.line, "[block " + s.name + "] rule " + std::to_string(b.rule) + " needs branch.la_exp (32 in the runs measured)");
    }

    if (strong) {
      if (!b.dnn) fail(strong->line, "[block " + s.name + "] strong branching needs a DNN state: its bounds list no DNN");
      const Section &sb = ref(strong->value, "sb", b, strong->line);
      used.insert(sb.name);
      if (!R.sb.count(sb.name)) {
        R.sb[sb.name] = make_sb(sb.name, own(sb, SCOPE_SB, {}), sb.line);
      }
      b.sb = &R.sb.at(sb.name);
    }
    R.blocks.push_back(b);
    lines.push_back(s.line);
  }
  if (R.blocks.empty()) fail(0, "no [block] sections");
  for (const Section &s : secs)
    if (s.type != "settings" && s.type != "block" && !used.count(s.name))
      fail(s.line, "[" + s.type + " " + s.name + "] is not used by any block");
  int catch_all = 0;
  for (const BNBParameters &b : R.blocks) catch_all += b.catch_all;
  if (catch_all != 1 || !R.blocks.back().catch_all)
    fail(0, "exactly one block has no when, and it is the last");
  bool strong_any = false;
  for (const BNBParameters &b : R.blocks) strong_any = strong_any || b.sb;
  if (strong_any && !setting_i("dnn.warm")) fail(0, "strong branching needs dnn.warm = 1 in [settings]");
  if (!setting_i("dnn.warm") || !setting_i("pool.on")) {
    bool geo = R.ext.v.i("dnn.packet_geo");
    for (const auto &b : R.blocks) geo = geo || (b.dnn && b.dnn->v.i("dnn.packet_geo"));
    if (geo) fail(0, "dnn.packet_geo needs dnn.warm = 1 and pool.on = 1 in [settings]");
  }
  check_reachable(R.blocks, lines);
  for (const BNBParameters &b : R.blocks)
    if (b.dnn) R.anchor = std::max(R.anchor, b.catch_all ? INT_MAX : b.dmax);

  nblock = (int)R.blocks.size();
  params = new BNBParameters[nblock];
  for (int k = 0; k < nblock; k++) params[k] = R.blocks[k];
  settings_set_blocks(params_canonical());
  CutGeometry geometry;
  read_geometry(n, geometry);
#ifdef HAVE_DNN
  if (R.anchor >= 0) {
    prepare_dnn(R.ext, geometry);
    for (auto &entry : R.dnn) prepare_dnn(entry.second, geometry);
  }
#endif
}

int params_select(const BNBParameters *params, int nblock, int depth, double gap)
{
  const double g = depth == 0 ? 1.0 : std::isnan(gap) ? HUGE_VAL : gap;
  for (int i = 0; i < nblock; i++) {
    const BNBParameters &b = params[i];
    if (b.catch_all || (depth >= b.dmin && depth <= b.dmax && g > b.gap_gt && g <= b.gap_le)) return i;
  }
  return nblock - 1;   // (the reader makes the last block the catch-all)
}

int params_dnn_anchor() { return R.anchor; }
const DNNBlock *params_ext_dnn() { return &R.ext; }

void params_dump(std::ostream &os)
{
  if (!R.read) return;
  os << "blocks " << R.blocks.size() << " in this order, the first a node meets is its block; ";
  if (R.anchor < 0) os << "no DNN bound";
  else if (R.anchor == INT_MAX) os << "the DNN bound to every depth";
  else os << "the DNN bound to depth " << R.anchor << ", then dnn.ext " << setting_i("dnn.ext")
          << " more levels under a miss there, with [settings]' DNN values";
  os << '\n';
  for (size_t k = 0; k < R.blocks.size(); k++) {
    const BNBParameters &b = R.blocks[k];
    os << "block " << b.name << " | " << when_text(b) << " | " << rule_text(b) << " (" << R.branch_name[k] << ")";
    {
      const std::string d = values_text(R.branch_values[k], SCOPE_BRANCH, true, " ");
      if (!d.empty()) os << " " << d;
    }
    os << " | bounds " << R.qpb_name[k] << " = " << qpb_text(b);
    if (b.dnn) {
      os << ", " << b.dnn->name;
      const std::string d = b.dnn == &R.ext ? "" : values_text(b.dnn->v, SCOPE_DNN, true, " ");
      if (!d.empty()) os << " (" << d << ")";
    }
    if (b.sb) os << " | strong " << b.sb->name << " = " << sb_text(*b.sb);
    os << '\n';
  }
  os.flush();
}
