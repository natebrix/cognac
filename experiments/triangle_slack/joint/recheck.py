"""Rebuild the dense certificate LAPs in different orders at the same final target."""
import csv
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent / "warm"))
from collect import cases
from residual import prepare
from transpose import reorder


def main(binary, warm, heldout):
    out = csv.writer(sys.stdout,lineterminator="\n")
    out.writerow("key order mode status visits leaves cpu".split())
    for tag, fix, folder in (("t60m40", "34:1", warm), ("h50m42", "25:48", heldout),
                             ("h60m40", "34:46", heldout), ("h60m40", "34:16", heldout)):
        study = "heldout" if tag[0]=="h" else "warm"
        case = cases(HERE.parent / study / "cases.csv")[tag]
        buf, poly, m, goal, *_ = prepare(folder,tag,fix,False,False,case)
        for name in ("original", "reverse", "transpose"):
            source = buf if name=="original" else reorder(buf,goal,name=="transpose")
            modes = ["2","7"] if tag!="h60m40" or fix!="34:46" else ["0","4","7"]
            result = subprocess.check_output([binary,"5000000","1","10","-","0",str(poly),*modes],
                                             input=source)
            raw = iter(csv.reader(result.decode().splitlines()))
            for line in raw:
                _,mode = next(raw)
                if line[3] not in ("limit","closed"):
                    raise ValueError("Unexpected outcome")
                out.writerow([tag+"."+fix.replace(":","-"),name,mode,line[3],*line[5:8]])
                sys.stdout.flush()


if __name__ == "__main__":
    main(*map(Path,sys.argv[1:]))
