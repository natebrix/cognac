"""Write the QAPLIB optimum of taiNb as "facility at each location" (0-based), checked.

  python3 -I optfile.py N OUT"""
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geom import read, ROOT  # noqa: E402

n = int(sys.argv[1])
a, b = read(n)
t = (ROOT / f'QAPSOLN/tai{n}b.sln').read_text().replace(',', ' ').split()
best, p = int(t[1]), np.array(t[2:2 + n], int) - 1
for v in (p, np.argsort(p)):
    if (a * b[np.ix_(v, v)]).sum() == best:
        Path(sys.argv[2]).write_text(' '.join(map(str, v)) + '\n')
        print(f'tai{n}b optimum {best} verified')
        break
else:
    raise SystemExit('the listed permutation does not attain the listed value')
