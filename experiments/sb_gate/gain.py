"""What a firing gains, from pairs.tsv (pairs.py) and the measured pairs of the other studies (OTHER below,
each with its source): by depth, the share of nodes whose line changed, the work-weighted ratio of the
subtree under the firing's line to the subtree under the rule's, and whether the node's relative gap or its
subtree's size says anything about that ratio.

  python3 -I experiments/sb_gate/gain.py
"""
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def spearman(x, y):
    def ranks(v):
        o = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(o):
            j = i
            while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]:
                j += 1
            for k in range(i, j + 1):
                r[o[k]] = (i + j) / 2
            i = j + 1
        return r
    if len(x) < 3:
        return float("nan")
    rx, ry = ranks(x), ranks(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    sxy = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    sxx = sum((a - mx) ** 2 for a in rx)
    syy = sum((b - my) ** 2 for b in ry)
    return sxy / math.sqrt(sxx * syy) if sxx and syy else float("nan")


def load():
    rows = []
    with open(os.path.join(HERE, "pairs.tsv")) as f:
        head = f.readline().split()
        for ln in f:
            r = dict(zip(head, ln.rstrip("\n").split("\t")))
            for k in ("depth", "changed", "a_nodes", "b_nodes", "solves"):
                r[k] = int(r[k])
            for k in ("short", "relgap", "a_cpu", "b_cpu", "fire_cpu", "node_cpu"):
                r[k] = float(r[k])
            rows.append(r)
    return rows


# Measured pairs from the other studies: (study, instance n, depth, relgap, base, base work, SB work, unit,
# what the base rule is, source). Work is the subtree under the node without the node's own solve, firing
# excluded, unless the unit says otherwise.
OTHER = [
    # wil50, depth 2, inside one solver binary against a control (line_truth/d2/solver.txt on
    # claude/cool-babbage-ilnogj): children alone, CPU h. The relative gap is not filled in (0.0): the nodes were
    # 182 to 195 units short of the cutoff; with the firing counted the four cost 0.72 of r31's (55.5 CPU h
    # against 76.6, RUNNING.md, sb.exp).
    ("wil50 d2 in-solver", 50, 2, 0.0, "21:1,45:21", 15.91, 12.04, "CPU h", "rule 10 (r31)", "line_truth/d2/solver.txt"),
    ("wil50 d2 in-solver", 50, 2, 0.0, "21:1,45:2", 19.71, 8.70, "CPU h", "rule 10 (r31)", "line_truth/d2/solver.txt"),
    ("wil50 d2 in-solver", 50, 2, 0.0, "21:20,45:2", 18.62, 10.26, "CPU h", "rule 10 (r31)", "line_truth/d2/solver.txt"),
    ("wil50 d2 in-solver", 50, 2, 0.0, "21:21,45:1", 21.74, 13.96, "CPU h", "rule 10 (r31)", "line_truth/d2/solver.txt"),
    # sko42 depth 1, 36:0 (sb_lab on cheap-branch; experiments/sb_depth1): nodes under rule 9's r22 (242,
    # sko42-261120b) and under strong branching's c6 (175, sb.screen 40:2, M2 Pro)
    ("sko42 d1 36:0", 42, 1, 0.0, "36:0", 242, 175, "nodes", "rule 9 (r22)", "sb_lab, sb_depth1"),
    # tho40 depth 2, 26:10,8:0 (sb_lab): rule 12 809 nodes, strong branching (r2 in a 0.06% tie with c39) 905
    ("tho40 d2 26:10,8:0", 40, 2, 0.0, "26:10,8:0", 809, 905, "nodes", "rule 12", "sb_lab"),
    # tho30 subtrees under depth-1 strong branching against rule 12 (sb_lab, section 4)
    ("tho30 d1 5:0", 30, 1, 0.155, "5:0", 710, 656, "nodes", "rule 12", "sb_lab"),
    ("tho30 d1 5:1", 30, 1, 0.186, "5:1", 1794, 1515, "nodes", "rule 12", "sb_lab"),
]


def main():
    rows = load()
    # one row per distinct (instance, root row, node, firing's line): the _exp arms repeat most of the _sum arms
    seen, uniq = set(), []
    for r in rows:
        k = (r["inst"], r["root"], r["node"], r["line_b"])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(r)
    print("Pairs at n = 30 (nug30, tho30), distinct nodes and lines (pairs.tsv):\n")
    print(f"{'depth':>5} {'set':>12} {'fired':>5} {'changed':>7} {'A nodes':>8} {'B nodes':>8} {'B/A':>5} "
          f"{'A cpu':>7} {'B cpu':>7} {'B/A':>5} {'better':>6} {'worse':>5} {'fire cpu':>8} {'fire/A':>6}")
    groups = {}
    for r in uniq:
        groups.setdefault((r["depth"], r["inst"] + " " + r["root"]), []).append(r)
        groups.setdefault((r["depth"], "all"), []).append(r)
    for (d, s), g in sorted(groups.items(), key=lambda x: (x[0][0], x[0][1] == "all", x[0][1])):
        ch = [r for r in g if r["changed"]]
        an, bn = sum(r["a_nodes"] for r in g), sum(r["b_nodes"] for r in g)
        ac, bc = sum(r["a_cpu"] for r in g), sum(r["b_cpu"] for r in g)
        fc = sum(r["fire_cpu"] for r in g)
        better = sum(1 for r in ch if r["b_nodes"] < 0.95 * r["a_nodes"])
        worse = sum(1 for r in ch if r["b_nodes"] > 1.05 * r["a_nodes"])
        print(f"{d:>5} {s:>12} {len(g):>5} {len(ch):>7} {an:>8} {bn:>8} {bn / an:5.2f} {ac:7.0f} {bc:7.0f} "
              f"{bc / ac:5.2f} {better:>6} {worse:>5} {fc:8.0f} {fc / ac:6.2f}")

    print("\nThe ratio B/A by node (nodes), against the node's relative gap and its subtree under the rule:")
    for d in (1, 2):
        g = [r for r in uniq if r["depth"] == d]
        for inst in ("nug30", "tho30", "all"):
            h = [r for r in g if inst == "all" or r["inst"] == inst]
            if len(h) < 3:
                continue
            rat = [r["b_nodes"] / r["a_nodes"] for r in h]
            gap = [r["relgap"] for r in h]
            size = [r["a_nodes"] for r in h]
            lo, hi = min(gap), max(gap)
            print(f"  depth {d} {inst:5} n={len(h):2}: gap {lo:.3f}-{hi:.3f}; Spearman(gap, B/A) {spearman(gap, rat):+.2f}, "
                  f"Spearman(A size, B/A) {spearman(size, rat):+.2f}, Spearman(gap, A size) {spearman(gap, size):+.2f}")
    # the gain by thirds of gap within depth
    print("\nWork-weighted B/A (nodes) by gap tercile within each depth and instance:")
    for d in (1, 2):
        for inst in ("nug30", "tho30"):
            h = sorted([r for r in uniq if r["depth"] == d and r["inst"] == inst], key=lambda r: r["relgap"])
            if len(h) < 6:
                continue
            k = len(h)
            parts = [h[: k // 3], h[k // 3: 2 * k // 3], h[2 * k // 3:]]
            out = []
            for p in parts:
                an, bn = sum(r["a_nodes"] for r in p), sum(r["b_nodes"] for r in p)
                out.append(f"{p[0]['relgap']:.3f}-{p[-1]['relgap']:.3f}: {bn / an:.2f} ({len(p)})")
            print(f"  depth {d} {inst}: " + "; ".join(out))

    print("\nOther measured pairs (OTHER in this file):")
    print(f"{'study':22} {'n':>3} {'d':>2} {'node':12} {'base':>8} {'SB':>8} {'SB/base':>7}  base rule; source")
    for st, n, d, rg, node, a, b, unit, rule, src in OTHER:
        print(f"{st:22} {n:>3} {d:>2} {node:12} {a:8.2f} {b:8.2f} {b / a:7.2f}  {unit}, {rule}; {src}")
    w = [o for o in OTHER if o[0].startswith("wil50")]
    print(f"  wil50 d2, the four: {sum(o[6] for o in w):.2f} / {sum(o[5] for o in w):.2f} = "
          f"{sum(o[6] for o in w) / sum(o[5] for o in w):.2f} (children alone)")


if __name__ == "__main__":
    main()
