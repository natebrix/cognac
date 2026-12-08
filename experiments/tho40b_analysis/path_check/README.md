# Does a dive from tho40-b's incumbent recover the best known solution? (Nov 15)

tho40-b was given the best known value + 2 (240,518; tho40's objective values are
even), as the 2000 nug30 solve was given the optimum + 2. Its result means something
only if it finds a solution of 240,516 itself, and it can only if no node on the way
to one is fathomed: a bound above a subtree's optimum anywhere on that path loses the
solution. The cutoff is 240,516.05 (the incumbent less the even-objective tolerance
of 1.95), so a bound 0.05 too high on that path would do it, and the run would show it only
at its end.

`dive.py` follows the path to QAPLIB's `tho40.sln` (`QAPSOLN/`, added Nov 15) one node at
a time with tho40-b's recipe (`infra/phase1/recipes/tho40.par`, `SYM/tho40t.sym`,
`-u 240518`): each node is one `bnbdrv` process run to its own depth, so the solver
bounds it and chooses its line as the run would, and the next node is the child on
that line that agrees with the solution.
- **Warm** (`--warm`): the parent's state file, cut to the path child alone, is resumed
  (`-r`), so each node starts from its parent's shipped DNN state, as a coordinator unit does.
- **Cold**: each node is started by `-F` with the path so far.

On `tho40t.dat` the solution is `tho40.sln` inverted. The symmetry file keeps the grid's
180° turn of it, which puts facility 26 at location 2: tho40-b's depth-1 node `26:2`.

| | cold (`cold.tsv`) | warm, as the run (`warm.tsv`) |
|---|---|---|
| nodes on the path | 38, depths 0 to 37 | 38 |
| every node branched, path child kept | yes | yes |
| the leaf (depth 37, 3 facilities free, enumerated) | 240,516, the solution | 240,516, the solution |
| CPU on this cloud box (Xeon 2.1 GHz) | 634 s | 577 s |

**Two paths.** The root and `26:2` match tho40-b's own nodes: `26:2`'s DNN bound,
226,246.9108, and its line, location 0. At `30:0`, depth 2, the cold node branches on
location 39 and the warm one on location 32. Below that the two dives follow different
paths to the same solution.

**Comparison still to make.** tho40-b had not reached `30:0` by 17:05 UTC Nov 15. When
it does, its bound should be the warm dive's 231,440.5089, and its line location 32. A
second run of `dive.py --warm` reproduced every bound and line.

**The bound along the path** (240,516 less the bound):

| depth | 1 | 2 | 4 | 6 | 8 | 9 | 10 | 11 to 36 |
|---|---|---|---|---|---|---|---|---|
| cold | 14,269 | 10,052 | 7,009 | 3,978 | 2,301 | 1,125 | 57.7 | 0.00 to 0.10 |
| warm | 14,269 | 9,075 | 5,238 | 3,220 | 755 | 525 | 0.89 | 0.00 |

From depth 11 down, the DNN bound on both paths is 240,516.0000 to four places at
almost every node: the subtree's optimum exactly, 0.05 below the cutoff. Such a node
cannot be fathomed until the incumbent is 240,516 itself, after which the cutoff is
240,514.05 and it fathoms at once. That is the extra tree an incumbent of the best known + 2
costs, which the recipe put at about 0.1%. From depth 22 down, branching drops children
whose bounds clear the cutoff (2 of 18 at depth 22, 9 of 10 at depth 30), and the
path child was always kept.

**What this shows and what it doesn't.** The DNN bound is certified, so in exact arithmetic it cannot
exceed a subtree's optimum. This checks the certificate, the fathoming tolerance, the
branching filters and the symmetry restriction on 2 x 37 nodes where an error of 0.05
would have shown, and that the run's settings, given time, reach 240,516. It covers
two paths, not every path to every optimal solution.

```
python3 dive.py OUT --warm      # about 10 min on one core; prints PASS or FAIL, writes OUT/path.tsv
```

