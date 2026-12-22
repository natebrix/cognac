"""Check B33/B39 prefix equality and compare survivors on their historical rows."""
import argparse
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
HISTORY = HERE.parents[1] / "triangle_slack/tai60b/from_root"


def read(path):
    with path.open() as file:
        return list(csv.DictReader(file))


def compare(case, results, trace):
    rows = {r["policy"]: r for r in results if r["case"] == case}
    fixed, switched = rows["3"], rows["32"]
    stop = int(switched["switch"])
    assert 0 < stop <= 110 and fixed["switch"] == "0"
    for key in ("first", "cutoff", "child", "line"):
        assert fixed[key] == switched[key]
    assert all(r["it"] == r["limit"] == "220" and r["rc_limit"] == "100000"
               for r in (fixed, switched))

    def points(arm):
        records = [p for p in trace if p["case"] == case and p["policy"] == arm]
        assert [int(p["iteration"]) for p in records] == list(range(10, 221, 10))
        samples = {int(p["iteration"]): p for p in records}
        for it, p in samples.items():
            assert p["degree"] == ("2" if arm == "32" and it > stop else "3")
        return samples

    a, b = points("3"), points("32")
    first = float(fixed["first"])
    threshold = first + 0.05 * (float(fixed["cutoff"]) - first)
    assert stop == next(i for i, p in b.items() if i >= 110 or float(p["proxy"]) >= threshold)
    for i in range(10, stop + 1, 10):
        assert (a[i]["cp_best"], a[i]["proxy"]) == (b[i]["cp_best"], b[i]["proxy"])
    ratio = float(switched["seconds"]) / float(fixed["seconds"])
    prefix_ratio = float(b[stop]["cpu_s"]) / float(a[stop]["cpu_s"])
    print(f"{case} equal through {stop}, prefix {prefix_ratio-1:+.2%}, CP {ratio-1:+.2%}, "
          f"CP relative to prefix {ratio/prefix_ratio-1:+.2%}")

    # Masks are in ascending free column order. The historical work includes
    # each selected depth-four child and all its descendants.
    node, = [r for r in read(HISTORY / "depth3.csv") if r["case"] == case]
    assert fixed["child"] == node["fixes"].split(",")[-1]
    assert fixed["line"] == node["archived_line"] and fixed["line"].startswith("r")
    used = {int(pair.split(":")[1]) for pair in node["fixes"].split(",")}
    keys = [fixed["line"][1:] + ":" + str(j) for j in range(60) if j not in used]
    children = {r["fix"]: r for r in read(HISTORY / "children.csv") if r["case"] == case}
    assert set(keys) == set(children)
    for row in (fixed, switched):
        mask = row["mask"]
        assert set(mask) <= set("01") and len(mask) == len(keys) and mask.count("1") == int(row["left"])
        assert all(bit == "1" or children[key]["on_opt"] == "0" for key, bit in zip(keys, mask))
        excluded = [children[key] for key, bit in zip(keys, mask) if bit == "0"]
        cpu = sum(float(item["historical_cpu_s"]) for item in excluded)
        print(f"  {row['policy']} kept {row['left']}, excluded historical CPU {cpu:.3f} s")
    for key, x, y in zip(keys, fixed["mask"], switched["mask"]):
        if x != y:
            child = children[key]
            print(f"  {key} {x} -> {y} historical nodes {child['historical_nodes']}, "
                  f"CPU {child['historical_cpu_s']} s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, help="directory created by run.py for b33 and b39")
    args = parser.parse_args()
    if not __debug__:
        parser.error("run with assertions enabled")
    results = read(args.run / "results.csv" if args.run else HERE / "expansion.csv")
    trace = read(args.run / "trace.csv" if args.run else HERE / "expansion-trace.csv")
    for name in ("b33", "b39"):
        compare(name, results, trace)
