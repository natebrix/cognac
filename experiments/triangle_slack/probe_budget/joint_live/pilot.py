"""Replay saved live CP certificates with alternative search kernels."""
import argparse
import concurrent.futures
import csv
import hashlib
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ORDER = HERE.parent / "order"


def build(work):
    src = (work / "latest/rcbound.C").read_text()
    driver = (ORDER / "driver.cpp").read_text()
    target = 'return impl->result(max_nodes, *this);'
    assert src.count(target) == 1
    variant = """
  extern int kernel;
  if (kernel == 1) return impl->result<true>(max_nodes, *this);
  if (kernel == 2) {
    I best = impl->goal;
    const bool finished = impl->m <= 64 ? impl->finish_split<Word>(best, max_nodes, *this)
                                        : impl->finish_split<Wide>(best, max_nodes, *this);
    if (!finished) return {ChildStatus::Limited, 0, {}};
    if (best == impl->goal) return {ChildStatus::Excluded, 0, {}};
    return {ChildStatus::Solved, best, {impl->minimizing, impl->minimizing + impl->m}};
  }
  """
    (work / "variant.C").write_text(src.replace(target, variant + target))
    driver = driver[:driver.index('  for (int j=2;')] + r"""
  extern int kernel;
  int limit = std::stoi(argv[2]);
  for (int i=3; i<argc; ++i) {
    kernel = std::stoi(argv[i]);
    auto start = rc.nodes, leaves = rc.leaves;
    auto begin = std::clock();
    auto res = rc.direct(limit);
    double elapsed = double(std::clock() - begin) / CLOCKS_PER_SEC;
    check(res.status == Status::Excluded || res.status == Status::Limited);
    std::cout << kernel << "," << limit << "," << rc.nodes-start << "," << rc.leaves-leaves
              << "," << (res.status == Status::Excluded) << "," << std::fixed
              << std::setprecision(6) << elapsed << std::endl;
  }
}

int kernel;
"""
    (work / "driver.cpp").write_text(driver)
    subprocess.run(["g++", "-std=gnu++17", "-O3", "-march=native", "-ffp-contract=off",
                    "-Ilatest", "driver.cpp", "variant.C", "-o", "pilot"], cwd=work, check=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("work", type=Path)
    ap.add_argument("tai", type=Path)
    ap.add_argument("grid", type=Path)
    ap.add_argument("--limit", type=int, default=1000000)
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--kernels", default="012")
    args = ap.parse_args()
    if not args.kernels or set(args.kernels) - set("012"):
        ap.error("kernels must use 0, 1, 2")
    build(args.work)
    with (ORDER / "samples.csv").open() as f:
        rows = list(csv.DictReader(f))
    rows.sort(key=lambda r: (r["status"] == "limited", -float(r["f200"] or 0)))

    def replay(ix):
        i, row = ix
        case, step = row["case"], row["step"]
        snap = (args.tai if "/" in case else args.grid) / case / (step + ".bin")
        if hashlib.sha256(snap.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError(f"Unexpected hash for {snap}")
        kernels = args.kernels if i % 2 == 0 else args.kernels[::-1]
        out = subprocess.check_output([args.work.resolve() / "pilot", snap, str(args.limit), *kernels], text=True)
        return [[case, step, *r] for r in csv.reader(out.splitlines())]

    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["case", "step", "kernel", "limit", "visits", "leaves", "excluded", "cpu_s"])
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for result in pool.map(replay, enumerate(rows)):
            writer.writerows(result)
            sys.stdout.flush()


if __name__ == "__main__":
    main()
