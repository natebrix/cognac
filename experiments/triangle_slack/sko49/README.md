# Choosing RC precision on sko49

The first [warm Taillard experiment](../warm/) used a fixed scale of 256.
It was carried over to production. The residual depends on the current
multipliers and the cut pool as well as the reduced QAP. The input data
and the incumbent alone do not determine its range.

## Arithmetic

The default remains 256. Set `cut.rc_auto_scale = 1` in `[settings]` or a
named `[dnn]` section to select the scale afresh at each RC check. The
[packer](../../../latest/rcbound.C) takes the smallest and largest entries
of the actual residual M, including its linear and constant entries. With
L = 10^12 it chooses the largest power of two S from 256 through 2^22
for which

    -L <= S min(M)   and   S max(M) < L + 1.

Every entry is checked again after rounding down. Failure to pack a
finite, in-range matrix disables this proof. Scaling by a power of two
preserves binary precision in range. The separate offset, rounding
reserve, spectral margin and exact QAP evaluation stay in objective units.

The limit on S comes from signed 64-bit arithmetic. The objective target
minus one and the offset each have absolute value at most L. The GL value G
selects (m+1)^2 entries. A forced assignment can cost up to 4(m+2)L ticks
before the first budget test. Thus the absolute budget is bounded by

    (2 S + (m+1)^2 + 4(m+2)) L.

At m = 80, 2^22 fits and 2^23 does not. Further recursive subtractions are
affordable by construction. The cost limits for the LAPs are unchanged.
The search compares against `S * (target - 1 - offset) - G` and checks
that the GL rounding loss is in [0, (m+1)^2 / S] up to tolerance. No
observed rounding loss is ever added back to the bound. Finer dyadic
rounding improves or preserves the pointwise certificate. It can change
the assignment duals and visit order, so a capped search may respond
differently even at the same scalar bound.

## Warm sko49 study, Dec 13

