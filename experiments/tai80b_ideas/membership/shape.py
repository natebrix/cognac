"""One line per branched node of a membership-tree log: python3 shape.py FILE.jsonl"""
import json
import sys
rows = [json.loads(l) for l in open(sys.argv[1])]
nodes = [r for r in rows if "id" in r]
cut = float(sys.argv[2]) if len(sys.argv) > 2 else rows[-1]["summary"]["cutoff"]
kids = {}
for r in nodes:
    kids.setdefault(r["parent"], []).append(r)
for r in nodes:
    if r["id"] in kids:
        ks = kids[r["id"]]
        print(f"d{r['depth']} id{r['id']} m{r['m']} gap {(cut - r['lb']) / cut * 100:.3f}% -> fac {ks[0]['fac']} parts "
              f"{[k['part'] for k in ks]} {''.join(k['fate'][0] for k in ks)} gaps "
              f"{[round((cut - k['lb']) / cut * 100, 3) for k in ks if k['fate'] == 'open']} cpu {sum(k.get('cpu', 0) for k in ks):.1f}")
