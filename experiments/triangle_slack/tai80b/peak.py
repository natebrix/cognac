"""Audit the seven depth-one Mac replays against the full pilot's wide root."""
from decimal import Decimal
import json
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from evidence import fields, score


def records():
    with ZipFile(HERE / "full.zip") as full, ZipFile(HERE / "nearby.zip") as near, \
            ZipFile(HERE / "peak.zip") as peak:
        for name in ("inputs.sha256", "pilot.par", "root.json"):
            prior = name if name == "inputs.sha256" else "wide/" + name
            if not full.read(prior) == near.read(name) == peak.read(name):
                raise ValueError(f"Changed {name}")
        root = json.loads(full.read("wide/root.json"))
        rows = {0: json.loads(full.read("wide/path.json")), 1: json.loads(full.read("wide/sibling.json"))}
        rows.update({j: json.loads(near.read(f"6-{j}.json")) for j in (37, 51, 33, 19)})
        rows[49] = json.loads(peak.read("6-49.json"))
    return root, rows


def main():
    cutoff = Decimal(score("tai80b")) + Decimal(".05")
    root, rows = records()
    total = rc = 0.0
    kept = 0
    print("fix    line kids steps     warm LB      CP 500  gain 750-1000     exit LB"
          "     CPU s    RC s")
    for j, data in rows.items():
        fix = f"6:{j}"
        t, r = data["node"].split(), fields(data["rc"])
        header, first, cut, fate, hist = data["dnn"].split(" | ")
        warm, c, result = fields(first.split(" ", 1)[1]), fields(cut), fields(fate)
        h = {int(i): Decimal(lb) for i, lb in (s.split(":") for s in hist.split()[1:])}
        steps, lb = int(c["iters"]), Decimal(t[5])
        closed = j == 1
        if (data["settings"] != root["settings"] or data["objective"] is not None or
                t[:3] != ["node", "1", fix] or fields(header)["fixes"] != fix or r["fixes"] != fix or
                not Decimal(t[6]) == Decimal(result["cutoff"]) == cutoff):
            raise ValueError(f"Unexpected input at {fix}")
        if (warm["warm"] != "1" or warm["iters"] != "110" or warm["lb"] != t[4] or
                steps != (724 if closed else 1000) or list(h) != list(range(10, steps + 1, 10)) or
                not lb == Decimal(c["best"]) == round(Decimal(r["bound"]), 4)):
            raise ValueError(f"Unexpected bound or CP history at {fix}")
        if (closed != (lb >= cutoff) or closed != bool(int(result["fathomed"])) or
                data["children"] != (0 if closed else 79) or
                t[7] != ("C" if closed else "B") or int(c["gaveup"]) != int(not closed)):
            raise ValueError(f"Unexpected replay at {fix}")
        if not closed and (t[10] != "79" or r["child_limited"] != "79" or r["ready"] != "1" or
                           r["excluded"] != "0" or r["parent_nodes"] != "5000000" or
                           r["child_nodes"] != "1580000" or round(Decimal(r["base"]), 4) != h[1000]):
            raise ValueError(f"Unexpected exit search at {fix}")
        probes = [k for k in (100, 250, 500, 750) if k < steps]
        if (r["frozen_visits"] != "100000" or r["frozen_hit"] != "0" or r["probe_hit"] != "0" or
                any(r[f"probe{k}"] != "200000" or r[f"ready{k}"] != "1" for k in probes)):
            raise ValueError(f"Unexpected checks at {fix}")
        cost = sum(float(r[k]) for k in ("frozen_cpu", "probe_cpu", "cpu"))
        cpu = data["solver_cpu_s"]
        total += cpu
        rc += cost
        kept += data["children"]
        late = "-" if closed else f"{h[1000]-h[750]:.0f}"
        print(f"{fix:<6} {t[9]:<4} {data['children']:4} {steps:5} {Decimal(t[4]):11.0f}"
              f" {h[500]:11.0f} {late:>14} {lb:11.0f} {cpu:9.2f} {cost:7.2f}")
        if j == 49:
            if (t[9] != "r9" or sorted(data["survivors"]) != sorted(f"9:{k}" for k in range(80) if k != j)
                    or r["base"] != r["bound"] or any(int(r[k]) for k in ("parent_leaves", "child_leaves"))):
                raise ValueError("Unexpected peak frontier or RC gain")
            print(f"6:49 first sample above warm LB at {min(k for k in h if h[k] > Decimal(t[4]))}, "
                  f"first at final LB at {min(k for k in h if h[k] == lb)}")
            print(f"6:49 shortfall to cutoff {cutoff-lb:,.4f}, RC {cost/cpu:.2%} of node CPU")
            print(f"6:49 RC CPU s, frozen {r['frozen_cpu']}, live {r['probe_cpu']}, "
                  f"exit and screens {r['cpu']}")
    print(f"Seven children, {kept} grandchildren, {total:.2f} solver CPU s "
          f"including {rc:.2f} RC s ({rc/total:.2%})")


if __name__ == "__main__":
    main()
