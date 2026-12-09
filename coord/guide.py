"""Guided search order (QAP_GUIDE_FILE, latest/bnb.C): prioritize nodes along the path
to a known solution permutation so a run starting above the best known (e.g. opt + 2)
enumerates and publishes the optimum at the very start of the search.

Purely search order: never prunes a node, never injects an incumbent, and leaves the
settings hash and proof validity untouched. Once the run's incumbent reaches the guide's
target objective, guidance turns itself off automatically."""
from .common import objective


def read_sln(path):
    """Read a QAPLIB .sln file -> (n, obj, perm_0based)."""
    with open(path) as f:
        toks = f.read().split()
    if len(toks) < 2:
        raise ValueError(f"{path}: expected 'n obj perm...'")
    n = int(toks[0])
    obj = int(toks[1]) if toks[1].lstrip("-").isdigit() else float(toks[1])
    if len(toks) < 2 + n:
        raise ValueError(f"{path}: expected {n} permutation entries, got {len(toks) - 2}")
    raw = [int(x) for x in toks[2:2 + n]]
    # QAPLIB .sln files are 1-based (1..n); accept 0-based (0..n-1) if already so
    if sorted(raw) == list(range(1, n + 1)):
        perm = [x - 1 for x in raw]
    elif sorted(raw) == list(range(n)):
        perm = raw
    else:
        raise ValueError(f"{path}: not a permutation of 1..{n}")
    return n, obj, perm


def grid_automorphisms(M):
    """Exact automorphisms of n x n matrix M arising from rectangular or square
    grid symmetries (row/column flips, and transpose when R == C) across all
    factorizations R * C == n."""
    n = len(M)
    autos = {tuple(range(n))}
    for R in range(1, n + 1):
        if n % R:
            continue
        C = n // R
        for tr in ((0, 1) if R == C else (0,)):
            for fr in (0, 1):
                for fc in (0, 1):
                    g = tuple(
                        ((R - 1 - (c if tr else r)) if fr else (c if tr else r)) * C
                        + ((C - 1 - (r if tr else c)) if fc else (r if tr else c))
                        for idx in range(n)
                        for r, c in (divmod(idx, C),)
                    )
                    if g in autos:
                        continue
                    ok = True
                    for i in range(n):
                        gi = g[i]
                        Mi = M[i]
                        Mgi = M[gi]
                        for j in range(n):
                            if Mgi[g[j]] != Mi[j]:
                                ok = False
                                break
                        if not ok:
                            break
                    if ok:
                        autos.add(g)
    return autos


def build_guide(inst, sln_path):
    """Build a verified guide dict {"obj", "perms", "sln"} for instance (n, A, B, C)
    from a QAPLIB .sln file. Auto-detects direct vs. inverted orientation (handles both
    normal and transposed .dat files) and expands exact grid-symmetry images whose
    recomputed objective equals the solution's."""
    import os

    n, A, B, _ = inst
    sn, obj, p = read_sln(sln_path)
    if sn != n:
        raise ValueError(f"guide {sln_path}: n={sn} does not match instance n={n}")
    inv = [0] * n
    for i, j in enumerate(p):
        inv[j] = i
    tol = 1e-9 * max(1.0, abs(obj))
    bases = [q for q in (p, inv) if abs(objective(inst, q) - obj) <= tol]
    if not bases:
        vp, vi = objective(inst, p), objective(inst, inv)
        raise ValueError(
            f"guide {sln_path}: objective {obj} matches neither perm ({vp}) nor inverse ({vi}) on this instance"
        )
    aA = grid_automorphisms(A)
    aB = grid_automorphisms(B)
    imgs = set()
    for q in bases:
        for gB in aB:
            for gA in aA:
                img = tuple(gB[q[gA[i]]] for i in range(n))
                if abs(objective(inst, img) - obj) <= tol:
                    imgs.add(img)
    return {"obj": obj, "perms": [list(x) for x in sorted(imgs)], "sln": os.path.basename(sln_path)}


def format_guide(guide):
    """Serialize a guide dict for QAP_GUIDE_FILE."""
    lines = [repr(guide["obj"])]
    for perm in guide["perms"]:
        lines.append(" ".join(map(str, perm)))
    return "\n".join(lines) + "\n"


def node_matches_guide(node, guide, n):
    """True when a state-file node tuple (line, warm) is compatible with at least one
    permutation image in guide."""
    if not guide or not guide.get("perms"):
        return False
    t = node[0].split()
    fixed = [(r, int(t[5 + r])) for r in range(n) if int(t[5 + r]) >= 0]
    for perm in guide["perms"]:
        if all(perm[r] == c for r, c in fixed):
            return True
    return False


def guide_active(run):
    """True when the run carries a guide and its incumbent has not yet reached guide.obj."""
    if not run:
        return False
    guide = run.get("guide")
    if not guide or not guide.get("perms"):
        return False
    inc = run.get("incumbent", {}).get("obj", float("inf"))
    return inc > guide["obj"] + 1e-9
