"""Shared pieces of the membership-tree study: instance data, the location hierarchy
(no knowledge of the optimum), mask propagation, and the client of the native bound server
(mnode.C). Rows are locations (first matrix, clustered distances), columns facilities (flows);
allowed[i, j] says location i may take facility j."""
import itertools
import os
import subprocess
import numpy as np

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
WORK = os.environ.get("MEMBERSHIP_WORK", "/home/user/work/membership")


def read_instance(name):
    t = open(f"{REPO}/qaplib/{name}.dat").read().split()
    n = int(t[0])
    v = np.array(t[1:1 + 2 * n * n], dtype=float)
    return v[:n * n].reshape(n, n), v[n * n:].reshape(n, n)


def read_solution(name):
    t = open(f"{REPO}/QAPSOLN/{name}.sln").read().replace(",", " ").split()
    return int(t[1]), np.array([int(x) - 1 for x in t[2:]])   # p[location] = facility


def objective(A, B, p):
    return float((A * B[np.ix_(p, p)]).sum())


# ---- location hierarchy -------------------------------------------------------------------

def clusters(A, frac=0.1):
    """Components of the graph joining locations at distance <= frac * max distance
    (the rule of grouped/design.py)."""
    D = (A + A.T) / 2
    n = len(D)
    thr = frac * D.max()
    lab = -np.ones(n, int)
    out = []
    for i in range(n):
        if lab[i] >= 0:
            continue
        lab[i] = len(out)
        stack, comp = [i], []
        while stack:
            u = stack.pop()
            comp.append(u)
            for w in np.where((D[u] <= thr) & (lab < 0))[0]:
                lab[w] = len(out)
                stack.append(int(w))
        out.append(sorted(comp))
    return out


def bisect(A, S, how):
    """Two parts of the location set S. 'sl': cut the longest edge of its minimum spanning tree
    (the top split of single linkage). 'bal': halves along the first principal coordinate of
    its distances (classical scaling), sizes differing by at most one."""
    S = list(S)
    D = ((A + A.T) / 2)[np.ix_(S, S)]
    k = len(S)
    if k == 2:
        return [[S[0]], [S[1]]]
    if how == "sl":
        intree, d, link = [0], D[0].copy(), np.zeros(k, int)
        d[0] = np.inf
        edges = []
        for _ in range(k - 1):
            j = int(np.argmin(d))
            edges.append((d[j], int(link[j]), j))
            closer = D[j] < d
            link[closer] = j
            d = np.minimum(d, D[j])
            intree.append(j)
            d[intree] = np.inf
        edges.sort()
        keep = edges[:-1]
        lab = list(range(k))

        def find(x):
            while lab[x] != x:
                x = lab[x]
            return x
        for _, a, b in keep:
            lab[find(a)] = find(b)
        r0 = find(0)
        return [[S[i] for i in range(k) if find(i) == r0], [S[i] for i in range(k) if find(i) != r0]]
    J = np.eye(k) - 1.0 / k
    G = -0.5 * J @ (D ** 2) @ J
    w, V = np.linalg.eigh(G)
    order = np.argsort(V[:, -1], kind="stable")
    half = k // 2
    return [sorted(S[i] for i in order[:half]), sorted(S[i] for i in order[half:])]


class Hierarchy:
    """children(S): the parts of a hierarchy set. Top: the clusters. Below: 'cell' splits a
    cluster straight into its locations; 'sl' and 'bal' split in two (bisect)."""

    def __init__(self, A, how="bal"):
        self.A, self.how = A, how
        self.top = clusters(A)
        self.memo = {}

    def children(self, S):
        S = tuple(S)
        if S not in self.memo:
            if len(S) == len(self.A) and len(self.top) > 1:
                parts = self.top
            elif self.how == "cell":
                parts = [[i] for i in S]
            else:
                parts = bisect(self.A, S, self.how)
            self.memo[S] = [tuple(sorted(p)) for p in parts]
        return self.memo[S]

    def split(self, allowed_rows):
        """The parts of a facility's allowed set at the first hierarchy level that separates it."""
        cur = set(allowed_rows)
        H = tuple(range(len(self.A)))
        while True:
            parts = [sorted(cur & set(c)) for c in self.children(H)]
            parts = [p for p, c in zip(parts, self.children(H)) if p]
            if len(parts) >= 2:
                return parts
            H = next(c for c in self.children(H) if cur & set(c))
            if len(H) == 1:
                return [sorted(cur)]


# ---- mask propagation ---------------------------------------------------------------------

