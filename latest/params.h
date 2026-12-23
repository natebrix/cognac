/*
============================================================

 Params files, version 2 (Dec 6, 2026; docs/params_v2_design.md).

 A params file is a list of sections, `[type NAME]`, with `key = value`
 lines and # comments:

   [settings]      run-wide keys, and the default of every per-node key
   [block NAME]    when, branch, bounds, strong: the search, in file order
   [branch NAME]   rule, lookahead_fw, candidates and the branch.* keys
   [sb NAME]       DNN strong branching's sb.* keys
   [qpb NAME]      qpb.kind, qpb.fw, qpb.fw_giveup, qpb.param_step
   [dnn NAME]      the per-node dnn.* and cut.* keys that differ from [settings]

 `dnn` with no section is a built-in name: the DNN bound with [settings]'
 values. A node takes the first block whose `when` it meets
 (`depth A`, `depth A:B`, `depth A:`, then optionally `, gap > G` and/or
 `, gap <= H`, the relative gap it inherited, as version 1's levels: the
 root's is 1, and before an incumbent it is above every G); one block has
 no `when`, the last. `bounds = QPBNAME[, DNNNAME]`: QPB, then the DNN
 bound where the block lists one, gated by dnn.maxgap (the node's own QPB
 gap). `strong = SBNAME`: DNN strong branching, which needs the block's DNN
 and dnn.warm = 1. A child of a DNN miss at the deepest depth at which a
 block lists DNN (the anchor) keeps the bound for dnn.ext more levels, with
 [settings]' DNN values.

 The reader checks what it can: unknown keys and sections, a key in the
 wrong scope (settings.h), references, a block no node can reach, the
 values each rule and bound kind reads (no more, no fewer). A version-1
 file (positional levels) is refused with a message that names the tag
 params-v1 and tools/params_v1_to_v2.py, which translates one.

============================================================
*/
#ifndef PARAMS_H
#define PARAMS_H

#include <string>
#include <vector>
#include <iosfwd>
#include "util.h"
#include "settings.h"

// A DNN bound's values: [settings]' per-node dnn.* and cut.* keys with a
// [dnn] section's over them (bnb.C reads them with v.d("dnn.gamma") etc.).
struct DNNBlock {
  std::string name;     // the [dnn] section, or "dnn": [settings]' values
  SettingValues v;
};

// DNN strong branching's values: [settings]' sb.* keys with an [sb] section's.
struct SBBlock {
  std::string name;
  int k, all, iters, early, reuse;
  int shortlist;                    // sb.shortlist: 0 xbar, 1 udb, 2 ycov, 3 hybrid
  int screen_iters, screen_keep;    // sb.screen I:K (0: one stage)
  double power;                     // sb.power
  double gap;                       // sb.gap (0: every node)
  bool exp_auto;                    // sb.exp: auto[:eps], with eps exp_val
  double exp_val;                   // sb.exp: !exp_auto: L (0: the power)
};

// Read the version-2 params file `path`: its [settings] into the registry
// (settings.h; a flag's value stays), its blocks resolved into params[0 ..
// nblock-1] in file order (BNBParameters, util.h). Prints the blocks. Exits
// 2 with the file and line on a format error. With no instance (n = 0),
// --print-settings hashes the geometry files without checking their indices.
void params_read(const char *path, BNBParameters *&params, int &nblock, int n = 0);

// Original indices on cut.side. The cut phase maps these to each node.
struct CutGeometry {
  std::vector<std::vector<int>> regions, clusters;
  int auto_clusters = 0;
};
const CutGeometry &params_cut_geometry();

// The index of the block a node takes: the first whose condition it meets,
// at `depth` with relative gap `gap` (NaN, before an incumbent: above every
// threshold; at depth 0 the gap is 1).
int params_select(const BNBParameters *params, int nblock, int depth, double gap);

// The deepest depth at which a block lists DNN: dnn.ext counts from it.
// -1 when none does, INT_MAX when one does at every depth below some depth.
int params_dnn_anchor();
// [settings]' DNN values, which the nodes of the dnn.ext extension use.
const DNNBlock *params_ext_dnn();

// The blocks as the settings hash covers them (settings_set_blocks): one line
// each, its condition and every value that acts, but no names; then [settings]'
// DNN values when dnn.ext extends the bound below the anchor.
std::string params_canonical();

// The blocks resolved, one line each after a "blocks" line (--print-settings
// and the startup dump; nothing when no file was read).
void params_dump(std::ostream &os);

#endif