For the next instance, run it before the launch: `QAPSOLN/` now has `sko42.sln` and
`wil50.sln` too, and `dive.py` takes the instance, solution, recipe, symmetry file and
grid as options (a grid of r x c locations; a symmetry axis through the root's
location is not handled). It stops at the start if `latest/bnbdrv` is not linked to
OpenBLAS, as the runs' solver is (`pip install scipy-openblas32`, then `make clean &&
make` in `latest/`): the makefile's fallback, the reference LAPACK, took sko49's root
11x as long on Dec 4 and changed the bound's last digits.

## With the next run's settings (Nov 16): PASS, both dives

`infra/phase1/recipes/tho40c.par` (tho40-b's settings with the bound lab's full block: the grid cut phase
at zone 0.06, pools handed to children, the hand-over rule, the phase penalties, `dnn.retry = 1`), on
cognac 52adc4d, from the same incumbent 240,518:

| | cold (`cold_tho40c.tsv`) | warm, as the run (`warm_tho40c.tsv`) |
|---|---|---|
| nodes on the path | 38, depths 0 to 37 | 38 |
| every node branched, path child kept | yes | yes |
| the leaf (depth 37, enumerated) | 240,516, the solution | 240,516, the solution |
| highest bound on the path | 240,516.0000 | 240,516.0000 |
| CPU on this cloud box | 2,798 s | 1,742 s |

**The bound along the warm path** (240,516 less the bound) against tho40-b's settings:

| depth | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| tho40-b | 14,269 | 9,075 | 6,871 | 5,238 | 3,891 | 3,220 | 1,716 | 755 | 525 | 0.89 |
| tho40-c | 7,426 | 5,644 | 4,177 | 3,374 | 2,263 | 1,380 | 1,100 | 327 | 0.00 | 0.00 |

- The root and `26:2` are tho40-b's nodes: the same QPB root, the same plain DNN bound at `26:2`
  (226,246.9108), the cut phase then 233,089.6108, and the same line (location 0). At `30:0` the warm
  node branches on location 32 as before; the cold one on 39, and the two paths part from depth 3.
- From depth 9 (warm) or 10 (cold) the bound is the subtree's optimum to four places, as with tho40-b's
  settings from depth 11: the cuts close the gap two levels sooner, and never pass the optimum.
- The path costs about three times tho40-b's CPU: every node on it runs a cut phase that cannot fathom
  it. Off the path the phases are what fathom nodes.

```
python3 dive.py OUT --warm --params ../infra/phase1/recipes/tho40c.par --resume
```

`--resume` (Nov 16) keeps the nodes OUT already holds, so an interrupted dive goes on where it stopped;
a depth-1 node takes about 11 minutes here with these settings.

## sko42 (Nov 17): PASS

For the laptop's sko42 solve (`infra/laptop/solve.sh sko42`): `experiments/estimates/sko42/sko42.par`
(the Nov 12 setting C: the grid cut phase at zone 0.010), `qaplib/sko42t.dat` (sko42.dat with A and B
swapped: `--transposed`), `SYM/sko42t.sym`, grid 6 x 7, from 15,814 (the best known + 2; sko42's values
are even), warm, on cognac 2a6adef (`warm_sko42.tsv`):

- 40 nodes, depths 0 to 39; every one branched and kept the path child; the leaf, enumerated, is
  15,812, the solution. The highest bound on the path is 15,812.0000, from depth 9 on. 1,767 CPU s here.
- **A symmetry axis through the root's facility.** The root branches on facility 36, whose location in
  the solution is on the grid's middle column, so two images of the solution survive the root's set J1
  and the J2/J3 sets decide below it. `dive.py` stopped there; it now follows the images whose child the
  solver created at each node, read from the node's state file (here only one image's child existed at
  every node). The tho40 dive with tho40-b's settings gives the Nov 15 `warm.tsv` again, node for node
  (bounds, lines, children).

```
python3 dive.py OUT --warm --instance qaplib/sko42t.dat --sln sko42.sln --transposed \
  --params ../experiments/estimates/sko42/sko42.par --sym SYM/sko42t.sym --grid 6x7 --plus 2
