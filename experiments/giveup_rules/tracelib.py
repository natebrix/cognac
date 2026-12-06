"""Read the solver's per-node traces (formats at the top of latest/bnb.C and in its QAP_DNN_TRACE block).

dnn(path)   one dict per DNN-bounded node (QAP_DNN_TRACE, optionally with "| hist it:best ...")
nodes(path) one dict per node taken off the stack (QAP_NODE_TRACE)
Both read plain or .gz files. A node's key is the frozenset of its "facility:location" fixes, which
both traces carry (the DNN trace sorted by facility, the node trace in the order they were made)."""
import gzip, re

def _open(path):
    return gzip.open(path, "rt") if path.endswith(".gz") else open(path)

R1 = re.compile(r'depth (\d+) fixes ?(.*?) \| first lb (\S+) primal (\S+) status (\S+) iters (\d+) cpu (\S+) warm (\d) pool (\d) kept (\d+) dropped (\d+)')
R2 = re.compile(r'\| cut 1 best (\S+) rounds (\d+) iters (\d+) cpu (\S+) status (\S+) cp \d+ active (\d+) stalled (\d+) gaveup (\d+)')
R3 = re.compile(r'\| cutoff (\S+) fathomed (\d) pool_out (\d+)')
RR = re.compile(r' retry (\d+) rlb (\S+)')

def dnn(path):
    out = []
    for l in _open(path):
        m = R1.search(l)
        if not m:
            continue
        fx = m.group(2).split()
        e = dict(depth=int(m.group(1)), key=frozenset(fx), lb=float(m.group(3)), primal=float(m.group(4)),
                 status=m.group(5), iters=int(m.group(6)), cpu=float(m.group(7)), warm=int(m.group(8)),
                 pool=int(m.group(9)), kept=int(m.group(10)), cut=0, cbest=None, crounds=0, cit=0, ccpu=0.0,
                 cstatus="", stalled=0, gaveup=0, retry=0, hist=[])
        r = RR.search(l)
        if r:
            e["retry"] = int(r.group(1))
        c = R3.search(l)
        e["cutoff"] = float(c.group(1)); e["fathomed"] = int(c.group(2)); e["pool_out"] = int(c.group(3))
        p = R2.search(l)
        if p:
            e.update(cut=1, cbest=float(p.group(1)), crounds=int(p.group(2)), cit=int(p.group(3)),
                     ccpu=float(p.group(4)), cstatus=p.group(5), stalled=int(p.group(7)), gaveup=int(p.group(8)))
        if "| hist" in l:
            e["hist"] = [(int(a), float(b)) for a, b in (t.split(":") for t in l.split("| hist")[1].split())]
        # shortfalls to the cutoff: after the first solve, and after the phase (if one ran)
        e["short"] = e["cutoff"] - e["lb"]
        e["left"] = (e["cutoff"] - max(e["cbest"], e["lb"])) if e["cut"] else e["short"]
        # how it ended: D first solve fathomed, C the phase fathomed, B neither (the node branches)
        e["fate"] = "D" if e["status"] == "fathomed" else ("C" if e["fathomed"] else "B")
        out.append(e)
    return out

def _f(x):
    return float("nan") if x == "-" else float(x)

def nodes(path):
    out = []
    for l in _open(path):
        t = l.split()
        if not t or t[0] != "node" or len(t) < 12:
            continue
        fx = [] if t[2] == "-" else t[2].split(",")
        out.append(dict(depth=int(t[1]), key=frozenset(fx), order=fx, qpb=_f(t[3]), dnn=_f(t[4]), cut=_f(t[5]),
                        cutoff=_f(t[6]), outcome=t[7], rule=t[8], line=t[9],
                        kids=0 if t[10] == "-" else int(t[10]), cpu=float(t[11])))
    return out

def parent_key(key, order=None):
    """the parent's key: with the node trace's order, the fixes less the last; else None"""
    if order:
        return frozenset(order[:-1])
    return None
