"""Audit forced-LAP masks from the warm and held-out Taillard backups."""
import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
WARM = HERE.parent / "warm"
HELD = HERE.parent / "heldout"
sys.path[:0] = [str(WARM), str(HELD)]
from collect import cases, rows
from residual import prepare
from bench import line_info


def build(folder, sanitize=False):
    code = (WARM / "residual.cpp").read_text()
    body, main, _ = code.partition("int main(")
    assert main
    (folder / "cache.hpp").write_text(body)
    out = folder / "shave"
    flags = ["-O1", "-fsanitize=undefined", "-fno-sanitize-recover=all"] if sanitize else ["-O3"]
    subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra", *flags, "-I", folder,
                    HERE / "shave.cpp", "-o", out], check=True)
    subprocess.run([out], check=True)
    return out


def profile(cell, obj, mask):
    # The compact archive uses object (original column), then cell (row).
    return {**{f"r{x}": mask[i::len(cell)].count("1") for i, x in enumerate(cell)},
            **{f"c{x}": mask[i*len(cell):(i+1)*len(cell)].count("1") for i, x in enumerate(obj)}}


def line_test(binary, buf, mode, line, cells, objs, opt):
    side = cells if line[0] == "r" else objs
    name = line[0] + str(side.index(int(line[1:])))
    out = subprocess.check_output([binary, "20000", mode, name], input=buf)
    _, *decisions, cpu = out.splitlines()
    results = [json.loads(s) for s in decisions]
    assert len(results) == len(cells)
    for r in results:
        if opt and opt[cells[r["cell"]]] == objs[r["object"]]+1:
            assert r["decision"] in ("limit", "open")
    retained = [f"{cells[r['cell']]}:{objs[r['object']]}" for r in results
                if r["decision"] in ("limit", "open")]
    return retained, sum(r["nodes"] for r in results), round(sum(map(float, cpu.split())), 6)


def measure(binary, args, source, case, fix):
    tag = case["tag"]
    data = args.held if source == HELD else WARM / "data"
    cache = data / f"{tag}.{fix.replace(':', '-')}.pool.rc.gz"
    if not cache.is_file():
        if source == HELD and tag != "h60m40" and data == HELD / "data":
            return  # The six larger held-out caches require a separate rebuild.
        if (tag, fix) in (("t50m20", "43:38"), ("t50m34", "38:41")):
            return  # Closed before the original snapshot.
        raise FileNotFoundError(cache)
    cells, objs, line, _, costs, opt = line_info(case, fix, rows(case["instance"]))
    buf, poly, m, _, _, optimum, *_ = prepare(data, tag, fix, False, True, case)
    limit = 5_000_000 if args.search else 0
    head, *report = subprocess.check_output([binary, str(limit)], input=buf).splitlines()
    gl, budget = map(int, head.split())
    assert -1e-4 <= poly - gl / 256 <= (m+1)**2 / 256 + 1e-4
    outcomes, masks = [], {}
    assert len(report) == 4
    for raw in report:
        mode, setup, search, laps, visits, leaves, best, mask, remaining, *trace = raw.decode().split()
        assert len(mask) == m*m
        if opt:
            for i, cell in enumerate(cells):
                assert mask[objs.index(opt[cell]-1)*m+i] == "1"
        masks[mode] = {i for i, x in enumerate(mask) if x == "1"}
        if mode != "none":
            assert masks[mode] <= masks["cells"]
        if int(best) != -1:
            outcomes.append((int(best), int(leaves)))
            if optimum is not None:
                assert int(best) == optimum
        size = profile(cells, objs, mask)
        minimum = min(size.values())
        chosen = min((k for k in size if size[k] > 1), key=size.get, default="")
        if args.lines:
            if mode == "force":
                continue
            if not minimum:
                continue
            choices = [line]
            if chosen and chosen != line and mode != "none":
                choices.append(chosen)
            for name in choices:
                opened, nodes, cpu = line_test(binary, buf, mode, name, cells, objs, opt)
                retained = sum(float(costs.get(x, 0)) for x in opened) if line == name else None
                yield dict(case=tag, fix=fix, mode=mode, archived=line, tested=name,
                           before=size[name], open=len(opened), visits=nodes, cpu_s=cpu,
                           retained=" ".join(opened), old_subtree_s=round(retained, 3) if retained is not None else "")
            continue
        yield dict(case=tag, fix=fix, mode=mode, m=m, first=trace[0] if trace else "", kept=mask.count("1"),
                   forced=sum(v == 1 for k, v in size.items() if k[0] == 'r'),
                   archived=line, survivors=size[line], minimum=minimum, alternative=chosen,
                   alt_survivors=size.get(chosen, ""), budget=budget, remaining=remaining, laps=laps,
                   setup_s=setup, search_s=search, visits=visits, leaves=leaves, result=best)
    assert len(set(outcomes)) <= 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--held", type=Path, default=HELD / "data")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--search", action="store_true")
    group.add_argument("--lines", action="store_true")
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--check", action="store_true",
                        help="compare all nontiming columns to the archived results for these cases")
    parser.add_argument("tags", nargs="*")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Use Python assertions")
    unknown = set(args.tags) - cases().keys() - cases(HELD / "cases.csv").keys()
    if unknown:
        parser.error(f"Unknown case tags {sorted(unknown)}")
    def key(row):
        return row["case"], row["fix"], row["mode"], row.get("tested")

    expected = {}
    if args.check:
        if not (args.lines or args.search):
            parser.error("Choose --lines or --search for --check")
        with (HERE / ("lines.csv" if args.lines else "results.csv")).open() as f:
            expected = {key(row): row for row in csv.DictReader(f)
                        if (not args.tags or row["case"] in args.tags)
                        and (row["case"].startswith("t") or row["case"] == "h60m40"
                             or args.held != HELD / "data")}
    with tempfile.TemporaryDirectory() as tmp:
        exe = build(Path(tmp), args.sanitize)
        writer = None
        for source in (WARM, HELD):
            for case in cases(source / "cases.csv").values():
                if args.tags and case["tag"] not in args.tags:
                    continue
                for fix in case["children"].split(","):
                    for row in measure(exe, args, source, case, fix):
                        if writer is None:
                            writer = csv.DictWriter(sys.stdout, fieldnames=row.keys(), lineterminator="\n")
                            writer.writeheader()
                        if args.check:
                            archived = expected.pop(key(row))
                            for k, v in row.items():
                                if k not in ("cpu_s", "setup_s", "search_s"):
                                    assert archived[k] == str(v), (key(row), k, v, archived[k])
                        writer.writerow(row)
                        sys.stdout.flush()
        assert not expected, list(expected)
        if writer is None:
            parser.error("No cases measured. Use --held for the larger regenerated fixtures.")


if __name__ == "__main__":
    main()
