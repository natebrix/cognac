# What survives all regional triangles on tai80b?

**The conditional inequality removes feasible points even from the DNN
relaxation with every side-0 regional triangle. The plain inequality is
already implied there.** Both statements concern the original 80-free
root. The distinction matters because the pilot separates a limited
number of triangles at each pass.

| Constraint | Largest possible violation under DNN and all side-0 triangles |
|---|---:|
| $F\ge185318$ | 0 |
| $F+14541z_{49}\ge199859$ | At least $3041/9$ and less than 507.3383 |

The units are flows. For example, at the [QPB experiment's](../tai100b/README.md)
fixed weight of 301, the *optimal value* of the fully triangulated DNN
relaxation can rise by at most 152,709 objective units. Indeed the priced
objective at the old optimum rises by at most $301\times507.3383$, and
minimizing the priced objective can only reduce that value. This does
not cap the gain for other prices, the effect of imposing the inequality
as a hard constraint, the improvement in a finite-time certificate or
the impact on search CPU. The witness below proves strict separation
of feasible sets. It says nothing about whether a minimizing point for
the original tai80b objective violates the inequality.

## The projection

Let $S=\{74,\ldots,79\}$ in zero-based location indices, $k=6$ and
$l=74$. In a permutation $z_a$ indicates that facility $a$ is in $S$.
Project a feasible DNN lift onto first and second membership moments

$$
z_a=\sum_{i\in S} Y_{0,ia},\qquad M_{ab}=\sum_{i,j\in S}Y_{ia,jb}.
$$

Here $ia$ denotes lifted index $1+80i+a$. The assignment equalities,
gangster zeros, arrow constraint and nonnegativity of the lifted matrix
give

$$
M=M^T,\quad \operatorname{diag} M=z,\quad
\mathbf{1}^T z=k,\quad M\mathbf{1}=k z,
\qquad
\max(0,z_a+z_b-1)\le M_{ab}\le\min(z_a,z_b).
$$

For example $z_a-M_{ab}$ sums entries for $i\in S,j\notin S$ and
$1-z_a-z_b+M_{ab}$ sums entries for $i,j\notin S$.
With $W=B+B^T$, $d=W\mathbf{1}$, the crossing flow is

$$
F=d^Tz - 2\sum_{a<b} W_{ab} M_{ab}.
$$

The [pilot](../tai80b/pilot.par) uses side 0 and includes $S$ among
its [candidate regions](../tai80b/tai80b.comb7.txt). For $S$ the four
types in [cp_cut_terms](../../../latest/dnncut.C) are the three
permutations of the apex inequality and one sum inequality

$$
M_{ab}+M_{ac}-M_{bc}\le z_a,\qquad
z_a+z_b+z_c-M_{ab}-M_{ac}-M_{bc}\le1.
$$

There are $4\binom{80}{3}=328640$ rows. The smaller LP over the 3,240
upper-triangular entries of $M$ uses these and the displayed
projection constraints. Dropping PSD gives a lower bound on the
minimum flow functional in the fully triangulated relaxation. Keeping
only some of the rows also gives a lower bound.

## Checked LP dual bounds

Run from the repository root with NumPy and SciPy.

```bash
python3 -I experiments/triangle_slack/regional_flow/projection.py
```

[Code](projection.py) · [Output](projection.txt). The program uses HiGHS
to find multipliers, adds violated triangle rows in batches, and checks
the resulting lower bounds in integer arithmetic. For constraints
$E x=e$, $A x\le b$, $0\le x\le1$, take equality multipliers $u$ and
inequality multipliers $v\le0$. A valid lower bound on $c^T x$ is

$$
e^T u+b^T v + \sum_i\min\{0,(c-E^T u-A^T v)_i\}.
$$

After rounding multipliers to multiples of $10^{-10}$ and enforcing the
sign, the program evaluates this expression exactly with Python integers.
The proof uses only the rows included, regardless of the separation
tolerance or the quality of the LP solution. Row counts and rounded
multipliers can vary by LP solver version.

* **Plain flow.** We solve an auxiliary objective with coefficient tilt
  $2x^*-\mathbf{1}$, where $x^*$ is the lifted incidence vector of
  $\{7,42,49,59,63,79\}$. This slightly favors competitors so rounding
  the dual is easier. We evaluate the certificate on the original
  coefficients. With 989 triangles the checked value is exactly 185318.
  The displayed set attains it.
* **Conditional flow.** With 2,820 triangles the checked lower bound on
  $F+14541z_{49}$ is $398703323529367/2000000000$. Subtracting from
  199859 gives the upper limit on the violation. These selected rows
  came from this LP. The per-iteration CP separator has its own pool.

## A rational witness that lifts to the full DNN

The script's `witness()` gives $9M$ as a six-by-six integer matrix
expanded by repeating rows and columns on 14 facilities and padding
with zeros. It checks all the projection constraints and all 328,640
triangles by integer arithmetic. Integer Schur complements with positive
pivots give rank four and positive semidefiniteness. Here $z_{49}=0$
and $F=1795690/9$, a violation of $3041/9$.

To see why these moments suffice, write $u=\mathbf{1}-z$ and
$U_{ab}=1-z_a-z_b+M_{ab}$. Use exchangeable locations within $S$ and
within its complement. Put $Y_{00}=1$ and set both $Y_{0,ia}$ and
$Y_{ia,ia}$ to $z_a/k$ inside or $u_a/l$ outside. Use zeros for
distinct facilities at the same location. For distinct locations,
the block indexed by facilities $a,b$ is

| Location pair | Block |
|---|---|
| Both inside | $(M-\operatorname{Diag}z)/(k(k-1))$ |
| Both outside | $(U-\operatorname{Diag}u)/(l(l-1))$ |
| Inside then outside | $(z\mathbf{1}^T-M)/(kl)$ |
| Outside then inside | Transpose of the preceding block |

These blocks are nonnegative, have the required gangster zeros, and
satisfy the assignment sums for every lifted column by $M\mathbf{1}=kz$
and $U\mathbf{1}=lu$. Projecting back gives $M$.

For PSD, split test vectors on locations into constants and zero-sum
contrasts within each group. Uniformity makes these subspaces orthogonal
for the lifted quadratic form. On constants it is the moment form of
$(1,z,\mathbf{1}-z)$, interpreting $z$ as formal membership variables
with second moments $M$. This is PSD because the first coordinate is
represented by $\mathbf{1}/k$ in the Gram matrix $M$, giving cross
moments $z$ and squared norm one. The outside coordinates are differences
of that coordinate and the inside coordinates, so $U$ is PSD as well.
On contrasts the forms are positive multiples of
$k\operatorname{Diag}(z)-M$ and $l\operatorname{Diag}(u)-U$. These
are graph Laplacians with nonnegative weights.

Finally, the lift satisfies **all four triangle types for every location
region simultaneously**, including all candidates in the side-0 pilot.
For any three facilities one can realize their binary membership in
$S$ by a three-variable distribution. The probability of all three
being inside can be chosen between

$$
\max\{0,M_{ab}+M_{ac}-z_a,M_{ab}+M_{bc}-z_b,M_{ac}+M_{bc}-z_c\}
$$

and

$$
\min\{M_{ab},M_{ac},M_{bc},1-z_a-z_b-z_c+M_{ab}+M_{ac}+M_{bc}\}.
$$

The pair and triangle constraints ensure this interval is nonempty.
Given those three membership bits, place the facilities uniformly
without replacement within the indicated groups. Both groups have
room for three. The resulting pair marginals are exactly the blocks
above. Membership of those three facilities in *any other* location
region now has a genuine distribution, so every regional triangle
on the triple holds. Different triples can have different realizing
distributions. This argument covers the pilot's side 0.
