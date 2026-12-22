#!/usr/bin/env python3
"""levels_table.py DIR_OFF DIR_ON [MAXDEPTH]: the README's table of two level-by-level trees (levels_summary's numbers side by side)."""
import sys
sys.argv, args = sys.argv[:1], sys.argv[1:]
import importlib.util, os
spec = importlib.util.spec_from_file_location("ls", os.path.join(os.path.dirname(os.path.abspath(__file__)), "levels_summary.py"))
ls = importlib.util.module_from_spec(spec); spec.loader.exec_module(ls)
A, B = args[0].rstrip("/"), args[1].rstrip("/"); maxd = int(args[2]) if len(args) > 2 else 99
print("| depth | off: nodes | branched | iterations | DNN CPU s | on: nodes | branched | iterations | DNN CPU s |")
print("|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
both = [[0, 0, 0, 0.0], [0, 0, 0, 0.0]]; full = [[0, 0, 0, 0.0], [0, 0, 0, 0.0]]; last = 0
for L in range(1, maxd + 1):
    cells = []
    for x, d in enumerate((A, B)):
        r = ls.level(d, L)
        if r is None: cells.append(None); continue
        out, it1, c1, ph, itc, cc, k4, done = r
        cells.append((sum(out.values()), out.get("B", 0), it1 + itc, c1 + cc, done))
    if cells[0] is None and cells[1] is None: break
    ok = [c is not None and c[4] for c in cells]
    row = f"| {L} |"
    for x, c in enumerate(cells):
        if not ok[x]: row += (" (not finished) | | | |" if c is not None else " | | | |"); continue
        for y in range(4):
            full[x][y] += c[y]
            if all(ok): both[x][y] += c[y]
        row += f" {c[0]:,} | {c[1]} | {c[2]:,} | {c[3]:,.0f} |"
    if all(ok): last = L
    print(row)
print(f"| depths 1 to {last} | {both[0][0]:,} | {both[0][1]} | {both[0][2]:,} | {both[0][3]:,.0f} | {both[1][0]:,} | {both[1][1]} | {both[1][2]:,} | {both[1][3]:,.0f} |")
print(f"| all finished levels | {full[0][0]:,} | {full[0][1]} | {full[0][2]:,} | {full[0][3]:,.0f} | {full[1][0]:,} | {full[1][1]} | {full[1][2]:,} | {full[1][3]:,.0f} |")
