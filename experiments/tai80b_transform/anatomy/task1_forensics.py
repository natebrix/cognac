#!/usr/bin/env python3
"""Task 1: Deep Forensics of tai80b-depth2 + Cluster Anatomy of tai*b (pure Python)."""

import gzip
import json
import math
import re
import statistics
from collections import defaultdict, Counter
from pathlib import Path

REPO = Path("/home/antigravity/natebrix/cognac")


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def median(xs):
    return statistics.median(xs) if xs else 0.0


def percentile(xs, p):
    if not xs:
        return 0.0
    s = sorted(xs)
    k = (len(s) - 1) * (p / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return float(s[int(k)])
    return s[f] * (c - k) + s[c] * (k - f)


def corrcoef(xs, ys):
    mx, my = mean(xs), mean(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    dy = math.sqrt(sum((y - my) ** 2 for y in ys))
    return num / (dx * dy) if dx > 0 and dy > 0 else 0.0


def load_qap(name: str):
    dat_path = REPO / "qaplib" / f"{name}.dat"
    tokens = dat_path.read_text().split()
    n = int(tokens[0])
    vals = [int(x) for x in tokens[1:1 + 2 * n * n]]
    A = [vals[i * n:(i + 1) * n] for i in range(n)]
    B = [vals[n * n + i * n:n * n + (i + 1) * n] for i in range(n)]
    sln_path = REPO / "QAPSOLN" / f"{name}.sln"
    sln_tokens = sln_path.read_text().split()
    n2 = int(sln_tokens[0])
    assert n2 == n
    opt = int(sln_tokens[1])
    p = [int(x) - 1 for x in sln_tokens[2:2 + n]]
    obj_ab = sum(A[i][j] * B[p[i]][p[j]] for i in range(n) for j in range(n))
    obj_ba = sum(A[p[i]][p[j]] * B[i][j] for i in range(n) for j in range(n))
    conv = "A[i,j]*B[p[i],p[j]]" if obj_ab == opt else (
        "A[p[i],p[j]]*B[i,j]" if obj_ba == opt else f"MISMATCH({obj_ab},{obj_ba})")
    return n, A, B, opt, p, conv


def mst_edges(A):
    n = len(A)
    in_tree = [False] * n
    in_tree[0] = True
    edges = []
    min_d = [float(A[0][v]) for v in range(n)]
    parent = [0] * n
    min_d[0] = float("inf")
    for _ in range(n - 1):
        u = min(range(n), key=lambda v: min_d[v])
        edges.append((min_d[u], parent[u], u))
        in_tree[u] = True
        min_d[u] = float("inf")
        for v in range(n):
            if not in_tree[v] and A[u][v] < min_d[v]:
                min_d[v] = float(A[u][v])
                parent[v] = u
    edges.sort()
    return edges


def clusters_at_thresh(A, thresh: float):
    n = len(A)
    visited = [False] * n
    comps = []
    for i in range(n):
        if visited[i]:
            continue
        comp = []
        q = [i]
        visited[i] = True
        while q:
            u = q.pop()
            comp.append(u)
            for v in range(n):
                if not visited[v] and A[u][v] <= thresh:
                    visited[v] = True
                    q.append(v)
        comps.append(sorted(comp))
    return comps


def analyze_all_taib():
    print("=" * 88)
    print("CLUSTER ANATOMY OF tai*b INSTANCES")
    print("=" * 88)
    for name in ["tai25b", "tai30b", "tai35b", "tai40b", "tai50b", "tai60b", "tai80b"]:
        n, A, B, opt, p, conv = load_qap(name)
        edges = mst_edges(A)
        sorted_e = [e[0] for e in edges]
        top_edges = [int(x) for x in sorted_e[-10:]]
        best_ratio = 0.0
        best_cut = 150.0
        for idx in range(len(sorted_e) - 1):
            if sorted_e[idx] >= 20 and sorted_e[idx + 1] > sorted_e[idx]:
                r = sorted_e[idx + 1] / sorted_e[idx]
                if r > best_ratio:
                    best_ratio = r
                    best_cut = 0.5 * (sorted_e[idx] + sorted_e[idx + 1])
        comps = clusters_at_thresh(A, best_cut)
        cid = {u: ci for ci, c in enumerate(comps) for u in c}
        max_intra = 0
        min_inter = 10**9
        for i in range(n):
            for j in range(i + 1, n):
                if cid[i] == cid[j]:
                    max_intra = max(max_intra, A[i][j])
                else:
                    min_inter = min(min_inter, A[i][j])
        b_nz = sum(1 for i in range(n) for j in range(n) if i != j and B[i][j] != 0) / (n * (n - 1))
        print(f"{name:6s} n={n:2d} opt={opt:10d} conv={conv} | cut={best_cut:5.1f} "
              f"max_intra={max_intra:3d} min_inter={min_inter:3d} | K={len(comps)} "
              f"sizes={[len(c) for c in comps]} | B_nz={b_nz:.2f}")
        for ci, c in enumerate(comps):
            rng = f"{c[0]}..{c[-1]}" if c == list(range(c[0], c[-1] + 1)) else str(c)
            other = [j for j in range(n) if cid[j] != ci]
            other_vals = [A[i][j] for i in c for j in other]
            mean_other = mean(other_vals) if other_vals else 0.0
            min_other = min(other_vals) if other_vals else 0
            intra_vals = [A[i][j] for idx_i, i in enumerate(c) for j in c[idx_i + 1:]]
            mean_intra = mean(intra_vals) if intra_vals else 0.0
            print(f"    C{ci} (sz={len(c):2d}): {rng:24s} | mean_intra={mean_intra:5.1f}, "
                  f"min_inter={min_other:4d}, mean_inter={mean_other:6.1f}")
        print(f"    MST top-10 edges: {top_edges}")


def parse_nodes_gz(path: Path):
    nodes = {}
    with gzip.open(path, "rt") as f:
        for line in f:
            parts = line.strip().split()
            if not parts or parts[0] != "node":
                continue
            nodes[parts[2]] = {
                "depth": int(parts[1]),
                "key": parts[2],
                "qpb_lb": float(parts[3]) if parts[3] != "-" else None,
                "first_lb": float(parts[4]) if parts[4] != "-" else None,
                "cut_lb": float(parts[5]) if parts[5] != "-" else None,
                "cutoff": float(parts[6]),
                "status": parts[7],
                "branch_line": parts[9] if parts[9] != "-" else None,
                "kids": int(parts[10]) if parts[10] != "-" else 0,
                "cpu": float(parts[11]),
            }
    return nodes


def parse_dnn_gz(path: Path):
    dnn = {}
    with gzip.open(path, "rt") as f:
        for line in f:
            m = re.search(r"fixes\s+([^|]+)\|", line)
            if not m:
                continue
            key = ",".join(m.group(1).strip().split())
            rec = {"key": key}
            for name, pat in [
                ("first_lb", r"first lb ([0-9.eE+-]+)"),
                ("first_primal", r"primal ([0-9.eE+-]+)"),
                ("first_iters", r"first .*? iters (\d+)"),
                ("first_cpu", r"first .*? cpu ([0-9.]+)"),
                ("cut_flag", r"\| cut (\d+)"),
                ("cut_best", r"\| cut 1 best ([0-9.eE+-]+)"),
                ("cut_rounds", r"\| cut 1 .*? rounds (\d+)"),
                ("cut_iters", r"\| cut 1 .*? iters (\d+)"),
                ("cut_cpu", r"\| cut 1 .*? cpu ([0-9.]+)"),
                ("best100", r"best100 ([0-9.eE+-]+)"),
                ("best250", r"best250 ([0-9.eE+-]+)"),
                ("best500", r"best500 ([0-9.eE+-]+)"),
                ("best750", r"best750 ([0-9.eE+-]+)"),
                ("gl100", r"gl100 ([0-9.eE+-]+)"),
                ("gl250", r"gl250 ([0-9.eE+-]+)"),
                ("gl500", r"gl500 ([0-9.eE+-]+)"),
                ("gl750", r"gl750 ([0-9.eE+-]+)"),
                ("fathomed", r"fathomed (\d+)"),
                ("pool_out", r"pool_out (\d+)"),
            ]:
                mm = re.search(pat, line)
                if mm:
                    val = mm.group(1)
                    rec[name] = int(val) if name in ("first_iters", "cut_flag", "cut_rounds", "cut_iters", "fathomed", "pool_out") else float(val)
            dnn[key] = rec
    return dnn


def forensics_tai80b():
    print("\n" + "=" * 88)
    print("TASK 1: DEEP FORENSICS OF tai80b-depth2")
    print("=" * 88)
    n, A, B, opt, p, conv = load_qap("tai80b")
    print(f"tai80b: n={n}, opt={opt}, conv={conv}")

    # Check tai80b clusters at thresh 150 (note let's also see MST edges around 150)
    comps = clusters_at_thresh(A, 150.0)
    row_to_cluster = {u: ci for ci, c in enumerate(comps) for u in c}
    K = len(comps)
    print(f"\ntai80b clusters (thresh=150, K={K}):")
    for ci, c in enumerate(comps):
        rng = f"{c[0]}..{c[-1]}" if c == list(range(c[0], c[-1] + 1)) else str(c)
        print(f"  C{ci} (size {len(c):2d}): {rng}")

    print("\nCluster-to-cluster min/mean distance matrix:")
    for a in range(K):
        row_s = []
        for b in range(K):
            if a == b:
                mx = max(A[i][j] for i in comps[a] for j in comps[a])
                row_s.append(f"[{mx:3d}]    ")
            else:
                vals = [A[i][j] for i in comps[a] for j in comps[b]]
                row_s.append(f"{min(vals):4d}/{mean(vals):4.0f}")
        print(f"  C{a} ({len(comps[a]):2d}): " + "  ".join(row_s))

    # Map facility -> location in tai80b.sln
    # conv check: if A[i,j]*B[p[i],p[j]], then row i of A gets col p[i] of B
    inv_p = [0] * n
    for r_idx, f_idx in enumerate(p):
        inv_p[f_idx] = r_idx

    # Wait: verify solver's A vs B mapping! Let's check QAPSOLN/tai80b.sln vs fix 6:c
    # In tai80b.sln: p[6] = 0 (1-indexed 1). Does row 6 in bnbdrv correspond to A[6,:] and col c to B[c,:]?
    print(f"\nIn tai80b.sln (0-indexed): p[6]={p[6]}, p[9]={p[9]}, p[11]={p[11]}, p[75]={p[75]}")
    a_sum = [sum(A[i]) + sum(A[j][i] for j in range(n)) for i in range(n)]
    b_sum = [sum(B[i]) + sum(B[j][i] for j in range(n)) for i in range(n)]
    top_a = sorted(range(n), key=lambda i: -a_sum[i])[:10]
    top_b = sorted(range(n), key=lambda i: -b_sum[i])[:10]
    print(f"Top-10 rows by A-sum: {top_a} (clusters {[row_to_cluster[i] for i in top_a]})")
    print(f"Top-10 cols by B-sum: {top_b} (sln-row clusters {[row_to_cluster[inv_p[c]] for c in top_b]})")
    # Also check B-sum by sln cluster!
    print("Mean B-flow sum per facility grouped by their tai80b.sln cluster:")
    for ci in range(K):
        facs = [p[r] for r in comps[ci]]
        print(f"  C{ci} (sz={len(comps[ci]):2d}): mean B-sum={mean([b_sum[f] for f in facs]):9.1f}, "
              f"min={min(b_sum[f] for f in facs):7d}, max={max(b_sum[f] for f in facs):7d}")

    # Load run data
    run_dir = REPO / "infra/phase1/runs/tai80b-depth2"
    sample = json.loads((run_dir / "sample.json").read_text())
    nodes_map = parse_nodes_gz(run_dir / "nodes.txt.gz")
    dnn_map = parse_dnn_gz(run_dir / "dnn.txt.gz")

    sampled_by_parent = defaultdict(list)
    for sn in sample["nodes"]:
        pkey = sn["key"].split(",")[0]
        rec = dict(sn)
        rec.update(nodes_map[sn["key"]])
        rec["dnn"] = dnn_map.get(sn["key"], {})
        sampled_by_parent[pkey].append(rec)

    tot_N = 0
    tot_known = 0
    tot_branched = 0.0
    tot_kids = 0.0
    tot_cpu_s = 0.0
    tot_d = 0.0
    tot_c = 0.0
    parent_rows = []
    cutoff = 818415043.05

    for par in sample["parents"]:
        pkey = par["key"]
        r1, c1 = map(int, pkey.split(":"))
        line1 = par["line"]
        line1_row = int(line1[1:])
        gap1 = par["gap"]
        N = par["generated"]
        known = par["known"]
        samps = sampled_by_parent[pkey]

        k_br = sum(1 for k in known if k["outcome"] == "B")
        k_d = sum(1 for k in known if k["outcome"] == "D")
        k_c = sum(1 for k in known if k["outcome"] == "C")
        k_kids = sum(k["kids"] for k in known)
        k_cpu = sum(k["cpu"] for k in known)

        s_br = sum(s["w"] for s in samps if s["status"] == "B")
        s_d = sum(s["w"] for s in samps if s["status"] == "D")
        s_c = sum(s["w"] for s in samps if s["status"] == "C")
        s_kids = sum(s["w"] * s["kids"] for s in samps)
        s_cpu = sum(s["w"] * s["cpu"] for s in samps)

        est_br = k_br + s_br
        est_kids = k_kids + s_kids
        est_cpu = k_cpu + s_cpu
        est_d = k_d + s_d
        est_c = k_c + s_c

        tot_N += N
        tot_known += len(known)
        tot_branched += est_br
        tot_kids += est_kids
        tot_cpu_s += est_cpu
        tot_d += est_d
        tot_c += est_c

        sln_row_of_c1 = inv_p[c1]
        sln_cl_of_c1 = row_to_cluster[sln_row_of_c1]

        parent_rows.append({
            "key": pkey,
            "r1": r1,
            "c1": c1,
            "sln_row_c1": sln_row_of_c1,
            "sln_cl_c1": sln_cl_of_c1,
            "c1_bsum": b_sum[c1],
            "line1": line1,
            "line1_row": line1_row,
            "line1_cl": row_to_cluster[line1_row],
            "gap1": gap1,
            "N": N,
            "n_known": len(known),
            "n_samp": len(samps),
            "est_br": est_br,
            "est_d": est_d,
            "est_c": est_c,
            "est_kids": est_kids,
            "est_cpu_h": est_cpu / 3600.0,
            "samps": samps,
            "known": known,
        })

    tot_cpu_h = tot_cpu_s / 3600.0
    print(f"\nEstimator verification (vs depth2.txt: N=5457, br=2034.0, kids=142912.0, cpu=6276.8 h):")
    print(f"  Reproduced: N={tot_N}, known={tot_known}, br={tot_branched:.1f} ({100*tot_branched/tot_N:.2f}%), "
          f"D={tot_d:.1f}, C={tot_c:.1f}, kids={tot_kids:.1f}, cpu={tot_cpu_h:.1f} h")

    known_outcomes = Counter()
    known_cpu = 0.0
    known_kids = 0
    for par in sample["parents"]:
        for k in par["known"]:
            known_outcomes[k["outcome"]] += 1
            known_cpu += k["cpu"]
            known_kids += k["kids"]
    print(f"  433 known nodes breakdown: {dict(known_outcomes)}, total kids={known_kids}, total cpu={known_cpu/3600:.2f} h")

    # 1A. Breakdown by depth-1 branching row (r9, r11, r75) & cluster
    print("\n--- 1A. BREAKDOWN BY DEPTH-1 BRANCHING ROW & CLUSTER ---")
    by_line1 = defaultdict(list)
    for pr in parent_rows:
        by_line1[(pr["line1"], f"C{pr['line1_cl']}")].append(pr)
    print(f"{'d1_row':7s} {'cl':4s} {'#par':4s} {'N_d2':5s} {'avg_d1gap':10s} {'est_br':7s} {'br%':7s} {'est_kids':9s} {'kids/br':7s} {'est_cpu_h':9s} {'cpu%':6s} {'kids%':6s} {'samp_B_exit_gap':16s}")
    for (l1, cl), prs in sorted(by_line1.items()):
        n_par = len(prs)
        n_d2 = sum(x["N"] for x in prs)
        avg_gap = mean([x["gap1"] for x in prs])
        e_br = sum(x["est_br"] for x in prs)
        e_kids = sum(x["est_kids"] for x in prs)
        e_cpu = sum(x["est_cpu_h"] for x in prs)
        b_gaps = [cutoff - s["cut_lb"] for x in prs for s in x["samps"] if s["status"] == "B" and s["cut_lb"] is not None]
        avg_bgap = mean(b_gaps)
        print(f"{l1:7s} {cl:4s} {n_par:4d} {n_d2:5d} {avg_gap/1e6:9.2f}M {e_br:7.1f} {100*e_br/n_d2:6.2f}% "
              f"{e_kids:9.1f} {e_kids/max(e_br,1e-9):7.1f} {e_cpu:9.1f} {100*e_cpu/tot_cpu_h:5.1f}% "
              f"{100*e_kids/tot_kids:5.1f}% {avg_bgap/1e6:7.2f}M (n={len(b_gaps)})")

    # Control for d1 gap! Compare C1 (r9/r11) vs C6 (r75) within gap bands!
    print("\n  Controlled by d1_gap band (C1={r9,r11} vs C6={r75}):")
    for lo, hi, lbl in [(0, 5e6, "<5M"), (5e6, 10e6, "5M-10M"), (10e6, 20e6, ">=10M")]:
        print(f"    Band {lbl}:")
        for cl_id, cl_lbl in [(1, "C1(r9/r11)"), (6, "C6(r75)   ")]:
            prs = [x for x in parent_rows if x["line1_cl"] == cl_id and lo <= x["gap1"] < hi]
            if not prs:
                continue
            n_d2 = sum(x["N"] for x in prs)
            e_br = sum(x["est_br"] for x in prs)
            e_kids = sum(x["est_kids"] for x in prs)
            e_cpu = sum(x["est_cpu_h"] for x in prs)
            b_gaps = [cutoff - s["cut_lb"] for x in prs for s in x["samps"] if s["status"] == "B" and s["cut_lb"] is not None]
            print(f"      {cl_lbl}: {len(prs):2d} par, avg_d1gap={mean([x['gap1'] for x in prs])/1e6:5.2f}M, "
                  f"br={e_br:6.1f} ({100*e_br/n_d2:5.1f}%), kids={e_kids:8.1f}, cpu={e_cpu:6.1f}h, "
                  f"B_exit_gap={mean(b_gaps)/1e6 if b_gaps else 0:5.2f}M (n={len(b_gaps)})")

    # 1B. Breakdown by depth-2 branching row & cluster
    print("\n--- 1B. BREAKDOWN BY DEPTH-2 BRANCHING ROW & CLUSTER (107 sampled B nodes) ---")
    b_nodes = [s for pr in parent_rows for s in pr["samps"] if s["status"] == "B"]
    by_line2 = defaultdict(list)
    for s in b_nodes:
        bl = s["branch_line"]
        bl_row = int(bl[1:]) if bl and bl[0] == "r" else -1
        bl_cl = f"C{row_to_cluster[bl_row]}" if bl_row >= 0 else f"col({bl})"
        by_line2[(bl, bl_cl)].append(s)
    print(f"{'d2_line':8s} {'cl':6s} {'cnt':4s} {'wt_br':8s} {'wt_kids':10s} {'avg_kids':9s} {'avg_exit_gap':13s} {'avg_cpu_s':10s} {'wt_cpu_h':9s}")
    for (bl, cl), ss in sorted(by_line2.items(), key=lambda kv: -sum(x["w"] for x in kv[1])):
        wt_br = sum(x["w"] for x in ss)
        wt_kids = sum(x["w"] * x["kids"] for x in ss)
        wt_cpu = sum(x["w"] * x["cpu"] for x in ss) / 3600.0
        avg_kids = mean([x["kids"] for x in ss])
        avg_gap = mean([cutoff - x["cut_lb"] for x in ss])
        avg_cpu = mean([x["cpu"] for x in ss])
        print(f"{str(bl):8s} {cl:6s} {len(ss):4d} {wt_br:8.1f} {wt_kids:10.1f} {avg_kids:9.1f} "
              f"{avg_gap/1e6:11.2f}M {avg_cpu:10.1f} {wt_cpu:9.1f}")

    print("\n  Transition matrix d1_line -> d2_line (count / weighted_br / weighted_kids):")
    trans = defaultdict(lambda: [0, 0.0, 0.0])
    for pr in parent_rows:
        for s in pr["samps"]:
            if s["status"] == "B":
                k = (pr["line1"], s["branch_line"])
                trans[k][0] += 1
                trans[k][1] += s["w"]
                trans[k][2] += s["w"] * s["kids"]
    for (l1, l2), (cnt, wbr, wkids) in sorted(trans.items(), key=lambda kv: -kv[1][1]):
        c1_id = row_to_cluster[int(l1[1:])]
        c2_id = row_to_cluster[int(l2[1:])] if l2 and l2[0] == "r" else -1
        print(f"    {l1:4s} (C{c1_id}) -> {str(l2):4s} (C{c2_id}): cnt={cnt:2d}, wt_br={wbr:6.1f}, wt_kids={wkids:8.1f}")

    # 1C. Breakdown by tai80b.sln cluster of facility c1 in depth-1 fix 6:c1
    print("\n--- 1C. BREAKDOWN BY tai80b.sln CLUSTER OF FACILITY c1 IN DEPTH-1 FIX 6:c1 ---")
    surviving_c1 = {pr["c1"] for pr in parent_rows}
    fathomed_c1 = sorted(set(range(n)) - surviving_c1)
    print(f"Depth-1 fathomed facilities ({len(fathomed_c1)}/80): {fathomed_c1}")
    print(f"  Their sln clusters: {dict(Counter([f'C{row_to_cluster[inv_p[c]]}' for c in fathomed_c1]))}")
    print(f"  Their B-flow sums: {[b_sum[c] for c in fathomed_c1]} (mean={mean([b_sum[c] for c in fathomed_c1]):.0f} vs all={mean(b_sum):.0f})")

    by_sln_cl = defaultdict(list)
    for pr in parent_rows:
        by_sln_cl[pr["sln_cl_c1"]].append(pr)
    print(f"\n{'sln_cl':7s} {'sz':3s} {'surv':4s} {'fath':4s} {'N_d2':5s} {'avg_d1gap':10s} {'est_br':7s} {'br%':7s} {'est_kids':9s} {'est_cpu_h':9s} {'kids%':6s} {'cpu%':6s} {'d1_lines':20s}")
    for ci in range(K):
        prs = by_sln_cl[ci]
        sz = len(comps[ci])
        surv = len(prs)
        fath = sz - surv
        if not prs:
            print(f"C{ci:<6d} {sz:3d} {surv:4d} {fath:4d}     0          -     0.0   0.00%       0.0       0.0   0.0%   0.0%")
            continue
        n_d2 = sum(x["N"] for x in prs)
        avg_gap = mean([x["gap1"] for x in prs])
        e_br = sum(x["est_br"] for x in prs)
        e_kids = sum(x["est_kids"] for x in prs)
        e_cpu = sum(x["est_cpu_h"] for x in prs)
        lines_c = dict(Counter(x["line1"] for x in prs))
        print(f"C{ci:<6d} {sz:3d} {surv:4d} {fath:4d} {n_d2:5d} {avg_gap/1e6:9.2f}M {e_br:7.1f} {100*e_br/n_d2:6.2f}% "
              f"{e_kids:9.1f} {e_cpu:9.1f} {100*e_kids/tot_kids:5.1f}% {100*e_cpu/tot_cpu_h:5.1f}% {lines_c}")

    # Optimal depth-1 fix 6:p[6]
    opt_pr = [pr for pr in parent_rows if pr["c1"] == p[6]]
    if opt_pr:
        op = opt_pr[0]
        print(f"\n  Optimal depth-1 fix 6:{p[6]} (sln_row={inv_p[p[6]]}, C{op['sln_cl_c1']}, Bsum={op['c1_bsum']}): "
              f"gap={op['gap1']/1e6:.2f}M, line={op['line1']}, est_br={op['est_br']:.1f}, est_kids={op['est_kids']:.0f}, est_cpu={op['est_cpu_h']:.1f}h")

    gaps1 = [pr["gap1"] for pr in parent_rows]
    bsums1 = [pr["c1_bsum"] for pr in parent_rows]
    ecpus1 = [pr["est_cpu_h"] for pr in parent_rows]
    ekids1 = [pr["est_kids"] for pr in parent_rows]
    print(f"\n  Correlations across 70 surviving depth-1 parents:")
    print(f"    corr(d1_gap, c1_Bsum)   = {corrcoef(gaps1, bsums1):+.3f}")
    print(f"    corr(d1_gap, est_cpu)   = {corrcoef(gaps1, ecpus1):+.3f}")
    print(f"    corr(d1_gap, est_kids)  = {corrcoef(gaps1, ekids1):+.3f}")
    print(f"    corr(c1_Bsum, est_kids) = {corrcoef(bsums1, ekids1):+.3f}")

    # 1D. Concentration: Top 5, 10, 20, 30 worst depth-1 parents
    print("\n--- 1D. CONCENTRATION IN TOP-K WORST DEPTH-1 PARENTS ---")
    for metric_name, sort_key in [
        ("sorted by d1 gap", lambda x: -x["gap1"]),
        ("sorted by est_kids", lambda x: -x["est_kids"]),
        ("sorted by est_cpu_h", lambda x: -x["est_cpu_h"]),
    ]:
        sp = sorted(parent_rows, key=sort_key)
        print(f"  {metric_name}:")
        for topk in [5, 10, 15, 20, 30, 40]:
            sub = sp[:topk]
            c_cpu = sum(x["est_cpu_h"] for x in sub)
            c_kids = sum(x["est_kids"] for x in sub)
            c_br = sum(x["est_br"] for x in sub)
            print(f"    Top {topk:2d}/70 ({100*topk/70:4.1f}%): CPU={c_cpu:6.1f}h ({100*c_cpu/tot_cpu_h:5.1f}%), "
                  f"kids={c_kids:8.1f} ({100*c_kids/tot_kids:5.1f}%), br={c_br:6.1f} ({100*c_br/tot_branched:5.1f}%)")

    print("\n  Top 15 parents by d1_gap (and their est_kids/est_cpu):")
    for pr in sorted(parent_rows, key=lambda x: -x["gap1"])[:15]:
        print(f"    {pr['key']:5s} (sln C{pr['sln_cl_c1']}, Bsum={pr['c1_bsum']:7d}) line={pr['line1']:3s} "
              f"d1gap={pr['gap1']/1e6:5.2f}M br={pr['est_br']:5.1f} kids={pr['est_kids']:6.0f} cpu={pr['est_cpu_h']:5.1f}h")

    # Also check depth-2 fix c2's sln cluster
    print("\n--- BONUS: DEPTH-2 OUTCOMES BY (d1_line_cluster vs c2_sln_cluster) ---")
    by_c2_same = defaultdict(lambda: [0, 0.0, 0.0, 0.0, []])
    for pr in parent_rows:
        l1_cl = pr["line1_cl"]
        for s in pr["samps"]:
            _, fix2 = s["key"].split(",")
            r2, c2 = map(int, fix2.split(":"))
            c2_cl = row_to_cluster[inv_p[c2]]
            tag = "c2 in d1_line_cl" if c2_cl == l1_cl else (
                f"c2 in C{c2_cl}")
            by_c2_same[tag][0] += 1
            by_c2_same[tag][1] += s["w"]
            if s["status"] == "B":
                by_c2_same[tag][2] += s["w"]
                by_c2_same[tag][3] += s["w"] * s["kids"]
                by_c2_same[tag][4].append(cutoff - s["cut_lb"])
    for tag, (cnt, wtot, wbr, wkids, bgaps) in sorted(by_c2_same.items(), key=lambda kv: -kv[1][2]):
        print(f"  {tag:18s}: samp={cnt:3d}, wt_N={wtot:6.1f}, wt_br={wbr:6.1f} ({100*wbr/wtot:5.1f}%), "
              f"wt_kids={wkids:8.1f}, B_exit_gap={mean(bgaps)/1e6 if bgaps else 0:5.2f}M")

    # 1E. CP bound climb rate on the 107 branching depth-2 nodes
    print("\n--- 1E. CP BOUND CLIMB RATE ON THE 107 BRANCHING DEPTH-2 NODES ---")
    recs = []
    for s in b_nodes:
        d = s["dnn"]
        if all(k in d for k in ("first_lb", "best100", "best250", "best500", "best750", "cut_best")):
            recs.append((s, d))
    print(f"Matched {len(recs)}/{len(b_nodes)} branching d2 nodes with full CP trajectory.")
    f_lb = [d["first_lb"] for _, d in recs]
    b100 = [d["best100"] for _, d in recs]
    b250 = [d["best250"] for _, d in recs]
    b500 = [d["best500"] for _, d in recs]
    b750 = [d["best750"] for _, d in recs]
    b1000 = [d["cut_best"] for _, d in recs]
    ws = [s["w"] for s, _ in recs]
    ks = [s["kids"] for s, _ in recs]
    c_its = [d.get("cut_iters", 1000) for _, d in recs]
    print(f"Cut iters distribution on branching nodes: {dict(Counter(c_its))}")

    gains = [
        ("0 -> 100",    [y - x for x, y in zip(f_lb, b100)],  100),
        ("100 -> 250",  [y - x for x, y in zip(b100, b250)],  150),
        ("250 -> 500",  [y - x for x, y in zip(b250, b500)],  250),
        ("500 -> 750",  [y - x for x, y in zip(b500, b750)],  250),
        ("750 -> 1000", [y - x for x, y in zip(b750, b1000)], 250),
        ("0 -> 1000",   [y - x for x, y in zip(f_lb, b1000)], 1000),
    ]
    print(f"{'Interval':12s} {'mean_gain':11s} {'med_gain':11s} {'p25':10s} {'p75':10s} {'gain/100it':11s}")
    for label, g, dit in gains:
        print(f"{label:12s} {mean(g)/1e6:9.3f}M {median(g)/1e6:9.3f}M {percentile(g,25)/1e6:8.3f}M "
              f"{percentile(g,75)/1e6:8.3f}M {(mean(g)/dit*100)/1e3:9.1f}K")

    rem_gap = [cutoff - x for x in b1000]
    print(f"\nRemaining exit gap at iter 1000 (cutoff - cut_best):")
    print(f"  mean={mean(rem_gap)/1e6:.3f}M, median={median(rem_gap)/1e6:.3f}M, "
          f"p10={percentile(rem_gap,10)/1e6:.3f}M, p25={percentile(rem_gap,25)/1e6:.3f}M, "
          f"p75={percentile(rem_gap,75)/1e6:.3f}M, p90={percentile(rem_gap,90)/1e6:.3f}M")
    tot_w = sum(ws)
    tot_wk = sum(w * k for w, k in zip(ws, ks))
    for thresh in [0.5e6, 1.0e6, 1.5e6, 2.0e6, 3.0e6, 5.0e6]:
        idx = [i for i, g in enumerate(rem_gap) if g <= thresh]
        wb = sum(ws[i] for i in idx)
        wk = sum(ws[i] * ks[i] for i in idx)
        print(f"  Exit gap <= {thresh/1e6:3.1f}M: {len(idx):3d}/107 ({100*len(idx)/len(rem_gap):4.1f}%), "
              f"wt_br={wb:6.1f} ({100*wb/tot_w:4.1f}%), wt_kids={wk:8.1f} ({100*wk/tot_wk:4.1f}%)")

    g500_750 = [y - x for x, y in zip(b500, b750)]
    g750_1000 = [y - x for x, y in zip(b750, b1000)]
    ratios = [g2 / max(g1, 1.0) for g1, g2 in zip(g500_750, g750_1000)]
    r_est = mean(g750_1000) / mean(g500_750)
    print(f"\nGeometric decay ratio r = (750->1000)/(500->750): "
          f"median={median(ratios):.3f}, ratio_of_means={r_est:.3f}")
    if r_est < 1.0:
        for lbl, nblocks in [("1000->1500", 2), ("1000->2000", 4), ("1000->3000", 8), ("1000->inf", None)]:
            mult = (r_est / (1.0 - r_est)) if nblocks is None else sum(r_est ** k for k in range(1, nblocks + 1))
            proj = [g * mult for g in g750_1000]
            fath_idx = [i for i in range(len(rem_gap)) if rem_gap[i] <= proj[i]]
            wb = sum(ws[i] for i in fath_idx)
            wk = sum(ws[i] * ks[i] for i in fath_idx)
            print(f"  Projected extra gain {lbl:10s}: mean={mean(proj)/1e6:.3f}M -> "
                  f"fathom {len(fath_idx):2d}/107 ({100*len(fath_idx)/len(rem_gap):4.1f}%), "
                  f"wt_br_saved={wb:5.1f} ({100*wb/tot_w:4.1f}%), wt_kids_saved={wk:7.0f} ({100*wk/tot_wk:4.1f}%)")

    c_nodes = [s for pr in parent_rows for s in pr["samps"] if s["status"] == "C"]
    c_iters = [s["dnn"].get("cut_iters", -1) for s in c_nodes]
    c_cpus = [s["cpu"] for s in c_nodes]
    c_fgaps = [cutoff - s["first_lb"] for s in c_nodes if s["first_lb"] is not None]
    print(f"\n64 Cut-fathomed (C) depth-2 nodes:")
    print(f"  first_lb gap: mean={mean(c_fgaps)/1e6:.2f}M, max={max(c_fgaps)/1e6:.2f}M")
    print(f"  cut_iters: mean={mean(c_iters):.1f}, median={median(c_iters):.1f}, p75={percentile(c_iters,75):.1f}, max={max(c_iters)}")
    print(f"  cpu_s: mean={mean(c_cpus):.1f}s, median={median(c_cpus):.1f}s")

    gl_diff = [d["gl750"] - d["best750"] for _, d in recs]
    print(f"  Probe GL750 - best750 on 107 B nodes: mean={mean(gl_diff)/1e3:+.1f}K, max={max(gl_diff)/1e3:+.1f}K")


if __name__ == "__main__":
    analyze_all_taib()
    forensics_tai80b()
