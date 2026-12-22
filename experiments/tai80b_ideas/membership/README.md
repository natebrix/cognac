# Branching on cluster membership, with mask nodes that persist (Dec 20, 2026)

**Verdict: useful as a persistent mask and as cheap "membership shaving" at a node; not a
large-factor win as a tree on the instances we can run here, and unproven for tai80b.** On
tai30b every wrong cluster membership is refuted for almost nothing (41 wrong cluster children
in 43 CPU seconds, 20 iterations each on average), and one shaving pass decides all 30
memberships at the root with no branching (124 CPU s, gap 1.86% to 0.14%). But the standard
tree also refutes those children cheaply; its CPU goes to the near-ties *inside* clusters,
which a membership tree does not remove. The complete mask-node proofs cost more CPU than
`bnbdrv`: tai25b 152 against 86 s (208 against 278 nodes), tai30b 1,038 against 538 s.

What tai80b adds is in the combinatorial tables below: there, unlike tai30b, cluster
membership is soft at the scale of the root gap, and positions inside a cluster are invisible
to a 2% gap. Those two facts are why the single-assignment tree explodes, and they say where
a membership tree could gain (about 8 to 10 times fewer unavoidable children per level) and
where it could not (the end game). Four probes on a saved tai80b root would settle it; they
are listed at the end.

Everything here uses the small study's settings (`grouped/small.zip`, `NN.par`): 60 first-solve
iterations, 250 cut-phase iterations per node, warm Y/Z and inherited pool, no RC, no packets,
cutoff = optimum + 0.05 with only the value supplied. CPU seconds were measured on a shared
4-core box under load (other jobs running): compare within a table, not across runs.

## The pieces

- `mnode.C` (+ `mnode.mk`): a bound server. A node is an n x n allowed mask. Lines the mask
  forces are fixed and reduced away as in `bnb.C` (`reduceQAP`, `dnn_warm_child`); the rest goes
  to the DNN bound as `DNNParams::elim`. Each node runs the solver's sequence: first solve with
  the parent's pool frozen (`dnn_pool_bound`), `bnb.C`'s `dnn.retry` rule, then one cut phase
  (`dnn_cut_cp`), warm from the parent's Y, Z and pool. Its root reproduces `bnbdrv`'s root to
  the last digit (tai25b: 284389246.6551, 340393198.8871). `loadstate` reads a parent written
  by `bnbdrv -d 0 -o` (as `grouped/group_probe.C` does; checked on tai25b: the three cluster
  children of facility 21 get the same fates and iteration counts from either root), so the
  same binary can run the tai80b probes.
