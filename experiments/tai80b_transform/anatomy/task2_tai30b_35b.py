#!/usr/bin/env python3
"""Task 2B/2C: Focused branching-order, shortlist, cut.xbar & Rule 11/12 suite on tai30b & tai35b."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from task2_tai25b import run_case


def main():
    print("=" * 115, flush=True)
    print("TASK 2B: tai30b COMPLETE SOLVES (cp_root=150, cp_sub=100, rc_nodes=500k, cap=50s CPU)", flush=True)
    print("  tai30b clusters: C2={26,29,27,28} (sz 4), C0={7,8,2,1,4,5,0,3,6,9} (sz 10), C1={22,11,24,20,...} (sz 16)", flush=True)
    print("=" * 115, flush=True)
    reg30 = "experiments/bound_lab/regions/regions/tai30b.comb.txt"
    cases_30 = [
        ("stock_r9_xl1",    9, 1, 0,  0.0, ""),
        ("r9_xl5",          9, 5, 0,  0.0, ""),
        ("r9_cx1_xl1",      9, 1, 1,  0.0, ""),
        ("r11_la32_xl3",   11, 3, 0, 32.0, ""),
        ("r12_xl3",        12, 3, 0,  0.0, ""),
        ("forced_med_C0",   9, 1, 0,  0.0, "7,8,2,1,4,5,0,3,6,9"),
        ("forced_large_C1", 9, 1, 0,  0.0, "22,11,24,20,14,17,10,12,13,15,16,18,19,21,23,25"),
    ]
    for name, rule, xl, cx, la, forced in cases_30:
        run_case("tai30b", 637117114, reg30, 150, 100, name, rule, xl, cx, la, forced, timeout_cpu=50)

    print("\n" + "=" * 115, flush=True)
    print("TASK 2C: tai35b DEPTH-2 SUBTREE / SOLVE (cp_root=150, cp_sub=100, rc_nodes=500k, -d 2, cap=60s CPU)", flush=True)
    print("  tai35b clusters: C1={19,18} (sz 2), C2={20,24,31,26,28,23,...} (sz 15), C0={15,10,8,0,2,5,...} (sz 18)", flush=True)
    print("=" * 115, flush=True)
    reg35 = "experiments/bound_lab/regions/regions/tai35b.comb.txt"
    cases_35 = [
        ("stock_r9_xl1",    9, 1, 0,  0.0, ""),
        ("r9_xl5",          9, 5, 0,  0.0, ""),
        ("r9_cx1_xl1",      9, 1, 1,  0.0, ""),
        ("r12_xl3",        12, 3, 0,  0.0, ""),
        ("forced_large_C2", 9, 1, 0,  0.0, "20,24,31,26,28,23"),
        ("forced_large_C0", 9, 1, 0,  0.0, "15,10,8,0,2,5"),
    ]
    for name, rule, xl, cx, la, forced in cases_35:
        run_case("tai35b", 283315446, reg35, 150, 100, name, rule, xl, cx, la, forced, timeout_cpu=60, max_depth=2)


if __name__ == "__main__":
    main()
