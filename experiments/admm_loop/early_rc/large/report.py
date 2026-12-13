"""Check raw paired runs or summarize the three archived CSVs in this directory."""
import argparse
import csv
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from run import GROUPS, frontier, parent_path


def parse(line):
    return dict(field.split("=", 1) for field in line.split()[1:])


def write(path, rows, fields):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fields.split(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def production(out, tag, path):
    node_line, = (out / f"{tag}.nodes").read_text().splitlines()
    node = node_line.split()
    dnn_line, = (out / f"{tag}.dnn").read_text().splitlines()
    _, plain, cut, *_ = dnn_line.split(" | ")
    plain = dict(zip(plain.split()[1::2], plain.split()[2::2]))
    cut = dict(zip(cut.split()[2::2], cut.split()[3::2]))
    rcfile = out / f"{tag}.rc"
    rc = rcfile.read_text().split() if rcfile.exists() else []
    r = dict(zip(rc[::2], rc[1::2]))
    result = dict(m=60-int(node[1]), warm=plain["warm"], pool=plain["pool"],
                  first_it=plain["iters"], first=plain["lb"], first_s=plain["cpu"],
                  cp_it=cut.get("iters", 0), cp_s=cut.get("cpu", 0), status=node[7],
                  base=r.get("base", ""), bound=node[4] if node[5] == "-" else node[5],
                  parent_visits=r.get("parent_nodes", 0),
                  line=node[9], screened=r.get("children", 0), excluded=r.get("excluded", 0),
                  kept=node[10] if node[7] == "B" else 0, parent_s=node[11])
    if node[2] != path or (rc and r["fixes"] != node[2]):
        raise ValueError(f"Wrong path in {tag}")
    return result


def pair(out, child):
    group, fix = child["group"], child["child"]
    log = out / f"{group}.{fix}.log"
    lines = log.read_text().splitlines()
    inp, = [parse(x) for x in lines if x.startswith("input m=")]
    arms = [parse(x) for x in lines if x.startswith("arm ")]
    if (lines[-1] != "paired identical" or len(arms) != 2 or
            inp["history"] != parent_path(out, group)+","+fix or int(inp["m"]) != child["m"] or
            int(inp["order"]) != child["order"] or arms[0]["id"] != inp["order"] or
            sorted(a["id"] for a in arms) != ["0", "1"]):
        raise ValueError(f"Failed pairing or history check for {log}")
    a, b = sorted(arms, key=lambda x: x["id"])
    if any(a[k] != b[k] for k in ("it", "status", "first", "primal", "kept", "dropped")):
        raise ValueError(f"Different frozen outputs for {log}")
    row = dict(child, inherited=inp["inherited"], cutoff=inp["cutoff"], it=a["it"], status=a["status"],
               first=a["first"], primal=a["primal"], kept=a["kept"], dropped=a["dropped"],
               base_s=a["cpu"], observed_s=b["cpu"])
    checks = [dict(parse(x), group=group, child=fix) for x in lines if x.startswith("probe ")]
    return row, checks


PROD_FIELDS = ("m warm pool first_it first first_s cp_it cp_s base bound parent_visits "
               "status line screened excluded kept parent_s")


def report(out, groups):
    parents, nodes, probes = [], [], []
    for group in groups:
        parents.append(dict(group=group, **production(out, "p"+group, parent_path(out, group))))
        for child in frontier(out, group, write_states=False):
            result, checks = pair(out, child)
            nodes.append(result)
            probes.extend(checks)
    write(out / "parents.csv", parents, "group " + PROD_FIELDS)
    write(out / "nodes.csv", nodes,
          "group child m line control historical hist_first hist_cp hist_s order inherited cutoff it status first "
          "primal kept dropped base_s observed_s")
    write(out / "probes.csv", probes,
          "group child when it ready best gl fixed excluded smallest visits leaves proof before_s cert_s init_s "
          "search_s cpu retry_visits retry_leaves retry_proof retry_s")
    summarize(out)


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def key(row):
    return row["group"], row["child"]


def check_frozen(node, baseline):
    if (baseline["warm"] != "1" or baseline["pool"] != "1" or baseline["first_it"] != node["it"] or
            abs(float(baseline["first"]) - float(node["first"])) > 0.000051):
        raise ValueError(f"Production frozen solve disagrees at {key(node)}")


def summarize(out):
    parents, nodes, probes = [read(out / f"{t}.csv") for t in ("parents", "nodes", "probes")]
    by_key = {key(r): r for r in nodes}
    names = {r["group"] for r in parents}
    if len(names) != len(parents) or any(n["group"] not in names for n in nodes):
        raise ValueError("Duplicate or missing parent")
    if len(by_key) != len(nodes) or any(key(p) not in by_key for p in probes):
        raise ValueError("Duplicate or missing child")
    for parent in parents:
        name = parent["group"]
        kept = int(parent["kept"])
        children = [n for n in nodes if n["group"] == name]
        if (kept != int(parent["screened"])-int(parent["excluded"]) or kept != len(children) or
                sum(int(n["control"]) for n in children) != int(name != "46b") or
                any(int(n["m"]) != int(parent["m"])-1 or n["line"] != parent["line"] for n in children)):
            raise ValueError(f"Parent counts disagree at {name}")
        if name == "49" and "50" in names:
            source, = [n for n in nodes if n["group"] == "50" and n["control"] == "1"]
            check_frozen(source, parent)
    for n in nodes:
        checks = [p for p in probes if key(p) == key(n)]
        expected = ["live"] if int(n["it"]) > 50 else []
        if n["status"] != "fathomed":
            expected.append("exit")
        if [p["when"] for p in checks] != expected or int(n["kept"]) < 1:
            raise ValueError(f"Missing pool or wrong schedule at {key(n)}")
        cutoff = float(n["cutoff"])
        if math.floor(cutoff) != 608215054 or not math.isfinite(float(n["first"])):
            raise ValueError(f"Invalid cutoff or bound at {key(n)}")
        if (n["status"] == "fathomed") != (float(n["first"]) > cutoff):
            raise ValueError(f"Inconsistent exit at {key(n)}")
        if n["control"] == "1" and float(n["first"]) > 608215054:
            raise ValueError(f"Published solution cut off at {key(n)}")
        for p in checks:
            if int(p["it"]) != (50 if p["when"] == "live" else int(n["it"])):
                raise ValueError(f"Wrong checkpoint at {key(n)}")
            if p["when"] == "exit" and p["best"] != n["first"]:
                raise ValueError(f"Unexpected final bound at {key(n)}")
            if p["ready"] == "0":
                continue
            if abs(sum(float(p[k]) for k in ("cert_s", "init_s", "search_s")) - float(p["cpu"])) > 0.000003:
                raise ValueError(f"Inconsistent probe timing at {key(n)}")
            m = int(n["m"])
            fixed = float(p["fixed"])
            if not ((fixed*256).is_integer() and
                    1-1e-5 <= float(p["gl"])-fixed <= 2+(m+1)**2/256+1e-5):
                raise ValueError(f"Unexpected quantization loss at {key(n)}")
            v, retry = int(p["visits"]), int(p["retry_visits"])
            if not (1 <= v <= 20000 and 0 <= retry <= 100000 and
                    bool(retry) == (v == 20000 and p["proof"] == "0")):
                raise ValueError(f"Budget mismatch at {key(n)}")
            if n["control"] == "1" and (p["proof"] == "1" or p["retry_proof"] == "1" or
                                         float(p["gl"]) > 608215054):
                raise ValueError(f"Published solution failed at {key(n)}")
    print("group  screened  kept  controls  live  exit  frozen CPU s  live+retry s  exit+retry s")
    for group in [p["group"] for p in parents]+["all"]:
        screened = sum(int(p["screened"]) for p in parents if group in ("all", p["group"]))
        rows = [n for n in nodes if group in ("all", n["group"])]
        costs = sum(float(n["base_s"]) for n in rows)
        live = sum(int(n["it"]) > 50 for n in rows)
        rest = sum(n["status"] != "fathomed" for n in rows)
        times = [sum(float(p["cpu"]) + float(p["retry_s"] or 0)
                     for p in probes if group in ("all", p["group"]) and p["when"] == when)
                 for when in ("live", "exit")]
        print(f"{group:6} {screened:8} {len(rows):5} {sum(int(n['control']) for n in rows):9} "
              f"{live:5} {rest:5} {costs:13.2f} {times[0]:13.3f} {times[1]:13.3f}")
    for when in ("live", "exit"):
        rows = [p for p in probes if p["when"] == when]
        ready = [p for p in rows if p["ready"] == "1"]
        hits = sum(int(p["proof"]) for p in ready)
        more = sum(int(p["retry_proof"]) for p in ready)
        proved = [p for p in ready if "1" in (p["proof"], p["retry_proof"])]
        scalar = sum(float(p["gl"]) > float(by_key[key(p)]["cutoff"]) for p in proved)
        still_open = sum(by_key[key(p)]["status"] != "fathomed" for p in proved)
        cpu = sum(float(p["cpu"]) for p in rows)
        retry = sum(float(p["retry_s"]) for p in ready)
        print(f"{when} {len(ready)}/{len(rows)} ready, {hits} proofs, {more} additional at 100k, "
              f"{cpu:.3f} CPU s at 20k, {retry:.3f} CPU s for retries")
        print(f"  Of {len(proved)} proofs, {scalar} already above cutoff on fresh GL, "
              f"{still_open} still open at normal frozen exit")
        for p in proved:
            visits = p["visits"] if p["proof"] == "1" else p["retry_visits"]
            print(f"  {p['group']}.{p['child']} at step {p['it']} in {visits} visits")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", type=Path, help="rebuild the CSVs in a completed output folder")
    parser.add_argument("--groups", nargs="+", choices=GROUPS, default=GROUPS)
    args = parser.parse_args()
    if args.collect:
        report(args.collect.resolve(), args.groups)
    else:
        summarize(HERE)
