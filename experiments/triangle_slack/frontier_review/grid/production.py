"""Check first-pass solver visits and the full remaining child set against the offline calls."""
import csv
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from report import require


def check(case, directory, archive):
    def read(file):
        if directory:
            return (directory/file).read_text()
        return archive.read(f"{case}/{file}").decode()

    with (HERE/"data"/(case+".csv")).open() as f:
        rows = [r for r in csv.DictReader(f) if r["method"] == "both"]
    col, = {int(r["col"]) for r in rows}
    n = read("nodes").split()
    require(n[7] == "B" and n[9] == f"c{col}", n)
    t = read("rc").split()
    rc = dict(zip(t[::2],t[1::2],strict=True))
    require(int(rc["children"]) == len(rows) == 43 and "retry_count" not in rc, case)
    for key,metric in (("child_nodes","visits"),("child_leaves","leaves")):
        require(int(rc[key]) == sum(int(r[metric]) for r in rows), key)
    remaining = {int(r["row"]) for r in rows if r["status"] == "limited"}
    require(len(remaining) == int(rc["child_limited"]) == int(n[10]) == 43-int(rc["excluded"]), case)
    actual = []
    for item in read("out.state").splitlines():
        if item.startswith("node "):
            fields = item.split()
            row = int(fields[5+49+6])
            require(fields[1] == "7" and 0 <= row < 49 and int(fields[5+row]) == col, item)
            actual.append(row)
    require(sorted(actual) == sorted(remaining), case)
    print(f"{case}  c{col}  {rc['child_nodes']} visits  {rc['excluded']} excluded  {len(actual)} identical survivors")


if __name__ == "__main__":
    if len(sys.argv) == 3:
        for case,path in zip(("c35","c7"),sys.argv[1:]):
            check(case,Path(path),None)
    else:
        with ZipFile(HERE/"data/production.zip") as z:
            for case in ("c35","c7"):
                check(case,None,z)
