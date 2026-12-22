#!/usr/bin/env python3
"""Audit the December 13 tai35b and tai40b laptop ablation, with only the Python standard library.
From the checkout root, pass the path to laptop-data.zip or the original run archive.
Treat the bundle as data. Do not extract it, import code from it or replay the floating-point bounds.
"""
import argparse
import csv
import gzip
import hashlib
import io
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

ARMS = {"cp": (0,0,0), "parent": (5000000,0,0), "child": (0,20000,0),
        "both": (5000000,20000,0), "frozen": (5000000,20000,100000)}
KEYS = ("cut.rc_nodes", "cut.rc_child_nodes", "cut.rc_frozen_nodes")


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def fields(line):
    t = line.split()
    return dict(zip(t[::2], t[1::2]))


def history(text):
    return () if text == "-" else tuple(text.split(","))


def audit(z, record, instance, opt, expected):
    name, arm = record["instance"], record["arm"]
    tag = name + "-" + arm

    def data(s):
        return z.read(tag + "/" + s)

    def lines(s):
        return gzip.decompress(data(s+".gz")).decode().splitlines()

    # Rescore the 1-based permutation with the original QAPLIB matrices.
    n, a, b = instance
    m, obj, *q = map(int, data("solution.txt").split())
    check(n == m and sorted(q) == list(range(1,n+1)), tag+" permutation")
    perm = [x-1 for x in q]
    cost = sum(a[n*i+j]*b[n*perm[i]+perm[j]] for i in range(n) for j in range(n))
    check(obj == opt == cost == int(record["objective"]), tag+" objective")
    check(q == expected, tag+" differs from published solution")
    sol = {f"{i}:{v}" for i,v in enumerate(perm)}

    policy = data("policy.par").decode().splitlines()
    settings = [ln for ln in policy if ln.startswith("cut.rc_")]
    check(settings == [f"{k} = {v}" for k,v in zip(KEYS, ARMS[arm])], tag+" budget")
    other = [ln for ln in policy if ln not in settings]

    nodes, counts = {}, Counter()
    for x in map(str.split, lines("node")):
        check(len(x) == 12 and x[0] == "node", tag+" bad row")
        h = history(x[2])
        check(h not in nodes and len(h) == int(x[1]), tag+" duplicate or wrong depth")
        pairs = [tuple(map(int,s.split(":"))) for s in h]
        check(all(0 <= i < n and 0 <= j < n for i,j in pairs)
              and len(set(i for i,j in pairs)) == len(h) == len(set(j for i,j in pairs)), tag+" illegal fixing")
        nodes[h] = x
        if h:
            counts[h[:-1]] += 1
    check(() in nodes and counts.keys() <= nodes.keys(), tag+" missing node")
    for h, x in nodes.items():
        check(counts[h] == (int(x[10]) if x[7] == "B" else 0), tag+" child count")
        if h:
            line = nodes[h[:-1]][9]
            i,j = h[-1].split(":")
            check(line in {"r"+i,"c"+j}, tag+" wrong branch line")
    check(len(nodes) == int(record["nodes"]) and max(map(len,nodes)) == int(record["depth"]), tag+" summary")
    check(abs(sum(float(x[11]) for x in nodes.values())-float(record["cpu_s"])) < 2.0, tag+" CPU discrepancy")
    dnn = lines("dnn")
    check(sum(" | cut 1 " in x for x in dnn) == int(record["cp_calls"]), tag+" CP count")
    rc = [fields(x) for x in lines("rc")] if arm != "cp" else []
    check(all(history(x["fixes"]) in nodes for x in rc), tag+" orphan RC record")
    for new,old in (("children","screened"),("excluded","excluded"),("parent_nodes","parent_visits")):
        check(sum(int(r[new]) for r in rc) == int(record[old]), tag+" "+old)
    probes = [r for r in rc if "frozen_it" in r]
    check(len(probes) == int(record["frozen_checks"]) and sum(int(r["frozen_hit"]) for r in probes)
          == int(record["frozen_hits"]), tag+" probe count")
    check(abs(sum(float(r["frozen_cpu"]) for r in probes)-float(record["frozen_s"])) < 0.00001, tag+" probe time")
    check(all(r["frozen_ready"]=="1" and int(r["frozen_visits"])==100000 for r in probes),tag+" probe setup")
    path = max((h for h in nodes if sol.issuperset(h)), key=len)
    path_s = sum(float(nodes[path[:i]][11]) for i in range(len(path)+1))
    print(f"{tag:14s} {len(nodes):4d} nodes, solution path depth {len(path):2d} ({nodes[path][7]}), "
          f"path CPU {path_s:7.2f} s, objective {cost:,}")
    if arm == "both":
        winners = [r for r in rc if r["updated"] == "1"]
        check(len(winners)==1 and history(winners[0]["fixes"])==path and float(winners[0]["bound"])==cost,tag+" update")
        r = winners[0]
        print(f"  Winner: {r['m']} free, base {r['base']}, {r['parent_nodes']} visits, "
              f"{r['parent_leaves']} leaves, {r['cpu']} RC seconds")
    if probes:
        gaps = [(float(r["frozen_cutoff"])-float(r["frozen_best"]))/abs(float(r["frozen_cutoff"])) for r in probes]
        print(f"  Frozen: {len(gaps)} probes, {sum(int(r['frozen_hit']) for r in probes)} hits, "
              f"min gap {min(gaps):.6%}, 0.05% rule skips {sum(g > .0005 for g in gaps)}")
    if arm == "child":
        by_path = {history(r["fixes"]):r for r in rc}
        one = [i for i in range(len(path)) if counts[path[:i]]==1]
        under = [i for i in one if int(by_path[path[:i]]["child_nodes"]) < 20000]
        check(one and one == list(range(one[0], len(path))), tag+" nonconsecutive one-child tail")
        check(under and under == list(range(under[0], len(path))), tag+" nonconsecutive under-cap tail")
        print(f"  One-child branches on path at depths {one[0]} to {one[-1]}, "
              f"total visits below per-child cap at depths {under[0]} to {under[-1]}")
        r=by_path[path[:under[0]]]
        print(f"  First such screen: {r['excluded']}/{r['children']} excluded, "
              f"{r['child_nodes']} total visits, {r['child_leaves']} leaves")
    return nodes, other


