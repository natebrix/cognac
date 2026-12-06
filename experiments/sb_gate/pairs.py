"""Measured pairs: a node's subtree under the rule's line against the same node's subtree under the line DNN
strong branching (the lookahead of the Nov 21-22 branching lab) chose, from two whole trees that differ only
there. Writes pairs.tsv and prints a summary.

The trees (experiments/branching_lab/root and grid on claude/cool-babbage-ilnogj, nug30 and tho30, n = 30, the
nug30 record recipe: rule 9, no cut phase): a baseline A and a run B with the lookahead (QAP_LA=4:150, four rows
and four columns by marginal score, 150 warm iterations a child, the plain sum of shortfalls) at one more depth.
Every node above the fired depth is the same in both; at the fired depth the line may differ, and the subtree
below it is that line's. The lookahead's own CPU is in the fired node's trace line (B's cpu column), and
`dnn-la:` lines of B's la.log give it exactly.

  python3 -I experiments/sb_gate/pairs.py            # from the repository root
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tracelib import LAB, read_trace, text_lines  # noqa: E402

ROOT = "experiments/branching_lab/root/runs"
GRID = "experiments/branching_lab/grid/runs"


def g(path):
    return f"git:{LAB}:{path}"


# (instance, root row, depth fired, A, B, the objective's step)
SETS = [
    ("nug30", "r0", 1, f"{ROOT}/nug30_prod_tr", f"{ROOT}/nug30_d1_sum", 2),
    ("nug30", "r0", 1, f"{ROOT}/nug30_prod_tr", f"{ROOT}/nug30_d1_exp", 2),
    ("nug30", "r23", 1, f"{ROOT}/nug30_r23_tr", f"{ROOT}/nug30_r23_d1_sum", 2),
    ("tho30", "r5", 1, f"{GRID}/tho30_prod", f"{ROOT}/tho30_d1_sum", 2),
    ("tho30", "r5", 1, f"{GRID}/tho30_prod", f"{ROOT}/tho30_d1_exp", 2),
    ("tho30", "r4", 1, f"{ROOT}/tho30_r4_tr", f"{ROOT}/tho30_r4_d1_sum", 2),
    ("nug30", "r0", 2, f"{ROOT}/nug30_d1_sum", f"{ROOT}/nug30_d2_gate", 2),
    ("nug30", "r23", 2, f"{ROOT}/nug30_r23_d1_sum", f"{ROOT}/nug30_r23_d2_gate", 2),
    ("tho30", "r5", 2, f"{ROOT}/tho30_d1_sum", f"{ROOT}/tho30_d2_gate", 2),
]

LA = re.compile(r"depth (\d+) fixes ([\d: ]+?) \| chose (\S+) score \S+ open \d+; (\d+) solves.*?([\d.]+) CPU s")


def firings(src):
    out = {}
    for ln in text_lines(src):
        m = LA.search(ln)
        if m:
            key = tuple(m.group(2).split())
            out[key] = dict(depth=int(m.group(1)), line=m.group(3), solves=int(m.group(4)), cpu=float(m.group(5)))
    return out


def main():
    rows = []
    cache = {}

    def trace(run):
        if run not in cache:
            cache[run] = read_trace(g(f"{run}/nodes.txt.gz"))
        return cache[run]

    for inst, row, d, a_run, b_run, step in SETS:
        A, B = trace(a_run), trace(b_run)
        fired = {k: v for k, v in firings(g(f"{b_run}/la.log")).items() if v["depth"] == d}
        root = A[()]
        a_by, b_by = {frozenset(k): n for k, n in A.items()}, {frozenset(k): n for k, n in B.items()}
        for key, f in sorted(fired.items()):
            a, b = a_by.get(frozenset(key)), b_by.get(frozenset(key))
            if a is None or b is None:
                print(f"missing {inst} {key} in {'A' if a is None else 'B'}", file=sys.stderr)
                continue
            inc = b.cutoff + step - 0.05
            rel = (inc - b.best()) / (inc - root.qpb)
            a_sub_n, a_sub_c = a.sub_nodes - 1, a.sub_cpu - a.cpu
            b_sub_n, b_sub_c = b.sub_nodes - 1, b.sub_cpu - b.cpu
            rows.append(dict(
                inst=inst, root=row, depth=d, base=os.path.basename(a_run), arm=os.path.basename(b_run),
                node=",".join(b.fixes) if b else ",".join(key), short=inc - b.best(), relgap=rel, line_a=a.line, line_b=b.line,
                la_line=f["line"], changed=int(a.line != b.line), a_nodes=a_sub_n, b_nodes=b_sub_n,
                a_cpu=a_sub_c, b_cpu=b_sub_c, fire_cpu=f["cpu"], solves=f["solves"],
                node_cpu=a.cpu))
    cols = ["inst", "root", "depth", "base", "arm", "node", "short", "relgap", "line_a", "line_b", "la_line",
            "changed", "a_nodes", "b_nodes", "a_cpu", "b_cpu", "fire_cpu", "solves", "node_cpu"]
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "pairs.tsv"), "w") as f:
        f.write("\t".join(cols) + "\n")
        for r in rows:
            f.write("\t".join(f"{r[c]:.4f}" if isinstance(r[c], float) else str(r[c]) for c in cols) + "\n")

    print(f"{'set':34} {'node':12} {'d':>1} {'short':>7} {'gap':>6} {'rule':>5} {'sb':>5} "
          f"{'A nodes':>8} {'B nodes':>8} {'B/A n':>6} {'A cpu':>8} {'B cpu':>8} {'B/A c':>6} {'fire s':>7}")
    for r in rows:
        rn = r["b_nodes"] / r["a_nodes"] if r["a_nodes"] else float("nan")
        rc = r["b_cpu"] / r["a_cpu"] if r["a_cpu"] else float("nan")
        print(f"{r['inst'] + ' ' + r['root'] + ' ' + r['arm']:34} {r['node']:12} {r['depth']:>1} {r['short']:7.1f} "
              f"{r['relgap']:6.3f} {r['line_a']:>5} {r['line_b']:>5} {r['a_nodes']:8d} {r['b_nodes']:8d} {rn:6.2f} "
              f"{r['a_cpu']:8.0f} {r['b_cpu']:8.0f} {rc:6.2f} {r['fire_cpu']:7.0f}")


if __name__ == "__main__":
    main()
