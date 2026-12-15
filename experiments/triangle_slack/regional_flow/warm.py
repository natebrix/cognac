"""Check the regional cut on saved tai80b Y iterates, without running the solver.

By default look for the original full and peak pilots under ~/Downloads.
Pass the original tai80b-full-XXXXXX folder to override the first location.
For the much earlier Linux states, use --short /path/to/wide/warm.
"""
import argparse
from base64 import b64decode
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from struct import unpack_from
from zipfile import ZipFile

PILOT = Path(__file__).resolve().parents[1] / "tai80b"
N, K, KEY = 80, 6, 49
MINIMUM, EXCLUDING = 185318, 199859  # ../tai100b/structure.txt


def read_y(token, n):
    """Stream fp32 rows of triu(Y) after triu(Z), latest/state.C."""
    with token.open("rb") as f:
        head = f.read(96).split(b":", 4)
        if len(head) != 5 or head[0] != b"dnn32" or int(head[1]) != n or head[3] != b"1":
            raise ValueError("Expected a 32-bit DNN state containing Y")
        size = n*n + 1
        offset = 4 * (size*(size+1)//2)
        header = 96 - len(head[4])
        for length in range(size, 0, -1):
            blocks, skip = divmod(offset, 3)
            f.seek(header + 4*blocks)
            data = b64decode(f.read(4*((skip + 4*length + 2)//3)), validate=True)
            yield unpack_from(f"<{length}f", data, skip)
            offset += 4*length


def aggregate(rows, n, k):
    """S is the suffix of k rows even after deleting a fixed location.

    Return the first and second moments of facility indicators z for S
    and u for its complement. Only O(n^2) working memory.
    """
    y00, *x = next(rows)
    if y00 != 1 or not all(map(isfinite, x)):
        raise ValueError("Invalid first row")
    r = range(n)
    boundary = (n-k)*n
    z = [sum(x[boundary+a::n]) for a in r]
    u = [sum(x[a:boundary:n]) for a in r]
    err = max(abs(sum(x[i*n:i*n+n])-1) for i in r)
    col = max(abs(z[a]+u[a]-1) for a in r)
    ss, so, oo = ([[0.]*n for _ in r] for _ in range(3))
    diag = 0.
    # Index 1+i*n+a is location i, facility a (latest/dnn.C).
    for t, row in enumerate(rows):
        a = t % n
        diag = max(diag, abs(row[0]-x[t]))
        outside = t < boundary
        end = boundary-t if outside else len(row)
        g = oo if outside else ss
        g[a][a] -= row[0]/2  # mirrored in the symmetrization below
        for b in r:
            g[a][b] += sum(row[(b-a) % n:end:n])
            if outside:
                so[b][a] += sum(row[end+b::n])

    def sym(g):
        return [[g[a][b]+g[b][a] for b in r] for a in r]

    ss, oo = sym(ss), sym(oo)
    # The defect here directly measures the identity used to change forms.
    pair = max(abs(ss[a][b] + so[a][b] - z[a]) for a in r for b in r)
    print(f"Max absolute defects   row {err:.6g}   column {col:.6g}   "
          f"diag vs first {diag:.6g}   SS+SO vs z {pair:.6g}")
    return z, u, ss, so, oo


def centered(z, u, ss, so, oo, k):
    """Apply X -> J/n + P X P to BOTH factors of Y, P=I-J/n, J all ones.

    For z = X' 1_S, the corrected z is p*1 + P v with v=(1-p)z-pu.
    This imposes assignment sums only. It can break other constraints.
    """
    n = len(z)
    r = range(n)
    p = k/n
    v = [(1-p)*z[a] - p*u[a] for a in r]
    mean = sum(v)/n
    w = [x-mean for x in v]
    vv = [[(1-p)**2*ss[a][b] + p*p*oo[a][b] - p*(1-p)*(so[a][b]+so[b][a])
           for b in r] for a in r]
    h = [sum(row)/n for row in vv]
    grand = sum(h)/n
    second = [[vv[a][b]-h[a]-h[b]+grand + p*(p+w[a]+w[b]) for b in r] for a in r]
    return [p+x for x in w], second


def evaluate(token, fix, flow):
    """Extend the free moments to the fixed facility using its known side."""
    i, j = fix if fix else (-1, -1)
    free = [a for a in range(N) if a != j]
    n = len(free)
    inside = i >= N-K
    k = K - inside
    z, u, ss, so, oo = aggregate(read_y(token, n), n, k)
    zc, ssc = centered(z, u, ss, so, oo, k)

    def internal(x, second):
        # Sum the full degrees in S, then deduct both orientations inside S.
        val = sum(sum(flow[a])*x[t] for t, a in enumerate(free))
        val -= sum(flow[a][b]*second[t][s] for t, a in enumerate(free) for s, b in enumerate(free))
        if inside:
            val += sum(flow[j]) - 2*sum(flow[j][a]*x[t] for t, a in enumerate(free))
        return val

    cross = sum(flow[a][b]*so[t][s] for t, a in enumerate(free) for s, b in enumerate(free))
    if fix:
        cross += sum(flow[j][a]*(u if inside else z)[t] for t, a in enumerate(free))
    # The CP projector uses diagonal first moments, not row zero.
    zd = [ss[a][a] for a in range(n)]
    print("form                 F(Y)        z49         RHS       slack")
    for name, x, f in (("crossing", z, cross), ("internal", z, internal(z, ss)),
                       ("CP diagonal", zd, internal(zd, ss)),
                       ("centered", zc, internal(zc, ssc))):
        key = float(inside) if j == KEY else x[free.index(KEY)]
        rhs = EXCLUDING - (EXCLUDING-MINIMUM)*key
        if not isfinite(f):
            raise ValueError("Nonfinite flow")
        print(f"{name:12} {f:12.2f} {key:10.6f} {rhs:11.2f} {f-rhs:+11.2f}")


def match(folders, record):
    for folder in folders:
        for token in folder.glob("*.dnn"):
            if token.stat().st_size != record["warm_bytes"]:
                continue
            digest = sha256()
            with token.open("rb") as f:
                for block in iter(lambda: f.read(1024*1024), b""):
                    digest.update(block)
            if digest.hexdigest() == record["warm_sha256"]:
                return token


def main(source, short):
    name = "qaplib/tai80b.dat"
    content = (PILOT.parents[2] / name).read_bytes()
    with ZipFile(PILOT / "full.zip") as archive:
        hashes = {path: h for h, path in (line.split() for line in archive.read("inputs.sha256").decode().splitlines())}
    if sha256(content).hexdigest() != hashes[name]:
        raise ValueError("tai80b input differs from the pilot")
    n, *data = map(int, content.split())
    if n != N or len(data) != 2*n*n:
        raise ValueError("Invalid tai80b input")
    b = data[n*n:]
    flow = [[b[a*n+j] + b[j*n+a] for j in range(n)] for a in range(n)]
    if short:
        records = json.loads((PILOT / "short.json").read_text())
        cases = [(records["wide"], [source]), (records["path"], [source])]
    else:
        base = source.parent if source else Path.home() / "Downloads"
        folders = [source] if source else sorted(base.glob("tai80b-full-*"))
        wide = [p / "wide/warm" for p in folders]
        with ZipFile(PILOT / "full.zip") as archive:
            cases = [(json.loads(archive.read(f"wide/{name}.json")), wide) for name in ("root", "path")]
        with ZipFile(PILOT / "peak.zip") as archive:
            cases.append((json.loads(archive.read("6-49.json")), sorted(base.glob("tai80b-peak-*/6-49/warm"))))
    print("tai80b   S = 74..79   negative slack indicates a violation on the stored iterate only.")
    print("Centering enforces assignment sums. None of these figures is a certified bound.")
    for idx, (record, folders) in enumerate(cases):
        label = record["node"].split()[2]
        token = match(folders, record)
        if token is None:
            if idx == 0:
                raise SystemExit("No matching root. See --help for the expected folder.")
            print(f"Skipping {label} (matching child state unavailable).")
            continue
        steps = record["dnn"].split("iters ")[-1].split()[0]
        print(f"\n{'Short' if short else 'Full'} pilot   {label if idx else 'root'}   "
              f"{steps} CP steps   matched SHA-256 {record['warm_sha256'][:12]}")
        evaluate(token, tuple(map(int, label.split(":"))) if idx else None, flow)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, nargs="?", help="original tai80b-full-XXXXXX folder")
    parser.add_argument("--short", action="store_true", help="instead pass the short pilot's warm directory")
    args = parser.parse_args()
    if args.short and args.source is None:
        parser.error("--short needs the short pilot's warm directory")
    main(args.source, args.short)
