"""Screen historical branches by free size, using the recorded cut-phase gap.

Only count branches incompatible with the QAPLIB solution. A strict descendant
contributes once per size limit, even if several ancestors qualify. This is a
coverage estimate. It ignores the cost of attempts and changes to the search.
"""

from decimal import Decimal

from collect import HISTORY, ROOT, cases, rows


def gap(row):
    return Decimal(row[6]) - Decimal(row[5])


def report(name):
    solution = (ROOT / "QAPSOLN" / f"{name}.sln").read_text().split()
    n = int(solution[0])
    optimum = {f"{i}:{int(j) - 1}" for i, j in enumerate(solution[2:])}
    assert len(optimum) == n
    trace = rows(name)
    cpu = {k: Decimal(r[11]) for k, r in trace.items()}
    total = sum(cpu.values())
    # A node is covered as soon as the limit includes its smallest
    # qualifying strict ancestor. Traverse parents before children.
    covered = {"-": n + 1}
    eligible = {}
    for key in sorted(trace, key=lambda k: int(trace[k][1])):
        row = trace[key]
        if key == "-":
            continue
        parent = key.rpartition(",")[0] or "-"
        covered[key] = min(covered[parent], eligible.get(parent, n + 1))
        if (
            row[7] == "B"
            and "-" not in row[5:7]
            and gap(row) < 100_000
            and not optimum.issuperset(key.split(","))
        ):
            eligible[key] = n - int(row[1])

    print(f"\n{HISTORY[name]}   {len(trace)} nodes   {total:.3f} CPU s")
    print("max_m  eligible  descendants  descendant_cpu_s  pct_trace_cpu")
    for limit in (21, 25, 30, 34, 40, 45, n):
        count = sum(m <= limit for m in eligible.values())
        costs = [cpu[key] for key, m in covered.items() if m <= limit]
        seconds = sum(costs)
        label = "all" if limit == n else str(limit)
        print(
            f"{label:>5} {count:9} {len(costs):12} {seconds:17.3f} {100 * seconds / total:14.6f}"
        )

    print(
        "\ncase     node    path   depth  cutoff          cut_gap       cpu_s   descendants  descendant_cpu_s"
    )
    for tag, case in cases().items():
        if case["instance"] != name:
            continue
        for fix in ["parent", *case["children"].split(",")]:
            key = case["parent"] + ("" if fix == "parent" else "," + fix)
            row = trace[key]
            path = "on" if optimum.issuperset(key.split(",")) else "off"
            prefix = key + ","
            costs = [s for k, s in cpu.items() if k.startswith(prefix)]
            print(
                f"{tag:8} {fix:7} {path:4} {row[1]:>6} {row[6]:>15} {gap(row):12.4f}"
                f" {cpu[key]:10.3f} {len(costs):13} {sum(costs):17.3f}"
            )


if __name__ == "__main__":
    print("Off-path branches with recorded cutoff minus cut bound < 100000.")
    print(
        "m counts free assignments at the branch. Coverage uses the union of strict descendants."
    )
    print("Individual historical case rows can overlap. Parent fixes are in cases.csv.")
    for instance in HISTORY:
        report(instance)
