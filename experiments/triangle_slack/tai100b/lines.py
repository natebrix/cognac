"""Compare feasible child witnesses from line_probe.cpp --pool. NumPy and Python 3."""
from pathlib import Path
import subprocess
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
THRESHOLDS = (2000, 1000, 500, 200, 100)


def analyze(n, file, challenge=False):
    data = np.loadtxt(file, dtype=np.int64)
    name = f"tai{n}b"
    m, ref, *q = map(int, (ROOT / f"QAPSOLN/{name}.sln").read_text().split())
    raw = list(map(int, (ROOT / f"qaplib/{name}.dat").read_text().split()))
    assert raw[0] == n == m and len(q) == n and data.shape[1] == n+1
    a, b = np.array(raw[1:], dtype=np.int64).reshape(2, n, n)
    p = np.array(q) - 1
    e, perms = data[:, 0], data[:, 1:]
    assert len(np.unique(perms, axis=0)) == len(e)
    assert np.all(np.sort(perms, axis=1) == np.arange(n))
    assert (a*b[np.ix_(p,p)]).sum() == ref
    for start in range(0, len(e), 64):
        block = perms[start:start+64]
        cost = (a*b[block[:, :, None], block[:, None, :]]).sum(axis=(1,2))
        assert np.all(cost == e[start:start+64] + ref)
    best = np.full((n,n), 2**60, dtype=np.int64)
    for i in range(n):
        np.minimum.at(best[i], perms[:,i], e)
    assert best.max() < 2**60
    scores = np.vstack([best, best.T])
    ranks = np.sort(scores)
    label = lambda i: ("c" if i >= n else "r") + str(i % n)
    print(name, "challenged" if challenge else "first pass", "witnesses", len(e),
          "best excess", e.min())
    print("gap    witnesses   fewest / median / most occupied children over all lines")
    for k in THRESHOLDS:
        width = (ranks <= ref//k).sum(axis=1)
        print(f"{1/k:5.2%} {sum(e<=ref//k):8} {width.min():6} {np.median(width):7.1f} {width.max():6}")
    for pos in (2, 6):
        i = ranks[:, pos].argmax()
        print(f"Largest #{pos+1} excess  {label(i)}  {ranks[i,pos]:,}  {ranks[i,pos]/ref:.5%}")
    if n != 100:
        return
    for i in (28, 99, n+12, n+30, n+88):
        print(f"{label(i):4}", " ".join(f"{j}:{scores[i,j]}" for j in scores[i].argsort()[:8]))
    if challenge:
        region = [26, 27, 28, 29, 30, 99]
        for j in (88, 30):
            outside = np.where((perms[:,region] != j).all(axis=1))[0]
            index = outside[e[outside].argmin()]
            changes = " ".join(f"{i}:{v}" for i, v in enumerate(perms[index]) if p[i] != v)
            print(f"Best observed outside six for c{j}  +{e[index]:,}  {e[index]/ref:.5%}  {changes}")


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(exist_ok=True, parents=True)
    if "--reuse" not in sys.argv[2:]:
        subprocess.run(["c++", "-std=c++17", "-O3", HERE.parent / "tai80b/line_probe.cpp",
                        "-o", folder / "lines"], check=True)
    for n, extra in [(60, []), (80, []), (100, []), (100, ["c12","c88","r99"])]:
        file = folder / ("extra" if extra else f"p{n}")
        if "--reuse" not in sys.argv[2:]:
            with file.open("x") as out:
                subprocess.run([(folder / "lines").resolve(), "--pool", f"tai{n}b", *extra],
                               stdout=out, cwd=ROOT, check=True)
        analyze(n, file, bool(extra))
