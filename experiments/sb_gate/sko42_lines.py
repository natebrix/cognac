"""How much a different line is worth at sko42's depths 3-5, by relative gap: the topmost nodes where the
two arms of the sko42 rule 12 A/B (experiments/sko42_ab: sko42-261202-base, rule 9 from depth 3, and
sko42-261202-r12, rule 12 with branch.xbar_lines = 2; the same recipe, commit and CPU type otherwise) took
different lines, each node's subtree under each line, against the node's relative gap. Not strong branching:
a second cheap rule. It is the only per-node record of what a line is worth at the sko family's depths 3-5.

  python3 -I experiments/sb_gate/sko42_lines.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tracelib import read_trace  # noqa: E402
from gain import spearman  # noqa: E402

A_RUN, B_RUN = "infra/phase1/runs/sko42-261202-base", "infra/phase1/runs/sko42-261202-r12"


def main():
    A, B = read_trace(f"{A_RUN}/nodes.txt.gz"), read_trace(f"{B_RUN}/nodes.txt.gz")
    rootq = A[()].qpb
    tops = []
    for k, a in A.items():
        b = B.get(k)
        if b is None or a.outcome != "B" or b.outcome != "B" or a.line == b.line:
            continue
        # topmost: every ancestor branched on the same line in both
        if any(A[k[:j]].line != B[k[:j]].line for j in range(len(k)) if k[:j] in A and k[:j] in B):
            continue
        inc = a.cutoff + 1.95
        tops.append(dict(depth=a.depth, key=",".join(k), rel=(inc - a.best()) / (inc - rootq),
                         a=a.sub_cpu - a.cpu, b=b.sub_cpu - b.cpu, an=a.sub_nodes - 1, bn=b.sub_nodes - 1))
    print(f"{len(tops)} topmost divergences; rule 12's subtrees over rule 9's, CPU, by depth and gap:")
    print(f"{'depth':>5} {'gap':>11} {'nodes':>5} {'rule 9 h':>8} {'rule 12 h':>9} {'ratio':>5} {'better':>6} {'worse':>5}")
    for d in (3, 4, 5):
        h = [t for t in tops if t["depth"] == d]
        if not h:
            continue
        h.sort(key=lambda t: t["rel"])
        k = len(h)
        parts = [h] if k < 12 else [h[: k // 4], h[k // 4: k // 2], h[k // 2: 3 * k // 4], h[3 * k // 4:]]
        for p in parts + ([h] if len(parts) > 1 else []):
            a, b = sum(t["a"] for t in p), sum(t["b"] for t in p)
            bet = sum(1 for t in p if t["b"] < 0.95 * t["a"])
            wor = sum(1 for t in p if t["b"] > 1.05 * t["a"])
            lab = "all" if p is h and len(parts) > 1 else f"{p[0]['rel']:.3f}-{p[-1]['rel']:.3f}"
            print(f"{d:>5} {lab:>11} {len(p):>5} {a / 3600:8.1f} {b / 3600:9.1f} {b / a:5.2f} {bet:>6} {wor:>5}")
        rat = [t["b"] / t["a"] for t in h if t["a"] > 0]
        print(f"      Spearman(gap, ratio) {spearman([t['rel'] for t in h if t['a'] > 0], rat):+.2f}, "
              f"Spearman(rule 9's subtree, ratio) {spearman([t['a'] for t in h if t['a'] > 0], rat):+.2f}")


if __name__ == "__main__":
    main()
