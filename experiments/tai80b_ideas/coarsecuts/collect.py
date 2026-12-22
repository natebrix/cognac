"""Table of the continuation runs (cont.C outputs): certified best at equal iterations, against the control."""
import sys
from pathlib import Path

d = Path(sys.argv[1] if len(sys.argv) > 1 else "/home/user/work/coarsecuts/cont_out")
n = sys.argv[2] if len(sys.argv) > 2 else "35"
runs = {}
for f in sorted(d.glob(f"n{n}.*.txt")):
    tag = f.name[len(f"n{n}."):-4]
    checks, last = {}, ""
    for line in f.read_text().splitlines():
        if line.startswith("checks"):
            checks = {int(x.split("=")[0]): float(x.split("=")[1]) for x in line.split()[1:]}
        if line.startswith("mode"):
            last = line
    if checks:
        runs[tag] = (checks, last)
ctl = {}
for tag in ("control", "controlL"):
    if tag in runs:
        ctl.update(runs[tag][0])
its = [100, 500, 1000, 1500, 3000, 4500]
print("| run | " + " | ".join(f"+{i}" for i in its) + " | primal at end |")
print("|---|" + "---:|"*(len(its) + 1))
for tag, (checks, last) in runs.items():
    cells = []
    for i in its:
        if i not in checks:
            cells.append("")
        elif tag.startswith("control") or i not in ctl:
            cells.append(f"{checks[i]:,.0f}")
        else:
            cells.append(f"{checks[i]:,.0f} ({checks[i]-ctl[i]:+,.0f})")
    primal = last.split("primal ")[1].split()[0] if "primal" in last else ""
    print(f"| {tag} | " + " | ".join(cells) + f" | {primal} |")
