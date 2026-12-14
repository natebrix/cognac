"""Check the saved probe controls and compare equal budgets in both directions."""
import argparse
import csv
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from replay import CASES, original, require


def main(path, direct):
    with path.open() as f:
        records = list(csv.DictReader(f))
    rows = {}
    for r in records:
        case,col,step = r["src"],int(r["col"]),int(r["step"])
        mode,side = int(r["mode"]),r["side"]
        n,cap = int(r["visits"]),int(r["cap"])
        key = (case,col,step,side,mode)
        require(key not in rows and int(r["compact"]) == 1 and len(r["sha256"]) == 64,key)
        require(0 <= n <= cap and 0 <= int(r["leaves"]) <= n and
                r["outcome"] in ("excluded","limited") and
                (r["outcome"] != "limited" or n == cap), key)
        require(cap == (200000 if step in (100,250) else 5000000),key)
        require(float(r["walk_s"]) > 0 and float(r["setup_s"]) > 0,key)
        rows[key] = r
    require(len(rows) == 68, "expected 17 snapshots x 2 objectives x 2 kernels")
    print("Source, row 22 assignment, CP step (exit = final), own and transferred initial bounds")
    print("Each search column gives visits to prove, or a dash if capped. CPU seconds include misses.")
    print("src  col step      own LB   twin LB    own-0   twin-0    own-6   twin-6   twin-6 CPU")
    for step in (100,250,500,750,0):
        totals = [0]*4
        counts = [0]*4
        transfers = 0.
        for case in CASES:
            for col in (31,48):
                if step == 0 and (case,col) != ("a24",31):
                    continue
                key = (case,col,step)
                group = [rows[(*key,side,mode)] for mode in (0,6) for side in ("own","twin")]
                require(len({r["sha256"] for r in group}) == 1, key)
                for i in (0,1):
                    require(all(group[i][k] == group[i+2][k] for k in ("bound","setup_s")), key)
                if step:
                    # The original live probe had a 200k cap. All of its
                    # successful visits must reproduce to the exact count.
                    rc = original(case,col)
                    own = group[0]
                    visits = int(rc[f"probe{step}"])
                    require(min(200000,int(own["visits"])) == visits, key)
                    hit = int(own["visits"]) <= 200000 and own["outcome"] == "excluded"
                    require(hit == (int(rc["probe_hit"]) == step),key)
                    if int(own["visits"]) <= 200000:
                        require(own["leaves"] == rc[f"leaves{step}"], key)
                display = []
                for i,r in enumerate(group):
                    proved = r["outcome"] == "excluded"
                    counts[i] += proved
                    totals[i] += float(r["walk_s"])
                    display.append((r["visits"] if proved else "-").rjust(8))
                transfers += float(group[1]["setup_s"])
                print(f"{case}  {col} {step or 'exit':>4}  {group[0]['bound']} {group[1]['bound']} "
                      f"{' '.join(display)} {float(group[-1]['walk_s']):12.3f}")
        print("  proofs",*counts,"  walk seconds",*(f"{t:.3f}" for t in totals),
              f"  transfer seconds {transfers:.3f}")


    with direct.open() as f:
        controls = list(csv.DictReader(f))
    print("\nUnmodified production direct search at step 500, four own certificates")
    print("cap  proofs  CPU s excluding common setup")
    require(len(controls) == 12, "control count")
    for cap in (200000,400000,1000000):
        group = [r for r in controls if int(r["cap"]) == cap]
        require(len(group) == 4 and {(r["src"],int(r["col"])) for r in group} ==
                {(case,k) for case in CASES for k in (31,48)}, cap)
        for r in group:
            row = rows[r["src"],int(r["col"]),500,"own",0]
            v = int(row["visits"])
            require(int(r["visits"]) == min(v,cap), r)
            require(r["outcome"] == ("excluded" if v <= cap else "limited"), r)
        n = sum(r["outcome"] == "excluded" for r in group)
        print(f"{cap:7}  {n}  {sum(float(r['cpu_s']) for r in group):.3f}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv",type=Path,nargs="?",default=HERE/"probes.csv")
    p.add_argument("--direct",type=Path,default=HERE/"direct.csv")
    args = p.parse_args()
    main(args.csv,args.direct)
