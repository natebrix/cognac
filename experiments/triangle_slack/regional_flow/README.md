# A regional flow inequality in tai80b's DNN bound

**Set this row aside for late CP.** All three [full pilot checkpoints](#full-pilot-checkpoints)
have positive slack across all four measurements. The row cuts off a fractional point
that survives all the side-0 triangles. It improved the first 12 CP
steps at the root. On the two smaller restrictions tested, the
advantage disappeared with more iterations. No tree CPU gain has been
established.

## The information in one more row

Sites 74 through 79 are at most 38 apart and at least 402 from all
other sites (zero-based numbering). Whatever goes there, there is a
minimum amount of traffic that must cross this divide. Let $z_a$
indicate that facility $a$ goes inside. Let $M_{ab}$ indicate that
both $a$ and $b$ go inside. For directed flow matrix $B$, write
$W=B+B^T$ and $d_a=\sum_b W_{ab}$. The exact crossing is

$$
F=d^Tz-2\sum_{a<b}W_{ab}M_{ab}.
$$

Every internal pair occurs twice in the sum of degrees, hence the
factor two. Each crossing pair occurs once. [Exact six-set
minimization](../tai100b/structure.txt) gives 185,318. If 49 is outside
the minimum rises to 199,859. Thus $F+14541 z_{49}\ge199859$.
In a relaxation with $z_{49}=0.4$ the required flow is 194,042.6.
This gives the relaxation a reason to put 49 in this region while
leaving the choice of its site entirely open.

The [projection and proof](projection.md) give an important limit.
The plain inequality is implied by the full set of regional triangles.
The conditional one excludes a rational DNN point with $z_{49}=0$
and $F=199521+1/9$ that satisfies every side-0 regional triangle.
The maximum possible violation in that relaxation lies between
337.8888 and 507.3383 units of flow. Thus at fixed price 301 the
improvement of the *optimized, fully triangulated* relaxation is at
most 152,709 objective units. The pilot adds only selected triangles,
and certificates during ADMM can move by much more. There is no
contradiction with the [20.13 million QPB gain](../tai100b/README.md).

## Two ways to use it

1. **Price it once.** Add $w(199859-F-14541z_{49})$ to the minimization
   objective. At any nonnegative $w$ this is nonpositive on every
   permutation. [price.py](price.py) subtracts $w$ from both directions
   of crossing distances, puts $14541w$ on assignments of 49 outside
   the region and restores $185318w$ as an external constant. Subtract
   the constant from the cutoff too. Keep incumbents and evaluations
   on the original objective. Price 301 came from the earlier QPB sweep.
2. **Let CP choose the price.** The [standalone pilot](pilot.C) uses
   the existing [CutProjector](../../../latest/dnncut.C). Its diagonal
   moments are $z_a=\sum_{i\in S}Y_{ia,ia}$ and its pair moments are
   $M_{ab}=\sum_{i,j\in S}Y_{ia,jb}$. The pilot already lists $S$
   in its regions. Append one row $G\bullet Y\le h$, using linear
   coefficients $-d_a-14541[a=49]$, pair coefficients $2W_{ab}$ for
   $a<b$, and $h=-199859$. No new lifted variables are required.

At a half-space step, the existing code updates its correction by

$$
\nu\leftarrow\max\{0,\nu+(G\bullet Y-h)/\|G\|_F^2\}.
$$

The first projection of the next sweep includes the new correction.
At a certificate check the unscaled price is $\lambda=\text{scale}\,
\beta\nu$. Cognac adds $\lambda G$ to the objective and subtracts
$\lambda h$ from the shift, alongside the other cut terms. The ordinary
[GL and spectral checks](../../../latest/dnn.C) still certify the
bound, with the cut magnitudes and RHS rounding included. The iterate
chooses a price. Its apparent violation never enters the bound as a
bonus. Keep the best certified bound including the unpriced first solve.

The centered variant adds exact identities
$b(\sum z_a-6)+\sum_a t_a(\sum_{j\ne a} M_{aj}-5z_a)$ to the residual.
It rounds the parameters that minimize the squared row norm to integers.
This changes the projection path while preserving the inequality on
permutations. All six sites stay free in these tests. If assignments
are fixed outside, retain the full degrees and drop the indicator for a
fixed-out 49. A production implementation would also need to substitute
fixed-inside memberships and keep the new row distinct from the four
triangle types during pool inheritance. The driver exports no pool
and runs no RC search. The production solver is unchanged.

## Full-size short root

Both runs used the same executable, short control settings, 60 cold
DNN steps, 12 CP steps, one thread and no RC. The [trace](price.txt)
includes complete solver CPU, the objective offset and both node lines.

| Root | QPB | DNN | CP | Solver CPU s |
|---|---:|---:|---:|---:|
| Original | 610,181,274 | 454,784,540 | 539,704,393 | 330.58 |
| Price 301 | 630,313,785 | 470,307,295 | 546,116,545 | 317.75 |
| Gain in bound | 20,132,511 | 15,522,755 | 6,412,152 | |

Both runs chose column 49 and kept all 80 children. QPB still dominated
at this early point. The stronger short CP certificate includes a change
in ADMM scaling and a different trajectory. The CPU numbers are single
observations with other work on the machine. Neither the short-run
difference nor the QPB gain can be added to the [3,000-step
root](../tai80b/README.md#full-pilot-on-the-mac) at 801,860,630.

## Native projection on two 24-free restrictions

[Driver](pilot.C) · [Results by checkpoint](pilot.txt). Both restrictions
leave all six sites in play, keep the 14 facilities used by the
fractional witness and fill remaining slots by increasing weighted
degree. The path case also keeps 49 free and fixes other assignments to
the QAPLIB reference. The outside case swaps the reference assignments
at 6 and 75 first and fixes 6 to 49. Its uncut bound already exceeds the
published incumbent. It is a stress test with the cutoff disabled.
Neither case estimates average performance in the tree.

Each case gets 100 initial DNN steps with exact inner LAPs and a full
certificate every ten steps. The three projection arms share the
exact same initial state. Separate up to 1,000 triangles at the start
and every 100 steps. An empty, strictly slack row in the control keeps
the partial-sort limit in the separator identical across arms, avoiding
a change in tie order caused solely by the extra slot. The fixed-price
arm starts its own DNN on the transformed input. All rows below report
the best certified bound through the indicated CP step.

| Reference path | 100 | 250 | 1,000 | CP CPU s |
|---|---:|---:|---:|---:|
| Triangles | 817,794,046 | 818,060,558 | 818,262,801 | 43.11 |
| Plus flow | 817,817,892 | 818,050,281 | 818,254,807 | 37.33 |
| Plus centered flow | 817,794,544 | 818,021,929 | 818,255,406 | 38.84 |
| Fixed price 301 | 817,829,922 | 818,061,454 | 818,243,309 | 39.75 |

The direct row had positive price at 995 of 1,000 steps and reached a
peak price of 7.55. The gain of 23,846 at 100 turned into a loss of
7,994 at 1,000. In the outside case, 4 steps had positive price and
the bound lost 5,651. The centered row stayed inactive there and
matched control exactly. Fixed price 301 lost 2,792,677 there.
These are finite-iteration outcomes. Adding a valid constraint cannot
lower the optimal value of a minimization relaxation, but ADMM may
reach a weaker dual certificate in the same number of steps.

The driver independently enumerates all admissible six-sets on each
restriction. It checks the reductions on 101 permutations and checks
the actual dense cut term, its norm, magnitudes and RHS against
rank-one lifts. As a positive control the 14-free case minimizes only
crossing flow with 49 forced outside. Giving the inequality price one
cancels this objective and restores the exact minimum 199,859 up to the
certificate margin. The native update alone did not recover that
price in 1,000 steps. Timings exclude test setup. No comparison here
measures total tree CPU.

## Full pilot checkpoints

Nathan ran the [diagnostic](warm.py) on the Mac pilot states.
[Reported output](full.txt) · [Conditional minima](flags.txt) ·
[Recheck the arithmetic and the hash prefixes in the archives](flags.py).
The values are in flow units.

| Checkpoint | CP steps | First-row membership of 49 | Crossing slack | Internal slack | CP diagonal slack | Centered slack |
|---|---:|---:|---:|---:|---:|---:|
| Root | 3,000 | 0.505761 | 4,341 | 4,867 | 7,878 | 4,840 |
| `6:0` | 1,000 | 0.558844 | 4,856 | 4,852 | 7,289 | 5,228 |
| `6:49` | 1,000 | 0 | 5,314 | 5,260 | 7,744 | 5,669 |

On the centered figures, moving from the root to `6:49` raises the
required flow by 7,354 and the observed flow by 8,183. The stronger
exclusion requirement leaves *more* slack. At the root the four
measurements disagree about the size of the slack but agree about its
sign. The child iterates have column residuals as large as 0.044, so
these are diagnostics at the stored steps. They do not establish
what happened earlier in the run or at an exact optimum.

**The slope is already sharp.** With 49 out, the set
$\{7,19,33,42,59,63\}$ achieves 199,859. With 49 in,
$\{7,42,49,59,63,79\}$ achieves 185,318. Neither uses 0, so both
extend to permutations satisfying `6:0`. The first still works at
`6:49`. Any affine lower bound in $z_{49}$ must respect both
attainable endpoints when both are allowed. Their interpolation is
exactly the row tested here. On the excluded child only the endpoint at
zero matters.

**Would one more facility be enough?** For each other member of the
minimum set (7, 42, 59, 63 and 79), enumerate the minimum flow when
both membership bits are specified, respecting the fixed assignment
at each child. At each value of the 49 bit, take the *larger* of the
two conditional minima. Interpolating these two maxima at the reported
membership of 49 bounds the RHS achievable with that second bit, even
if the two bits' joint membership is available. This comparison assumes
a consistent joint distribution, which need not hold exactly on an
ADMM iterate. It applies to one extra facility at a time.

The largest potential increases using centered membership are 2,519,
5,647 and 1,505 at the three checkpoints respectively. This leaves no
opening at the root or `6:49`. At `6:0` the optimistic ceiling
exceeds the centered slack by 418, but falls short in the CP diagonal
representation. The second facility's moments were not logged, so the
centered comparison at that child remains inconclusive. The result does
not exclude cuts using larger sets of membership variables or other
regions. Keep the early QPB application separate and spend the next
solver CPU on techniques with evidence of earlier cutoffs.

### Rechecking the diagnostics

```bash
python3 -I experiments/triangle_slack/regional_flow/flags.py
```

To regenerate the underlying measurements, run from the repository
root with the original pilot directories in Downloads.

```bash
python3 -I experiments/triangle_slack/regional_flow/warm.py
```

The script checks SHA-256 and reads only the saved iterates. The
[short root](warm.txt) shows why a single measurement can be misleading.
The direct crossing formula has slack −115,589 while the equivalent
internal formula with first-row moments has +9,264 and the CP diagonal
formula has +141,200. The assignment identities that equate them have
large residuals. The centered diagnostic enforces those identities on
both factors and gets +12,954. It need not preserve all other DNN
constraints. None of these slacks is a bound. This diagnostic centering
of the iterate is separate from centering the coefficients of a cut.

## Reproduction

The first command verifies the archived short-root comparison offline.
The second checks the LP proof and requires NumPy and SciPy. To rerun
the two full-size short roots use `price.py --run` after building
`latest/bnbdrv`. Allow about 8 GiB and several CPU minutes per root.

```bash
d=experiments/triangle_slack/regional_flow
python3 -I "$d/price.py"
python3 -I "$d/projection.py"
```

For the projection experiments use the same BLAS build options as for
the solver and run the binary from the repository root.

```bash
exe=$(mktemp -d)/cognac-flow
make -C latest -f ../experiments/triangle_slack/regional_flow/pilot.mk flow FLOW_EXE="$exe"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
for case in path outside; do
  "$exe" "$case" 1000
  "$exe" "$case" 1000 301
done
"$exe" flow 1000
"$exe" flow 1000 1
```
