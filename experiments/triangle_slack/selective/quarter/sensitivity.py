"""Vary the retry gate on the two original joint/retry.py screen panels."""
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
import sys

JOINT = Path(__file__).resolve().parents[2] / "joint"
sys.path.insert(0, str(JOINT))
from retry import read


def panel(early, rep):
    first = read("cells.csv.gz" if early else "screens.csv.gz", 0, rep)
    extra = read("cells.csv.gz" if early else "deeper.csv.gz", 2, rep)
    if first.keys() != extra.keys() or len(first) != (9828 if early else 600):
        raise ValueError("unmatched screen inputs")
    lines = defaultdict(list)
    for pos, r in first.items():
        if r["m"] != extra[pos]["m"]:
            raise ValueError(pos)
        if early:
            # Each cell participates in a row and a column alternative.
            for side in ("row", "col"):
                lines[pos[0], side, r[side]].append(pos)
        else:
            lines[pos[0]].append(pos)
    for key, group in lines.items():
        m = len(group)
        if any(int(first[k]["m"]) != m for k in group):
            raise ValueError("incomplete line")
        misses = [k for k in group if first[k]["status"] == "limit"]
        cost = sum(float(first[k]["cpu"]) for k in group)
        added = sum(float(extra[k]["cpu"]) for k in misses)
        outcomes = Counter(extra[k]["status"] for k in misses)
        yield key, m, len(misses), cost, added, outcomes


def score(lines, pct, cap):
    attempted = retry = closed = solved = limited = complete = 0
    cpu = 0.
    for _, m, n, cost, added, outcomes in lines:
        cpu += cost
        if 0 < n <= m*pct//100 and (cap is None or n <= cap):
            attempted += 1
            retry += n
            cpu += added
            closed += outcomes["closed"]
            solved += outcomes["solved"]
            n = outcomes["limit"]
        limited += n
        complete += n == 0
    return (attempted, retry, closed, solved, limited, complete), cpu


def main():
    archive = (JOINT/"retry.txt").read_text().splitlines()
    print("Stored search CPU s, including the first pass on every line. No DNN or descendant work.")
    print("Lines tried and cells tried count only retries. Excluded and solved count new completions.")
    print("Limited counts cells still capped. Complete counts lines with no capped cell.")
    for early in (False, True):
        title = "Earlier CP, all rows and columns" if early else "Archived branching lines"
        runs = [list(panel(early, rep)) for rep in range(1 if early else 3)]
        original = archive.index(title) + 2
        print("\n" + title)
        if early:
            print("9,828 cells on 18 snapshots. One run, 840 alternatives counting every cell twice.")
        else:
            print("600 cells on 17 lines. Median CPU across three runs. First-pass limits by line")
            for key, m, n, _, _, outcomes in runs[0]:
                if n:
                    print(f"  {key:16} {n:2}/{m}  newly excluded {outcomes['closed']}")
        print(" pct   cap   lines   cells  excluded  solved  limited  complete    CPU s")
        for pct in (0, 10, 15, 20, 24, 25, 26, 30, 32, 40, 50, 100):
            for cap in {25: (9, 10, None), 50: (10, None), 100: (10, None)}.get(pct, (10,)):
                trials = [score(lines, pct, cap) for lines in runs]
                if len({counts for counts, _ in trials}) != 1:
                    raise ValueError("inconsistent repeats")
                (attempted, retry, closed, solved, limited, complete), _ = trials[0]
                cpu = median(t for _, t in trials)
                if cap == 10 and pct in (0, 10, 25, 50, 100):
                    expected = (pct, len(runs[0]), attempted, limited, complete, round(cpu, 3))
                    if tuple(map(float, archive[original].split())) != expected:
                        raise ValueError(("disagrees with joint/retry.txt", expected))
                    original += 1
                print(f"{pct:4} {str(cap or '-'):>5} {attempted:7} {retry:7} {closed:9} "
                      f"{solved:7} {limited:8} {complete:9} {cpu:8.3f}")
    print("\nDash means no absolute cap. All ten original rows match joint/retry.txt.")


if __name__ == "__main__":
    main()
