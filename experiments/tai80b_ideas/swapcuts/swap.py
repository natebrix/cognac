"""Relabeling optimality cuts at tree nodes: violations and priced bounds.

Drives swap_probe (one process per instance). All matrices are symmetrized.
A cut for a location relabeling s is  g_s(Y) = f(Y) - f(Y^s) <= 0, with
f(Y^s) = <D^s, M>, M[i,j] = sum_kl F[k,l] Y[ik,jl]; for a facility relabeling t,
g_t(Y) = f(Y) - <F^t, N>, N[k,l] = sum_ij D[i,j] Y[ik,jl].
Pricing with mu >= 0 replaces D by D + sum mu_s (D - D^s) (or F likewise).
"""
import itertools
import subprocess
import numpy as np
from pathlib import Path
from qaplib import read, sym, transposition, relabel, REPO

WORK = Path("/home/user/work/swapcuts")


class Probe:
    def __init__(self, n, binary="swap_probe"):
        self.n = n
        self.name = f"tai{n}b"
        D, F, self.opt = read(self.name)
        self.D, self.F = sym(D), sym(F)
        self.cutoff = self.opt + 0.05
        self.dir = WORK / f"n{n}"
        self.tmp = self.dir / "tmp"
        self.tmp.mkdir(exist_ok=True)
        self.p = subprocess.Popen(
            [str(WORK / binary), str(REPO / "qaplib" / f"{self.name}.dat"),
             str(self.dir / "root.state"), repr(self.cutoff), f"{n}.par"],
            cwd=WORK, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        self.count = 0
        self._wait("ready")

    def _wait(self, word):
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("swap_probe ended")
            t = line.split()
            if t and t[0] == word and not (word == "result" and t[1].startswith("ancestor-")):
                return t

    def solve(self, fixes, first=60, cp=250, data=None, moments=True, ladd=None, ydump=False):
        """fixes: [(location, facility), ...]. data: (D', F') or None. Returns a dict.

        ladd: (sum of term magnitudes, (m^2+1)^2 symmetric matrix) added to the node's lifted
        objective (binary swap_probe_l only). ydump: also return the node's final Y.
        """
        self.count += 1
        tag = f"q{self.count}"
        fx = ",".join(f"{i}:{a}" for i, a in fixes) or "-"
        dpath = "-"
        if data is not None:
            dpath = str(self.tmp / f"{tag}.data")
            np.concatenate([data[0].ravel(), data[1].ravel()]).tofile(dpath)
        mpath = str(self.tmp / f"{tag}.mom") if moments else "-"
        lpath = ypath = "-"
        if ladd is not None:
            lpath = str(self.tmp / f"{tag}.ladd")
            with open(lpath, "wb") as f:
                np.array([ladd[0]]).tofile(f)
                np.ascontiguousarray(ladd[1]).tofile(f)
        if ydump:
            ypath = str(self.tmp / f"{tag}.y")
        self.p.stdin.write(f"{tag} {fx} {first} {cp} {dpath} {mpath} {lpath} {ypath}\n")
        self.p.stdin.flush()
        t = self._wait("result")
        out = {"fixes": list(fixes)}
        if "root" not in t:
            k = t.index("first")
            out.update(first=float(t[k+1]), first_iters=int(t[k+2]), best=float(t[t.index("best")+1]),
                       cut_iters=int(t[t.index("cut_iters")+1]), fathomed=int(t[t.index("fathomed")+1]),
                       cpu=float(t[t.index("cpu")+1]),
                       hist={int(a): float(b) for a, b in (x.split(":") for x in t[t.index("hist")+1:])})
        if moments:
            n = self.n
            v = np.fromfile(mpath).reshape(3, n, n)
            out.update(X=v[0], M=v[1], N=v[2])
            Path(mpath).unlink()
        if data is not None:
            Path(dpath).unlink()
        if ladd is not None:
            Path(lpath).unlink()
        if ydump:
            m = self.n - len(fixes)
            out["Y"] = np.fromfile(ypath).reshape(m*m + 1, m*m + 1)
            Path(ypath).unlink()
        return out

    def close(self):
        self.p.stdin.close()
        self.p.wait()


def perms_through(n, fixed, three=False):
    """Transpositions (and optionally 3-cycles) that move at least one index of `fixed`."""
    out = []
    for r in fixed:
        for s in range(n):
            if s != r and not (s in fixed and s < r):
                out.append(transposition(n, r, s))
    if three:
        for r in fixed:
            for s, t in itertools.permutations([x for x in range(n) if x not in fixed], 2):
                p = np.arange(n)
                p[r], p[s], p[t] = s, t, r
                out.append(p)
    return out


def free_transpositions(n, fixed):
    return [transposition(n, s, t) for s, t in itertools.combinations(
        [x for x in range(n) if x not in fixed], 2)]


def violations(P, res, side, perms):
    """g for each relabeling at the saved moments (objective units; > 0 is violated)."""
    if side == 0:
        f = (P.D * res["M"]).sum()
        return np.array([f - (relabel(P.D, p) * res["M"]).sum() for p in perms])
    f = (P.F * res["N"]).sum()
    return np.array([f - (P.F[np.ix_(p, p)] * res["N"]).sum() for p in perms])


def priced(P, side, perms, mu):
    """(D', F') for multipliers mu >= 0 on one side's relabelings."""
    D, F = P.D.copy(), P.F.copy()
    for p, m in zip(perms, mu):
        if m <= 0:
            continue
        if side == 0:
            D += m * (P.D - relabel(P.D, p))
        else:
            F += m * (P.F - P.F[np.ix_(p, p)])
    return D, F


def primal(P, res):
    return float((P.D * res["M"]).sum())


def moved(p):
    return [int(x) for x in np.nonzero(p != np.arange(len(p)))[0]]


def ascend(P, fixes, side, perms, base, steps, cp=250, scale=1.0, first=60, log=None):
    """Polyak ascent on one side's multipliers; each evaluation is a full node solve.

    mu <- max(0, mu + t g) on the cuts with g > 0 or mu > 0, t = scale (cutoff - lb) / |g|^2,
    restarted from the best point with a quarter of the step when the certified value falls.
    Returns the evaluations (dicts), best first is NOT implied: the caller takes the max.
    """
    mu = np.zeros(len(perms))
    cur, cur_mu, evals = base, mu.copy(), []
    for _ in range(steps):
        if cur["fathomed"]:
            break
        g = violations(P, cur, side, perms)
        d = np.where((g > 0) | (cur_mu > 0), g, 0.0)
        if not (d > 0).any():
            break
        mu = np.maximum(0, cur_mu + scale * (P.cutoff - cur["best"]) / (d ** 2).sum() * d)
        r = P.solve(fixes, first, cp, data=priced(P, side, perms, mu))
        act = sorted(((float(m), moved(p)) for p, m in zip(perms, mu) if m > 0), reverse=True)
        evals.append({"mu": act, "best": r["best"], "fathomed": r["fathomed"], "iters": r["first_iters"] + r["cut_iters"],
                      "cpu": r["cpu"], "maxg": float(g.max()), "violated": int((g > 0).sum())})
        if log:
            log(evals[-1])
        if r["best"] > cur["best"]:
            cur, cur_mu = r, mu.copy()
        else:
            scale /= 4
    return evals