```

## wil50 with the estimate's best-guess recipe (Nov 24): PASS

`infra/phase1/recipes/wil50_d2r10_g150xl2.par` (`wil50_d2r10.par` with `cut.cp_wc_gap = 150`,
`cut.cp_extrap = 100:1:30:2` and `branch.xbar_lines = 2`; `wil50-est-261124` runs under it), warm, from
48,818 toward `wil50.sln` (`warm_wil50_d2r10_g150xl2.tsv`): 48 nodes to depth 47, every one branched and kept
the path child, and the leaf enumerated 48,816 (another optimal permutation). The highest bound on the path is
48,816.0000. The lines are `wil50_d2r10`'s down to depth 4 (r21, c0, r31, c40, c49) and others from depth 5,
where the wider shortlist first picks another (c9 for c48). 3,442 CPU s here (`wil50_d2r10`: 3,389). The
recipe file says nothing of this check: a run's states carry the file's hash, so it is not edited while
`wil50-est-261124`'s paused solve may be resumed or sampled.

```
python3 dive.py OUT --warm --instance qaplib/wil50t.dat --sln wil50.sln --transposed \
  --params ../infra/phase1/recipes/wil50_d2r10_g150xl2.par --sym SYM/wil50t.sym --grid 5x10 --plus 2
```

## ste36a, ste36b and ste36c with their first recipes (Nov 26): PASS

`infra/phase1/recipes/ste36{a,b,c}.par`, warm, from the best known + 2 toward each solution
(`warm_ste36a.tsv`, `warm_ste36b.tsv`, `warm_ste36c.tsv`): 34 nodes each to depth 33, every one branched and
kept the path child, and the leaf enumerated the solution's value (9,526; 15,852; 8,239,110). The highest bound
on each path is the optimum itself (within 1e-4), under the cutoff (+ 2.05). The root branches on r10 (GLB's
lookahead) into 10 children; the depth-1 node 10:4 ran its phase to 79, 98 and 47,440 short and kept 13, 12
and 14 of its 35 children. Six, ten and six of the 33 branchings are on a column; the two dummies stay free
until depth 20 or the leaf. 706, 1,061 and 712 CPU s here, one thread each.

```
python3 dive.py OUT --warm --instance qaplib/ste36a.dat --sln ste36a.sln \
  --params ../infra/phase1/recipes/ste36a.par --sym SYM/ste36a.sym --grid 4x9 --plus 2
python3 dive.py OUT --warm --instance qaplib/ste36bt.dat --sln ste36b.sln --transposed \
  --params ../infra/phase1/recipes/ste36b.par --sym SYM/ste36bt.sym --grid 4x9 --plus 2
```
(ste36c as ste36b, with ste36ct.dat, ste36c.sln, ste36c.par and ste36ct.sym. `ste36a.dat` is already flows
first and `QAPSOLN/ste36a.sln` in its order, so no `--transposed`.)

## sko49 and its tuning arms (Nov 24, Dec 4): PASS

`infra/phase1/recipes/sko49_d2r10_sb.par` (Nov 24, `warm_sko49_d2r10.tsv`; `sko49-est-261204` runs under it) and
the three arms `infra/phase1/specs/sko49-tune.spec` adds to it (Dec 4: `sko49_d2r10_sb_xl2.par`, `_r12.par`,
`_r12g.par`; `warm_sko49_d2r10_sb_{xl2,r12,r12g}.tsv`), each file less its two `sb.*` lines (strong branching
chooses lines and never bounds a node; its root firing would take 8-9 h here), warm, from 23,388 toward
`sko49.sln`:

| | base | xl2 | r12 | r12g |
|---|---|---|---|---|
| nodes on the path | 47, depths 0 to 46 | 47 | 47 | 47 |
| every node branched, path child kept | yes | yes | yes | yes |
| the leaf (depth 46, enumerated) | 23,386, the solution | the same | the same | the same |
| highest bound on the path | 23,386.0000 | 23,386.0000 | 23,386.0000 | 23,386.0000 |
| first within one unit of it | depth 18 | 14 | 15 | 13 |
| lines at depths 3 to 6 | c7, r13, c6, c42 | c48, c42, c7, c43 | c42, c6, c48, r6 | c42, c6, c48, r6 |
| CPU | 3,148 s | 3,079 s | 3,119 s | 3,215 s |

Every bound on the four paths is at most the path's optimum, 23,386, under the cutoff 23,386.05. The four take the
same nodes and lines down to depth 2 (r41, c0, r40) and part at depth 3, where the wider shortlist and rule 12 first
choose other lines. `r12g` is the only arm that changes a bound: its cut-phase pair raises depth 1's from 22,970.76
to 22,971.85 and depth 3's from 23,098.96 to 23,099.84. The arms ran three at a time on the cloud container, on
cognac 97f485c0; their root bound is the Nov 24 run's to the fourth decimal (22,613.7185). The first try on Dec 4
linked the reference LAPACK and gave 22,613.7101 there, at 11x the CPU; `dive.py` now stops on such a binary.

```
python3 dive.py OUT --warm --instance qaplib/sko49t.dat --sln sko49.sln --transposed \
  --params PAR --sym SYM/sko49t.sym --grid 7x7 --plus 2