- `mlib.py`: clusters (locations joined at 10% of the largest distance, the rule of
  `grouped/design.py`; no knowledge of the optimum), the hierarchy below them, all-different
  propagation of a mask (Regin's filter), the server's client.
- `mtree.py`: the branch and bound with mask nodes. `endgame.py`, `gain.py`, `shave.py`: the
  probes below. `landscape.py`, `children80.py`, `within.py`: combinatorics on the best known
  permutations (no bound).

## 1. End game: the bound with every membership decided

tai30b (clusters 10, 16, 4; 92% of the optimum's cost is between clusters). Mask: every
facility anywhere in its cluster of the optimum, 372 of 900 cells, nothing fixed.

| Node | Certified gap to the optimum | Iterations | CPU s |
|---|---:|---:|---:|
| root | 1.861% | 310 | 14 |
| full optimal membership, from the root's state | 0.430% | 310 | 30 |
| same node again from its own state | 0.079% | 620 | 64 |
| | 0.055% | 930 | 102 |
| | 0.043% | 1,240 | 138 |
| the same mask reached along the tree's path (25 warm solves) | 0.025% | | |

Wrong memberships (two facilities exchanged between clusters), bounded from the root's state:

| Exchange | Best permutation found in the mask | Certified bound minus cutoff | Iterations | CPU s |
|---|---:|---:|---:|---:|
| 17, 29 (most root mass) | +13.3% | +51.3M | 10 | 0.5 |
| 14, 17 | +10.2% | +41.3M | 10 | 0.5 |
| 26, 29 | +28.2% | +100.0M | 10 | 0.4 |
| 2, 4 (cheapest found) | +1.06% | +0.37M | 50 | 4.5 |
| 2, 13 | +1.11% | +0.35M | 40 | 2.3 |
| 4, 24 | +1.23% | +0.45M | 40 | 2.8 |
| 13, 24 | +1.61% | +0.36M | 26 | 1.5 |

So on tai30b the gap with memberships decided is 0.03 to 0.08%, about 30 times smaller than
the root's, and every wrong membership we tried fathoms in one short solve. It is not zero: the
within-cluster problem is not solved by the bound (8 within-cluster exchanges of the optimum
cost less than 0.025%, 16 less than 0.05%).

The same probe on the larger instances (`endgame.py --rounds 2 --swaps 2`; tai40b with the
49 `comb` regions of `bound_lab/regions`, since `small.zip` has none for it):

| Instance | Root gap | Mask | Full optimal membership: gap after 310, 620 iterations | Cheapest wrong membership found | Its fate |
|---|---:|---:|---|---|---|
| tai30b | 1.861% | 372 of 900 | 0.430%, 0.079% | +1.06% | fathomed at 50 iterations |
| tai35b | 3.162% | 553 of 1,225 | 0.406%, 0.161% | +0.48% (12, 33) | open at 310 (-518,158), fathomed at 350 (+25,169) |
| | | | | +1.45% (8, 12) | fathomed at 45 iterations |
| tai40b | 4.738% | 418 of 1,600 | 0.182%, 0.115% | +0.067% (17, 21) | open at 310 (-1,776,089) and at 620 (-533,254) |

The pattern holds (gap 20 to 40 times smaller at 620 iterations), and tai35b and tai40b
show the limit: a wrong membership is refuted only when its best permutation exceeds the
optimum by more than the bound's own gap at that node (0.47% on tai35b's exchange after 350
iterations, 0.15% on tai40b's after 620). tai40b's cheapest wrong membership, 0.067% above the
optimum, survives a full-membership node: it has to go to the end game. tai80b has the same
cheapest exchange (0.061%) and 17 below 0.25%.

## 2. Gain per decision

Along each tree's own path on tai30b (the membership tree has one open node per level):

| Decisions | Membership tree: gap of the open node | `bnbdrv`: gap of its open nodes |
|---:|---|---|
| 0 | 1.861% | 1.861% |
| 1 | 0.243% (1 node) | 0.224%, 0.104% (2 nodes) |
| 2 | 0.107% | 0.084% |
| 3 | 0.058% | 0.100% |
| 4 | 0.044% | 0.046% |
| 5 | 0.036% | 0.041% |
| 8 | 0.029% | 0.019%, 0.041% |
| 11 to 25 | 0.025% (no further gain) | |

A cluster decision buys about what a single assignment buys. The cost of a level is very
different at the top: the three cluster children of the first facility cost 22 CPU s, the 30
children of `bnbdrv`'s first row 149 s.

Siblings at the tai30b root, facility 19 (the heaviest), group node against its cells, same caps:

| Cluster | Cells | Group: bound minus cutoff | Weakest cell | Cells fathomed alone | Group CPU s |
|---|---:|---:|---:|---:|---:|
| 0 (home) | 10 | -1,547,316 (gap 0.243%) | -1,433,862 (0.225%) | 5 of 10 (open: 0.057 to 0.225%) | 16.0 |
| 1 | 16 | +322,884, fathomed at 99 iterations | fathomed | 16 of 16 | 5.1 |
| 2 | 4 | +7,182,260, fathomed at 20 | fathomed | 4 of 4 | 0.9 |

All 30 cells cost 159 CPU s and leave 5 open nodes; the 3 groups cost 22 s and leave 1. The
Oct 30 nug30 finding holds here too: a group node is as strong as its weakest cell (0.243%
against 0.225%), no stronger. What differs from nug30 is that whole clusters fathom together.

## 3. Whole trees

| Instance | Tree | Nodes bounded | Branched | DNN iterations | CPU s | Complete |
|---|---|---:|---:|---:|---:|---|
| tai25b | `bnbdrv`, `25.par` | 278 | 24 | 11,526 | 86 | yes |
| tai25b | mask nodes, single cells at once (`flat`, fail-first): the control | 385 | 24 | 13,672 | 76 | yes |
| tai25b | clusters then cells, `wamb` | 208 | 42 | 17,248 | 152 | yes |
| tai25b | membership first (`mfirst`) | 58+ | 19+ | 6,872+ | 210+ | killed in the membership phase |
| tai30b | `bnbdrv`, `30.par` | 849 | 110 | 55,255 | 538 | yes |
| tai30b | membership first, membership phase only | 67 | 25 | 8,887 | 734 | phase complete: one open node, gap 0.025% |
| tai30b | ... its first cell level (poor rule, stopped) | +13 | | +3,224 | +258 | 3 of 13 cells open |
| tai30b | shaving at the root (section 4), then single cells (`flat`, fail-first) | 2,601 | 784 | 284,838 | 1,038 | yes |
| tai30b | ... of which nodes with 13 or more free lines | 583 | | 42,423 | 991 | |
| tai30b | `bnbdrv`, nodes with 13 or more free lines | 668 | 40 | | 531 | |

The control row matters: with single-location children this driver reproduces `bnbdrv`'s tree
shape (24 branched nodes on tai25b), so the differences in the other rows come from the group
nodes, not from the driver.

What the tai30b membership phase looks like: 25 levels, exactly one open child per level, 41
wrong cluster children refuted in 43 CPU s (827 iterations in all, at most 99). The 25 open
nodes cost 674 CPU s, because each is a full 310-iteration solve at m = 30 (a mask does not
shrink the SDP; `bnbdrv`'s nodes shrink with depth), and after ten levels they no longer raise
the bound. The whole of `bnbdrv`'s 538 s: 110 open nodes 201 s, 674 fathomed nodes 326 s.

The last tai30b tree is the complete proof with mask nodes: shave the root, then branch on
single locations inside the mask. It found the optimum and closed, at 1.9 times `bnbdrv`'s CPU.
Its 2,018 nodes below 13 free lines (856 of them enumerated leaves) cost 47 CPU s and are an
artifact of this driver: the 310-iteration bound of a tiny node often ends below its parent's
bound, the gap there is under 0.003%, and the driver enumerates only at four free lines (`bnbdrv`
has QPB and Rule 9 there: 181 nodes, 7 s). Above that the two trees have about the same number
of nodes (583 and 668) and the mask tree spends twice the CPU with fewer iterations, because
its iterations are at large m: the cells of the right cluster, at 29 and 28 free lines, need
150 to 300 iterations each to fathom.

So on these instances the membership tree is a line, not a tree, and it loses on CPU for
three reasons that would all carry over: the path that holds the optimum is twice as long (a
cluster level and a cell level per facility); a mask node costs as much as the root; and the
cells inside the right cluster are near-ties that fathom slowly in either tree, which a
membership-first order meets at the largest m (in the stopped tai30b run, 13 cells of one
facility at the full-membership node: 258 CPU s, 130 to 300 iterations each to fathom by
0.0001 to 0.02%). `bnbdrv` meets the same near-ties lower down, where nodes are cheap.

## 4. Membership shaving: the form that pays

Since wrong memberships are refuted so cheaply and the surviving child gains nothing after a
while, do not branch: at one node, probe "facility j in cluster c" for the alternatives in
increasing order of marginal mass (frozen pool, 40 iterations, no cut phase), remove what is
refuted from a mask that stays with the node, re-solve the node with the mask, repeat
(`shave.py`).

| Instance | Round | Probes | Probe iterations | Probe CPU s | Refuted | Memberships decided | Allowed cells | Gap after re-solve |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| tai30b | root | | | | | 0 of 30 | 900 | 1.861% |
| | 1 | 29 | 692 | 34.8 | 20 | 0 | 802 | 0.302% |
| | 2 | 29 | 463 | 22.5 | 29 | 30 of 30 | 372 | 0.139% |
| tai35b | root | | | | | 0 of 35 | 1,225 | 3.162% |
| | 1 | 36 | 951 | 91.5 | 23 | 0 | 1,163 | 1.847% |
| | 2 | 13 | 494 | 48.1 | 4 | 0 | 1,155 | 1.483% |
| | 3 | 8 | 320 | 32.8 | 0 | 0 | 1,155 | (stopped) |

tai30b: 124 CPU s in all, root included, to a root with every membership decided and a gap of
0.14%. `bnbdrv` has spent 164 s when its depth 1 is done (two open nodes, 0.10% and 0.22%).
tai35b (clusters 18, 2, 15; root gap 3.2%): only the two-location cluster is shaved; nothing
separates the two large clusters at the root, and branching is needed first. Part of the
tai35b gain is the two extra cut phases, not the mask.

This is the group "screen" of `grouped/` and `geo.C` with two changes: it tests alternatives on
every column, not the children of the chosen line, and it keeps what it proves. The second
change is the deferred "persistent group node": the node carries a mask.

## 5. Why tai30b says little about tai80b, and what the data do say

Cost of exchanging two facilities at the best known permutation (`within.py`,
`landscape.py`, `children80.py`; upper bounds from witnesses, no bound involved; G is the root
gap; tai80b with its 7 clusters):

| | tai30b | tai35b | tai40b | tai80b |
|---|---:|---:|---:|---:|
| Root gap G | 1.86% | 3.17% | 4.74% | 2.0% |
| Cheapest exchange across clusters | 1.11% | 0.96% | 0.067% | 0.061% |
| Median across clusters | 22.3% | 13.5% | 9.6% | 2.58% |
| Across-cluster exchanges below G | 4 of 264 | 10 of 336 | 125 of 591 | 926 of 2,607 |
| ... below 0.25% | 0 | 0 | 2 | 17 |
| Median exchange inside a cluster | 0.66% | 0.75% | 0.24% | 0.079% |
| Inside-cluster exchanges below G | 161 of 171 | 240 of 259 | 189 of 189 | 553 of 553 |
| Inside-cluster exchanges below 0.05% | 16 | 12 | 22 | 191 |
| Per facility, locations within G (one exchange) | 12.0 of 30 | 15.3 of 35 | 16.7 of 40 | 38.0 of 80 |
| Per facility, clusters within G | 1.13 of 3 | 1.37 of 3 | 2.35 of 4 | 4.59 of 7 |
| ... within G/4: locations, clusters | 5.3, 1.00 | 8.9, 1.00 | 11.3, 1.40 | 16.4, 1.65 |

(G: the root gap at this study's 60 + 250 iterations for the small instances; 801.96M against
818.4M for tai80b.)

A child that holds a permutation within the node's gap of the cutoff cannot be fathomed at
that node by any bound of that gap. Reading the tai80b column:

- Inside a cluster every exchange is below the root gap, half of them below 0.08%. At a 2%
  (or 0.5%) gap the bound cannot tell the cells of a cluster apart. A single-assignment
  column therefore keeps whole clusters of children: 38 of 80 locations per facility by this
  count (the Dec survey measured 70 of 80 on row 6 by bound, where the count by witness is 21).
  A cluster child stands for all of them: 4.6 of 7. That is the factor a membership tree can
  claim near the top: about 8 per level at G, 10 at G/4.
- Membership itself is soft: every one of the 80 facilities can change cluster for less than
  G (the heaviest for 0.17 G), and 28 disjoint exchanges each cost less than G. On tai30b
  none costs less than G/2. So on tai80b the membership phase is a real tree, 4.6 wide at the
  root by witness, not the line seen on tai30b, and shaving at the root can refute at most
  40% of the alternatives (2.4 of the 6 other clusters per facility are beyond G).
- The end game is hard: 191 inside-cluster exchanges cost less than 0.05%. A membership tree
  postpones all of that to nodes that still have m = 80. The standard tree meets the same
  near-ties at small m.

## 6. Design note for the solver

- **Node.** `QAPAssignment` plus a mask. For hierarchy branching the mask is one dendrogram
  node per free facility (n small integers); everything else (all-different propagation,
  forced lines) is recomputed. State files, the coordinator's work units and the trace need
  that vector; "depth" stops meaning "number fixed".
- **Bound.** `DNNParams::elim` is enough and exact; `dnn_cut_cp` and `dnn_pool_bound` already
  pass it through. Lines the mask forces must be fixed and reduced as today. Keep `dnn.retry`:
  a frozen pool failed outright on a mask child here too (certified -6.5e9 against 6.4e8).
- **Cost.** A mask node costs as much as its parent. The remedy is facial reduction on the
  mask: the lifted variable only needs the allowed cells, and the feasible subspace of a
  block mask has dimension sum (s_c - 1)^2 + 1. For tai80b with every membership decided that
  is 1,034 against 6,242 at the root (tai35b's root is 1,157), so an end-game node would cost
  about what a tai35b node costs. `dnn.C`'s V is a Kronecker product today; a general mask
  needs a sparse basis. This is the one large piece of work, and the membership tree does not
  pay without it.
- **Warm inheritance.** Parent Y, Z and pool as they are; the Y-step zeroes the masked cells.
  Regional triangles stay valid for any mask.
- **Free group bounds.** `child_bounds` gives a certified bound per cell from the node's own
  certificate; the minimum over a group's cells is a certified bound of the group. Rule 9 can
  score group children with it, and groups can be dropped with no solve.
- **Shaving** as a step of a node: after the cut phase, probe alternatives in increasing
  marginal mass with a patience limit, keep the mask, re-solve only if something was removed.
  It generalises `geo_screen` (any column, result kept).
- **Incumbents and RC.** Unchanged in kind: a mask only removes candidates from `rcbound`'s
  enumeration, so RC gets cheaper. An integer objective found inside a mask is a global
  incumbent.
- **Estimator.** Knuth dives work on any tree; child counts change.

## 7. What to run on tai80b first

From a saved root (`bnbdrv -d 0 -o`, with `QAP_DNN_WARM_DIR`), `mnode ... ` then `loadstate`:

1. **End game** (decides whether the idea is alive): the node with all 80 facilities in their
   best-known clusters (1,186 of 6,400 cells), 1,000 cut-phase steps. If the certified gap is
   below about 0.1%, only the classes within one cheap exchange need an end game (1 exchange
   below 0.1%); at 0.25% it is 17 exchanges and their combinations; at 0.5%, 70: dead.
2. **Gain per decision**: the chain of `gain.py`: the heaviest k = 1, 2, 4, 8, 16, 32
   facilities in their best-known clusters, each from the previous state. On tai30b one
   decision closed 87% of the root gap; on tai80b the witness table says to expect much less.
3. **Siblings by bound**: the 7 cluster children of facility 23 (heaviest; 3 of 7 within G by
   witness) and of facility 48 (7 of 7). Compare the survivors with the witness count.
4. **One shaving round at the root**: at most 480 probes of 40 iterations.

Each is a solve at m = 80 (about 8 GB, 0.6 CPU h per 1,000 cut steps): AWS, roughly 15 to 25
CPU hours in all, against 6,300 for the depth-two survey.

## Certified and not

Certified: every bound in sections 1 to 4 (the solver's `lb`), every fathoming and every cell
removed by shaving. The optimum is known to stay inside every mask (asserted at the end of
`shave.py`), and the complete trees found it. Diagnostic only: the marginals used to choose
facilities and to order probes, the "best permutation found in the mask", and all of section
5, which is witnesses at the best known permutations and proves nothing.

Caveats: three small instances with 3 clusters each; one facility-selection rule per variant,
none tuned (the membership-first cell rule `mfirst-wamb` was plainly bad); the tai30b
membership-first proof was stopped after its membership phase; CPU measured under load.