def propagate(allowed):
    """All-different filtering (Regin): drop every cell that is in no perfect matching of the
    allowed cells. Returns the filtered mask, or None when there is no perfect matching."""
    n = len(allowed)
    match_col = -np.ones(n, int)   # column -> row

    def augment(i, seen):
        for j in np.where(allowed[i])[0]:
            if not seen[j]:
                seen[j] = True
                if match_col[j] < 0 or augment(match_col[j], seen):
                    match_col[j] = i
                    return True
        return False
    for i in range(n):
        if not augment(i, np.zeros(n, bool)):
            return None
    col_of = np.empty(n, int)
    col_of[match_col] = np.arange(n)
    # row i reaches row k when i may take k's matched column; cells within a strongly
    # connected component (or matched) are exactly those in some perfect matching
    R = allowed[:, col_of] | np.eye(n, dtype=bool)
    for k in range(n):
        R |= np.outer(R[:, k], R[k])
    ok = R & R.T
    out = np.zeros_like(allowed)
    out[:, col_of] = ok & allowed[:, col_of]
    return out


def restrict(allowed, j, rows):
    """A child: facility j only at the given locations, then propagation."""
    a = allowed.copy()
    a[:, j] = False
    a[list(rows), j] = True
    a &= allowed
    return propagate(a)


def free_lines(allowed):
    rows = np.where(allowed.sum(1) > 1)[0]
    cols = np.where(allowed.sum(0) > 1)[0]
    return rows, cols


def enumerate_exact(A, B, allowed, limit=5040):
    """Exact minimum over the permutations of a (propagated) mask with few free lines, or
    None when there are too many to list."""
    n = len(allowed)
    rows, cols = free_lines(allowed)
    p = -np.ones(n, int)
    for i in range(n):
        if allowed[i].sum() == 1:
            p[i] = int(np.argmax(allowed[i]))
    m = len(rows)
    if m > 7:
        return None
    best, arg = np.inf, None
    for perm in itertools.permutations(range(m)):
        if all(allowed[rows[a], cols[perm[a]]] for a in range(m)):
            q = p.copy()
            q[rows] = cols[list(perm)]
            v = objective(A, B, q)
            if v < best:
                best, arg = v, q
    return best, arg


# ---- the native server --------------------------------------------------------------------

class Server:
    def __init__(self, name, cutoff, regions=None, log=None):
        n = int(name[3:5])
        regions = regions or f"{WORK}/{n}.txt"
        env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
        self.n = n
        self.p = subprocess.Popen(
            ["nice", "-n", "10", f"{WORK}/mnode", f"{REPO}/qaplib/{name}.dat", repr(cutoff), regions],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env)
        self.log = open(log, "a") if log else None

    def _send(self, line):
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()

    def _line(self):
        while True:
            s = self.p.stdout.readline()
            if not s:
                raise RuntimeError("server died")
            if s.startswith(("res", "rows", "cols", "x", "error", "dropped", "saved", "loaded")):
                return s.split()

    def _result(self):
        t = self._line()
        if t[0] == "error":
            raise RuntimeError(" ".join(t))
        n = self.n
        r = dict(id=int(t[1]), m=int(t[2]), first_lb=float(t[3]), first_it=int(t[4]), cut_lb=float(t[5]),
                 cut_it=int(t[6]), status=t[7], cpu=float(t[8]), kept=int(t[9]), retried=int(t[10]))
        r["lb"] = max(r["first_lb"], r["cut_lb"])
        rows = [int(x) for x in self._line()[1:]]
        cols = [int(x) for x in self._line()[1:]]
        xs = [float(x) for x in self._line()[1:]]
        r["rows"], r["cols"] = rows, cols
        if xs:
            X = np.zeros((n, n))
            X[np.ix_(rows, cols)] = np.array(xs).reshape(len(rows), len(cols))
            r["x"] = X    # free lines only; diagnostic, never a bound
        if self.log:
            self.log.write(" ".join(t) + "\n")
            self.log.flush()
        return r

    def root(self, nid, first, cp):
        self._send(f"root {nid} {first} {cp}")
        return self._result()

    def node(self, nid, parent, first, cp, keep, allowed):
        mask = "".join("1" if v else "0" for v in allowed.reshape(-1))
        self._send(f"node {nid} {parent} {first} {cp} {int(keep)} {mask}")
        return self._result()

    def drop(self, nid):
        self._send(f"drop {nid}")
        self._line()

    def save(self, nid, path):
        self._send(f"save {nid} {path}")
        self._line()

    def load(self, nid, path):
        self._send(f"load {nid} {path}")
        t = self._line()
        if t[0] == "error":
            raise RuntimeError(" ".join(t))

    def loadstate(self, nid, path, lb=None):
        self._send(f"loadstate {nid} {path}" + (f" {lb!r}" if lb is not None else ""))
        t = self._line()
        if t[0] == "error":
            raise RuntimeError(" ".join(t))

    def close(self):
        self.p.stdin.close()
        self.p.wait()
