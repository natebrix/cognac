"""Read the sko42 live run's retained AWS strong-branch and handoff records.

Requires the local collect, the same AWS session as finish.py and boto3.
Only reads. Never prints a bucket, host name, or solver log.
"""
from collections import defaultdict
import gzip
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from coord.backend import open_backend
from coord.common import unit_key

RUN = "sko42-rc-probe-live"
PATH = "22:1,28:41"
D = ROOT / "infra/phase1/runs" / RUN


def audit(store, folder=D):
    with gzip.open(folder / "nodes.txt.gz", "rt") as f:
        rows = [s.split() for s in f if s.startswith("node ")]
    parent, = [r for r in rows if r[2] == PATH]
    children = {r[2].split(",")[-1] for r in rows if r[1] == "3" and r[2].startswith(PATH + ",")}
    if parent[9:11] != ["c35", "25"] or len(children) != 24:
        raise ValueError("Expected the original short c35 trace")
    ledger = [u for u in store.all_units(RUN) if u["status"] == "merged"]
    if len(ledger) != 3284:
        raise ValueError(f"Expected 3284 merged units, found {len(ledger)}")
    by_parent = defaultdict(list)
    for u in ledger:
        by_parent[u["parent"]].append(u)

    def lines(u):
        data = store.get_bytes(unit_key(RUN, u["uid"], "a%d" % u["attempt"], "nodes.txt"))
        if data is None:
            raise ValueError("No node trace for " + u["uid"])
        return [s.split() for s in data.decode().splitlines() if s.startswith("node ")]

    # This one parent alone took longer than the unit budget. Search by
    # CPU for speed, but require a match of the entire trace record.
    candidates = [u for u in ledger if u["depth_min"] <= 2 <= u["depth_max"]
                  and u["outcome"] == "returned"]
    candidates.sort(key=lambda u: abs((u.get("cpu") or 0) - float(parent[11])))
    for u in candidates[:12]:
        records = lines(u)
        if parent in records:
            break
    else:
        raise ValueError("Could not identify the parent unit by CPU and path")
    print("Parent unit", u["uid"], "path", PATH, "CPU", parent[11])
    progress = store.get_bytes(unit_key(RUN, u["uid"], "sb_progress.txt")) or b""
    for line in progress.decode().splitlines():
        f = line.split()
        if (len(f) >= 13 and f[0] == "sb-child" and f[3] == PATH
                and f[4].endswith(":35") and f[4] not in children):
            print(" ".join(f[:13]))

    def depth3(unit):
        return unit["by_depth"].get("3", 0)

    def reconcile(v, trace):
        handed = [w for w in by_parent[v["uid"]] if depth3(w)]
        made = sum(int(r[10]) for r in trace if r[1] == "2" and r[7] == "B")
        seen = [r[2].split(",")[-1] for r in trace if r[1] == "3"]
        forwarded = sum(map(depth3, handed))
        diff = depth3(v) + made - len(seen) - forwarded
        print(v["uid"], v["outcome"], "d3 in", depth3(v), "made", made, "seen", seen,
              "forwarded", forwarded, "short", diff)
        for w in handed:
            reconcile(w, lines(w))

    reconcile(u, records)


if __name__ == "__main__":
    region = (D / "region.txt").read_text().strip()
    if (D / "bucket.txt").exists():
        bucket = (D / "bucket.txt").read_text().strip()
    else:
        import boto3
        account = boto3.client("sts", region_name=region).get_caller_identity()["Account"]
        bucket = f"qap-coord-{account}-{region}"
    audit(open_backend(f"aws:{bucket}?region={region}"))
