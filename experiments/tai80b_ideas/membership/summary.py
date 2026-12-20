"""Totals of a membership-tree log (mtree.py) or of a bnbdrv run (node trace + DNN trace),
in the same terms: nodes bounded, nodes branched, DNN iterations, CPU seconds.

  python3 summary.py tree FILE.jsonl ...     python3 summary.py base DIR ..."""
import json
import re
import sys


def tree(path):
    rows = [json.loads(l) for l in open(path)]
    nodes = [r for r in rows if "id" in r]
    parents = {r["parent"] for r in nodes}
    s = rows[-1].get("summary", {})
    cut = s.get("cutoff")
    openn = [r for r in nodes if r["fate"] == "open" and r["id"] not in parents]
    bounded = [r for r in nodes if "cpu" in r]
    out = dict(file=path.split("/")[-1], nodes=len(bounded) + sum(r["fate"] == "exact" for r in nodes),
               dnn_nodes=len(bounded), branched=len(parents) - 1,
               iters=sum(r["iters"] for r in bounded), cpu=round(sum(r["cpu"] for r in bounded), 1),
               max_depth=max(r["depth"] for r in nodes), open=len(openn), complete=not s.get("stopped", True))
    if openn and cut:
        g = sorted(100 * (cut - r["lb"]) / cut for r in openn)
        out["open_gap_pct"] = dict(min=round(g[0], 4), median=round(g[len(g) // 2], 4), max=round(g[-1], 4))
    return out


def base(d):
    nodes = [l.split() for l in open(f"{d}/trace") if l.startswith("node")]
    fates = {}
    for t in nodes:
        fates[t[7]] = fates.get(t[7], 0) + 1
    its = dn = 0
    for l in open(f"{d}/dnn"):
        dn += 1
        its += sum(int(x) for x in re.findall(r" iters (\d+)", l))
    return dict(dir=d.rstrip("/").split("/")[-1], nodes=len(nodes), dnn_nodes=dn, branched=fates.get("B", 0), fates=fates,
                iters=its, cpu=round(sum(float(t[-1]) for t in nodes), 1), max_depth=max(int(t[1]) for t in nodes))


if __name__ == "__main__":
    for f in sys.argv[2:]:
        print(json.dumps((tree if sys.argv[1] == "tree" else base)(f)))