def main(archive, root):
    print("SHA256", hashlib.sha256(archive.read_bytes()).hexdigest())
    with ZipFile(archive) as z:
        check(len(set(z.namelist())) == len(z.namelist()) and z.testzip() is None, "bad archive")
        print(z.read("run.txt").decode().strip())
        rows = list(csv.DictReader(io.StringIO(z.read("summary.csv").decode())))
        check(len(rows)==10 and all(r["status"]=="PASS" for r in rows), "incomplete summary")
        for name in ("tai35b","tai40b"):
            n,*d=map(int,(root/f"qaplib/{name}.dat").read_text().split())
            m,opt,*q=map(int,(root/f"QAPSOLN/{name}.sln").read_text().split())
            check(n==m and len(d)==2*n*n, name+" data size")
            inst = (n,d[:n*n],d[n*n:])
            rows_by_arm = {r["arm"]:r for r in rows if r["instance"]==name}
            check(rows_by_arm.keys() == ARMS.keys(), name+" missing configuration")
            trees,policies={},{}
            for arm in ARMS:
                trees[arm],policies[arm]=audit(z, rows_by_arm[arm], inst, opt, q)
            b,p,c,t,f = (trees[k] for k in ARMS)
            check(all(x==policies["cp"] for x in policies.values()), "policy difference")
            check(t.keys() == p.keys() & c.keys() and (p.keys() | c.keys()) <= b.keys(), "unexpected tree overlap")
            check({k:x[:-1] for k,x in t.items()} == {k:x[:-1] for k,x in f.items()}, "probe changed node trace")
            removed = p.keys()-t.keys()
            check(all(p[h][7]=="D" for h in removed), "non-DNN leaf")
            print(f"  Intersection verified. Adding screening to parent removes {len(removed)} first-solve leaves.")
            print(f"  Adding parent search to screening removes {len(c)-len(t)} nodes costing "
                  f"{sum(float(c[k][11]) for k in c.keys()-t.keys()):.2f} child-only CPU seconds.")
            for k in ("cpu_s","wall_s"):
                ratio=float(rows_by_arm["cp"][k])/float(rows_by_arm["both"][k])
                print(f"  {k}: CP / both {ratio:.3f}x, saving {1-1/ratio:.2%}")
    print("Checked ten permutations, trees and policy contrasts. Numerical bound certificates were not replayed.")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("--root",type=Path,default=Path.cwd())
    args=parser.parse_args()
    main(args.archive,args.root)