We used the two large depth-four subtrees identified by the
[estimator audit](../../../docs/next_runs.md#L89) and two depth-six
siblings. Their historical parent gaps motivated the sample. The
[archived trace](../../../infra/phase1/runs/sko49-est-261204/) has no
ADMM states. This is a diagnostic sample, without population weights.

* Run the immediate parents cold on `sko49t` with the
  [current recipe](../../../infra/phase1/recipes/sko49_d2r10_sb_r12_hocp_sbd2.par),
  the supported incumbent 23,386 (cutoff 23,384.05), and a 350-iteration
  CP cap for turnaround. The three parents used the pre-change solver
  at `5cd9e8df`, without RC. The replay uses the same cap. Earlier
  ancestry and the full production CP budget are absent.
* All three regenerated parents chose column 6. To study the historical
  row-46 fixes, project their shared fp32 Y/Z, X and cut pool to the requested
  children, using only the regenerated parent bound rounded down. No
  sibling prediction or historical bound enters the solve. The two arms
  have byte-identical checkpoint inputs, and only the scale setting changes.
  `--allow-settings-change` is solely for these isolated one-node replays.
* Use one BLAS thread per process. Check the frozen exit at 100,000 visits,
  CP steps 100 and 250 at 200,000 each when reached, and each child on the
  solver's selected line at 20,000. Leave the post-CP parent search off
  to expose individual child decisions. The four nodes serve as a small
  check of precision and transfer. CPU time includes unsuccessful attempts.

### Results

Automatic scaling selected 4,194,304 at all 16 checks (four per node).
Mean loss against the same floating GL term fell from 4.38981 to
0.000241 objective units. Neither scale proved a node at the frozen
exit or either live check. Both reached identical scalar bounds and
branching lines. All exclusions were after CP.

| Case | Free | Shortfall to cutoff | Exit GL loss at 256 | Exit GL loss on auto | Children excluded at 256 | On auto |
|---|---:|---:|---:|---:|---:|---:|
| a7 | 45 | 258.72 | 4.611 | 0.000250 | 0/45 | 0/45 |
| b7 | 45 | 238.30 | 4.622 | 0.000248 | 0/45 | 0/45 |
| c35 | 43 | 23.19 | 5.809 | 0.000228 | 2/43 | 5/43 |
| c7 | 43 | 58.19 | 4.188 | 0.000228 | 0/43 | 0/43 |

[Paired results](results.csv) include an additional no-RC control on c35.
Its bound was also 23,360.8603 after 340 CP iterations. It kept all 43
assignments on column 42. The three arms produced identical shared warm
starts. By matching checkpoint records we can run just the children
missing in auto, with the settings of the arm that kept them.

The [five children in the control](omitted.csv) all closed on the first
DNN solve in 10 or 20 iterations, using 21.53 CPU s in total. Of these,
the two also excluded at 256 took 7.13 s and the other three took 14.40 s.
Replaying those three separately from the fixed arm took 17.33 s with
identical bounds and iteration counts. The two timings illustrate host
variation and must not be added together.

Across **all four** nodes, exit recertification and screening cost
13.73 CPU s on auto and 13.15 s at 256, including failures. Comparing
that work with the control leaf times gives a local estimate of 7.80 s
saved on auto and 6.01 s lost at 256. The unsuccessful frozen and live
checks added 11.75 s on auto, enough to erase the estimated saving.
This is component accounting, not an end-to-end speedup. The control
was added after observing c35, the other three nodes had no exclusions,
and concurrently running jobs shared the host. We would test child
screening alone next. These observations give no evidence of a
Taillard-like collapse of the difficult subtrees.

## Taillard comparison

On seven matched CP checks from five [adaptive study](../../admm_loop/adaptive/)
snapshots, automatic scaling chose 2,048 in every case. Mean GL rounding
loss fell from 1.27337 to 0.16148 objective units. The outcomes stayed at
two exclusions, three exact solutions and two unfinished searches.
Total visits went from 330,423 to 330,412. [Paired observations](scalecheck.csv)
use a 100,000-visit direct check. The C++ driver checks identical CP states,
offsets, floating GL values and entrywise consistency of the packed matrices.

## Local reproduction

Run from the repository root after `make solver`. Use fresh directories.
Warm states and ADMM snapshots are local scratch files. Timing and
floating-point results depend on the machine and BLAS.

```sh
d=experiments/triangle_slack/sko49
w=$(mktemp -d)
for p in a b c; do python3 -I "$d/replay.py" "$w" "$p" parent; done
for t in a7 b7 c35 c7; do
  for arm in fixed auto; do python3 -I "$d/replay.py" "$w" "$t" "$arm"; done
done
python3 -I "$d/omitted.py" "$w" c35
python3 -I "$d/replay.py" "$w" c35 control
python3 -I "$d/omitted.py" "$w" c35 --reference control
python3 -I "$d/readout.py" "$w"
```

For the Taillard cross-check, regenerate the five snapshots or reuse the
local output of the adaptive experiment.

```sh
here="$PWD/experiments/triangle_slack/sko49"
out=$(mktemp -d)
python3 -I experiments/admm_loop/adaptive/run.py t60m23 t60m25 t50m23 t50m26 \
  --out "$out/snapshots" --arms 3 --early
make -C latest -f makefile -f "$here/scalecheck.mk" \
  COMPARE="$here" OUT="$out" "$out/scalecheck"
python3 -I "$here/scalecheck.py" "$out/scalecheck" "$out/snapshots"
```

## Completed comparison on sko42

[The full solves and trace comparison](../../sko42_ab/rc_scale.md) show
that automatic precision saved 5.79% of CPU against the no-RC control
and 3.78% against fixed precision. Almost all of the missing children
closed in the control's first DNN solve. The next sko49 test should
measure how the benefit depends on the gap at CP exit.

### Original experiment design

The [three-arm spec](../../../infra/phase1/specs/sko42-rc-scale.spec)
uses the same guide, branching rules and full CP settings on each solve.
`base` has no RC. `fixed` and `auto` use only the selected-line screen with
20,000 visits per child. Measure total CPU first, host-normalized CPU as a
sensitivity check and wall time second. Check the objective, the number
of branching nodes and which leaves disappear. Use `fixed` versus `base`
for the original screen, `auto` versus `fixed` for precision and `auto`
versus `base` for the combined effect.

The following launch requests 144 Spot vCPUs and three on-demand
coordinators. Wait for capacity and keep any active laptop pilot on its
original binary. Run this only from a checkout with the spec committed.

```sh
bash infra/phase1/start.sh --spec infra/phase1/specs/sko42-rc-scale.spec
```

Once all three runs finish, collect each completed solve and compare.

```sh
for arm in base fixed auto; do
  python3 -I infra/phase1/finish.py "sko42-rc-scale-$arm" --push || break
done
python3 -I experiments/sko42_ab/arms_by_depth.py \
  infra/phase1/runs/sko42-rc-scale-{base,fixed,auto}
```