```
(PAR: a copy of the recipe without its `sb.*` lines, e.g.
`grep -v '^ *sb\.' ../infra/phase1/recipes/sko49_d2r10_sb_r12g.par > PAR`.)

## sko42 arms of sko49's recipe (Dec 7): PASS

The arms of `infra/phase1/specs/sko42-s49arms.spec` (`infra/phase1/recipes/sko42_s49_r12.par`, `_ho10.par`,
`_cp.par`; `warm_sko42_s49_r12{,_ho10,_cp}.tsv`), each without its strong branching (its `strong` lines and `[sb]`
sections), warm, from 15,814 toward `sko42.sln`, three at a time on the cloud container, cognac c7821ffd. The sbg arm
differs from base only by strong branching, so its path is base's.

| | base | ho10 | cp | hocp (Dec 8) |
|---|---|---|---|---|
| nodes on the path | 40, depths 0 to 39 | 40 | 40 | 40 |
| every node branched, path child kept | yes | yes | yes | yes |
| the leaf (depth 39, enumerated) | 15,812, the solution | the same | the same | the same |
| highest bound on the path | 15,812.0000 | 15,812.0000 | 15,812.0000 | 15,812.0000 |
| first within one unit of it | depth 13 | 13 | 10 | 11 |
| lines at depths 3 to 6 | c6, c41, c13, c5 | the same | the same | the same |
| CPU | 1,336 s | 1,312 s | 1,300 s | 1,053 s |

Every bound on the three paths is at most the optimum, 15,812, under the cutoff 15,812.05. ho10 takes base's lines
to depth 19, and on those nodes its earlier hand-overs leave 13 bounds lower (depth 3: 15,703.80 against 15,703.83)
and two higher (depths 11 and 16). cp takes base's lines to depth 8 and another at depth 9 (r15 for r16); on
depths 0 to 8 its cut-phase pair raises five bounds (depth 1: 15,581.04 against 15,577.50), as `r12g`'s raised
sko49's, and lowers three (depths 3, 4, 6).

hocp (Dec 8, `infra/phase1/recipes/sko42_s49_r12_hocp.par`, `warm_sko42_s49_r12_hocp.tsv`, the second batch's
`specs/sko42-s49arms2.spec`; cognac ece74041) is ho10 and cp together: PASS. It takes base's and ho10's lines to
depth 9 (where cp took r15 for r16) and leaves them at depth 10 (r3 for c12). Below the root, on the ten nodes it
shares with ho10 (to depth 10), cp's pair raises eight bounds and lowers two (depth 1: 15,580.93 against 15,577.50);
on the nine it shares with cp (to depth 9), ho10's earlier hand-overs leave all nine lower (depth 3: 15,703.46
against 15,703.50).

```
python3 dive.py OUT --warm --instance qaplib/sko42t.dat --sln sko42.sln --transposed \
  --params PAR --sym SYM/sko42t.sym --grid 6x7 --plus 2
```
(PAR: the recipe without strong branching. A version-2 file refuses an `[sb]` section no block uses, so drop those
with the `strong` lines.)
