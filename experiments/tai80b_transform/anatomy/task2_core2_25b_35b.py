#!/usr/bin/env python3
"""Task 2 Core-2: tai25b multi-level (no RC masking, -d 2) + tai35b (cp_root=250, -d 2)."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from task2_core1_tai30b import run_clean


def main():
    print("=" * 125, flush=True)
    print("TASK 2A-MULTILEVEL: tai25b NO-RC DEPTH-2 TREE (cp_root=100, cp_sub=80, rc_nodes=0, -d 2, cap=40s CPU)", flush=True)
    print("  tai25b clusters: C1={18,15,17,16} (sz 4), C2={24,23,22,20,19,21} (sz 6), C0={4,8,14,11,3,9,...} (sz 15)", flush=True)
    print("=" * 125, flush=True)
    reg25 = "experiments/bound_lab/regions/regions/tai25b.comb.txt"
    for name, rule, xl, cx, la, forced in [
        ("norc_stock_r9",   9, 1, 0,  0.0, ""),
        ("norc_r9_xl5",     9, 5, 0,  0.0, ""),
        ("norc_r9_cx1",     9, 1, 1,  0.0, ""),
        ("norc_r11_xl3",   11, 3, 0, 32.0, ""),
        ("norc_r12_xl3",   12, 3, 0,  0.0, ""),
        ("norc_med_C2",     9, 1, 0,  0.0, "24,23,22,20,19,21"),
        ("norc_large_C0",   9, 1, 0,  0.0, "4,8,14,11,3,9,0,1,2,5,6,7,10,12,13"),
    ]:
        run_clean("tai25b", 344355647, reg25, 100, 80, 0, name, rule, xl, cx, la, forced, timeout_cpu=40, max_depth=2)

    print("\n" + "=" * 125, flush=True)
    print("TASK 2C: tai35b DEPTH-2 / SOLVE (cp_root=250, cp_sub=120, rc_nodes=500k, -d 2, cap=85s CPU)", flush=True)
    print("  tai35b clusters: C1={19,18} (sz 2), C2={20,24,31,26,28,23,...} (sz 15), C0={15,10,8,0,2,5,...} (sz 18)", flush=True)
    print("=" * 125, flush=True)
    reg35 = "experiments/bound_lab/regions/regions/tai35b.comb.txt"
    for name, rule, xl, cx, la, forced in [
        ("stock_r9_xl1",    9, 1, 0,  0.0, ""),
        ("r9_cx1_xl1",      9, 1, 1,  0.0, ""),
        ("r12_xl3",        12, 3, 0,  0.0, ""),
        ("forced_large_C2", 9, 1, 0,  0.0, "20,24,31,26,28,23"),
    ]:
        run_clean("tai35b", 283315446, reg35, 250, 120, 500000, name, rule, xl, cx, la, forced, timeout_cpu=85, max_depth=2)


if __name__ == "__main__":
    main()
