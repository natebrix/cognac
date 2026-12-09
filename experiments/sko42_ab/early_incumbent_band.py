# sko49 step 2 (docs/next_runs.md, "The guide"): run from the repository root.
# Branched nodes whose bound lies in (15810.05, 15812.05]: with 15,812 from the start (cutoff 15810.05) they
# would be fathomed, and every node below them not made. Their descendants' CPU is what the early incumbent saves.
import gzip, collections
R = "infra/phase1/runs/sko42-261208-"
for a in ["base", "base2", "ho10", "cp", "hocp", "sbg"]:
    rows = []
    band = set()
    for line in gzip.open(R + a + "/nodes.txt.gz", "rt"):
        f = line.split()
        if len(f) < 12 or f[0] != "node": continue
        v = [float(x) for x in f[3:6] if x != "-"]; b = max(v) if v else -1e30
        rows.append((f[2], int(f[1]), float(f[11]), f[7]))
        if f[7] == "B" and b > 15810.05: band.add(f[2])
    saved = 0.0; n = 0; deep = collections.Counter(); tot = 0.0
    for fx, d, cpu, o in rows:
        tot += cpu
        if fx == "-": continue
        parts = fx.split(",")
        if any(",".join(parts[:k]) in band for k in range(1, len(parts))):
            saved += cpu; n += 1; deep[d] += 1
    print(f"{a:6s} band nodes {len(band):4d}  below them {n:6d} nodes {saved/3600:6.1f} CPU h of {tot/3600:6.1f} ({100*saved/tot:4.1f}%)  shallowest band node depth {min((r[1] for r in rows if r[0] in band), default='-')}")
