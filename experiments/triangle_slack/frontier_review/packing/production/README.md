# Production RC packing

`cut.rc_compact = 1` streams the quantized residual one row at a time,
keeping the constant row. The two directed reduced costs of a pair are
added in signed 64-bit arithmetic. If any sum exceeds `UINT32_MAX`, the
entire pair table widens to 64 bits before storing the sum. No cost is
clipped. The widening step temporarily holds both tables.

| Input | Dense CPU s | Stream CPU s | Change | Dense MiB | Stream MiB |
|---|---:|---:|---:|---:|---:|
| tai60b A33, 57 free | 0.4324 | 0.3338 | −22.8% | 164.10 | 43.30 |
| tai60b B39, 57 free | 0.5197 | 0.3564 | −31.4% | 164.10 | 43.30 |
| Synthetic, 80 free | 0.7261 | 0.5014 | −30.9% | 629.20 | 160.45 |

These are median CPU seconds for one pack and initialization, and peak
additional C++ heap above loaded inputs. Both paths use the same checkout.
The [raw measurements](timings.csv) include a third control from `66d9750a`
and process RSS in KiB. Each arm ran in a fresh process three times,
rotating order on a shared AMD EPYC 9V74 host with GCC 14.2. CPU timings
varied across repeats. A full solve is needed to estimate total CPU savings.

The [existing harness](../README.md) reconstructs both step-10 inputs from
their exact ticks at scale 256. All three inputs fit in 32-bit pairs.
After timing, the driver compares GL loss and four search results including
status, value, visits, leaves and witness, then records their joint SHA-256.
All matched across paths. The 57-free searches reached their visit caps.
[Standalone tests](../../../../../tests/rcbound_packed_test.C) also cover
completed proofs, automatic scaling, retries and widening at 2³².

From the repository root, summarize the saved measurements with

```sh
d=experiments/triangle_slack/frontier_review/packing/production
python3 -IB "$d/compare.py"
```

To rerun on little-endian Linux with GCC and Python 3.11+, set `FRESH`
to the directory of [replayed certificates](../../../joint/fresh/).
The script checks both input digests. Fetch `research/rc-frontier` if
the pinned benchmark helper at `40133b4d` is missing.

```sh
git fetch origin research/rc-frontier
out=$(mktemp)
python3 -IB "$d/compare.py" "$FRESH" > "$out" &&
python3 -IB "$d/compare.py" --report "$out"
```
