"""Read the solver's node traces (QAP_NODE_TRACE, latest/bnb.C) and total the work under each node.

A trace line: node <depth> <fixes> <qpb> <dnn> <cut> <cutoff> <outcome> <rule> <line> <kids> <cpu>.
A source is a path (plain or .gz) or "git:BRANCH:PATH", read from the old repository /home/user/qap
(the archived experiment branches), so the scripts here need nothing copied out of git.
"""
import gzip
import io
import subprocess

OLD_REPO = "/home/user/qap"
LAB = "origin/claude/cool-babbage-ilnogj"


def read_bytes(src):
    if src.startswith("git:"):
        _, branch, path = src.split(":", 2)
        return subprocess.run(["git", "-C", OLD_REPO, "show", f"{branch}:{path}"],
                              check=True, capture_output=True).stdout
    with open(src, "rb") as f:
        return f.read()


def text_lines(src):
    b = read_bytes(src)
    if b[:2] == b"\x1f\x8b":
        b = gzip.decompress(b)
    return io.StringIO(b.decode()).read().splitlines()


def num(x):
    return None if x == "-" else float(x)


class Node:
    __slots__ = ("depth", "fixes", "qpb", "dnn", "cut", "cutoff", "outcome", "rule", "line",
                 "kids", "cpu", "sub_nodes", "sub_cpu")

    def best(self):
        """The node's last DNN bound: the cut phase's if it ran, else the first solve's, else QPB's."""
        for b in (self.cut, self.dnn, self.qpb):
            if b is not None:
                return b
        return None


def read_trace(src):
    """Nodes keyed by their fixes (a tuple of 'f:l' strings, () for the root). A key traced twice (a unit
    re-run after a lost instance) keeps the last line; P lines (discarded when popped) are skipped."""
    nodes = {}
    for ln in text_lines(src):
        p = ln.split()
        if not p or p[0] != "node" or len(p) < 12:
            continue
        if p[7] == "P":
            continue
        n = Node()
        n.depth = int(p[1])
        n.fixes = () if p[2] == "-" else tuple(p[2].split(","))
        n.qpb, n.dnn, n.cut, n.cutoff = num(p[3]), num(p[4]), num(p[5]), num(p[6])
        n.outcome, n.rule, n.line = p[7], p[8], p[9]
        n.kids = None if p[10] == "-" else int(p[10])
        n.cpu = float(p[11])
        nodes[n.fixes] = n
    total(nodes)
    return nodes


def total(nodes):
    """sub_nodes, sub_cpu: the node and everything traced under it."""
    for n in nodes.values():
        n.sub_nodes, n.sub_cpu = 0, 0.0
    for n in nodes.values():
        f = n.fixes
        for k in range(len(f) + 1):
            a = nodes.get(f[:k])
            if a is not None:
                a.sub_nodes += 1
                a.sub_cpu += n.cpu


def children(nodes, key):
    d = len(key)
    return [n for k, n in nodes.items() if len(k) == d + 1 and k[:d] == key]


def same_set(a, b):
    """Fix keys equal as sets of assignments (two orders of the same fixes are the same subproblem)."""
    return frozenset(a) == frozenset(b)
