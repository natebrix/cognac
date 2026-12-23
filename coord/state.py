"""Python reader and writer for the solver's state files (latest/state.h).

Shared by the coordinator and bench/parallel.py. Use the driver to identify
a problem and to format the statistics of a completed state.
"""
import collections
import os
import re
import shutil
import subprocess


class Warm:
    """A parent's Frank-Wolfe point (a "warm" line), shared by the nodes that
    start from it; written once per file, wherever its nodes go. Its last
    field is the parent's DNN state: "-", an inline token, or (state version
    9, docs/parent_state_store.md) "@<path>" into the parent-state store; a
    relative path is resolved against the file's directory on read (`ref` is
    then the absolute path) and written relative to the new file's directory
    when the store is under it."""
    __slots__ = ("text", "ref")

    def __init__(self, text, state_dir=None):
        self.ref = None
        head, _, last = text.rpartition(" ")
        if last.startswith("@"):
            path = last[1:]
            if not os.path.isabs(path) and state_dir is not None:
                path = os.path.normpath(os.path.join(state_dir, path))
            self.ref = path
            text = head + " @" + path
        self.text = text

    def line(self, state_dir, link_dir=None, inline=False):
        """the warm line for a file in state_dir: the reference made relative
        when it is under state_dir; with link_dir, the store file is first
        linked (or copied) into link_dir and the reference points there; with
        inline, the token itself replaces the reference."""
        if self.ref is None:
            return self.text
        head = self.text.rpartition(" ")[0]
        if inline:
            with open(self.ref) as f:
                return head + " " + f.readline().strip()
        ref = self.ref
        if link_dir is not None:
            dst = os.path.join(link_dir, os.path.basename(ref))
            if not os.path.exists(dst):
                os.makedirs(link_dir, exist_ok=True)
                try:
                    os.link(ref, dst)
                except OSError:
                    shutil.copy2(ref, dst)
            ref = dst
        rel = os.path.relpath(ref, state_dir)
        return head + " @" + (rel if not rel.startswith("..") else ref)


class State:
    """A parsed state file (format in latest/state.h). nodes is a list of
    (node line without its warm start index, Warm or None)."""

    ARRAYS = ["n_level", "f_level", "l_level", "e_level", "t_level", "n_strat",
              "t_strat", "rg_sum", "rg_sumsq"]
    # the arrays of doubles; every other array holds counts (version 7 adds
    # dnn_t_level and cut_t_level among the per-level DNN arrays)
    FLOATS = ("t_level", "t_strat", "rg_sum", "rg_sumsq", "dnn_time", "dnn_t_level", "cut_t_level", "sb_t_level")
    # version 10: DNN strong branching by level, the last arrays of the file
    SB = ("sb_n_level", "sb_s_level", "sb_i_level", "sb_t_level")

    def __init__(self, path):
        with open(path) as f:
            lines = [l.split() for l in f.read().splitlines() if l.strip()]
        it = iter(lines)
        self.magic = next(it)
        hdr = next(it)
        version = int(self.magic[1])
        if (self.magic[0] != "QAP-STATE" or not 1 <= version <= 11 or
                len(hdr) != (8 if version == 11 else 6) or hdr[:6:2] != ["n", "levels", "strategies"]):
            raise ValueError(f"{path}: invalid state header")
        self.problem = hdr[7] if version == 11 else None
        if version == 11 and (hdr[6] != "problem" or not re.fullmatch("[0-9a-f]{16}", self.problem)):
            raise ValueError(f"{path}: missing or malformed problem identity")
        self.n, self.levels, self.strategies = int(hdr[1]), int(hdr[3]), int(hdr[5])
        inc = next(it)
        self.obj, self.found, self.perm = float(inc[1]), int(inc[2]), inc[3:]
        self.root_bound = next(it)[1]
        c = next(it)
        self.counters = [int(x) for x in c[1:5]]
        t = next(it)
        self.times = [float(x) for x in t[1:3]]
        self.arrays = collections.OrderedDict()
        self.settings = None            # version 8: "settings <hash> [NAME=VALUE ...]", kept verbatim
        line = next(it)
        if line[0] == "settings":
            self.settings = line[1:]
            line = next(it)
        while line[0] not in ("warm_starts", "nodes"):
            conv = float if line[0] in self.FLOATS else int
            self.arrays[line[0]] = [conv(x) for x in line[1:]]
            line = next(it)
        if "dnn_counts" not in self.arrays:      # versions 1 and 2
            self.arrays["dnn_counts"] = [0, 0]
            self.arrays["dnn_time"] = [0.0]
        warms = []
        if line[0] == "warm_starts":            # version 2
            state_dir = os.path.dirname(os.path.abspath(path))
            warms = [Warm(" ".join(next(it)[1:]), state_dir) for _ in range(int(line[1]))]
            line = next(it)
        has_warm = version >= 2
        # the warm lines of versions 3-5 lack dnn_ext, the pool and the DNN state:
        # bring them to the current layout, since this file is rewritten in the
        # current version (worker-returned nodes carry current lines; one file
        # cannot mix layouts)
        for w in warms:
            if version < 4:
                w.text += " 0"
            if version < 5:
                w.text += " -"
            if version < 6:
                w.text += " -"
        self.nodes = []
        for _ in range(int(line[1])):
            f = next(it)
            w = int(f.pop()) if has_warm else -1
            self.nodes.append((" ".join(f), warms[w] if w >= 0 else None))
        if next(it, None) != ["end"]:
            raise ValueError(f"{path}: incomplete state file")

    def bind_problem(self, expected, allow_legacy=False):
        """Check before using even an empty frontier. Only explicit migration can add an ID."""
        if self.problem is None:
            if not allow_legacy:
                raise ValueError("checkpoint has no problem identity. Verify its source before using --allow-legacy-state")
            if self.settings is None:
                raise ValueError("upgrade pre-v8 checkpoints with the serial solver first")
            self.problem = expected
        elif self.problem != expected:
            raise ValueError("checkpoint belongs to a different problem or symmetry")

    def zero_stats(self):
        self.counters = [0, 0, 0, 0]
        self.times = [0.0, 0.0]
        for k, v in self.arrays.items():
            self.arrays[k] = [type(x)(0) for x in v]

    def add_stats(self, other):
        if self.problem != other.problem:
            raise ValueError("cannot merge statistics from a different problem or symmetry")
        self.counters = [a + b for a, b in zip(self.counters, other.counters)]
        self.times = [a + b for a, b in zip(self.times, other.times)]
        # an array only one side has (the strong-branching arrays, absent before version 10) is kept as it is
        for k in list(self.arrays) + [k for k in other.arrays if k not in self.arrays]:
            a, b = self.arrays.get(k), other.arrays.get(k)
            self.arrays[k] = list(b) if a is None else a if b is None else [x + y for x, y in zip(a, b)]

    def write(self, path, nodes=None, link_dir=None, inline=False):
        """link_dir: the store directory this file's DNN references point into
        (the referenced files are linked or copied there: a checkpoint and its
        warm/ directory travel together); inline: no references, every token in
        the file (a self-contained file for another machine)"""
        nodes = self.nodes if nodes is None else nodes
        state_dir = os.path.dirname(os.path.abspath(path))
        # Splitting or zeroing the counters must never downgrade a bound state.
        # Legacy files stay unbound until an explicit migration.
        version = 11
        if self.problem is None:
            version = 10 if "sb_n_level" in self.arrays else 9 if self.settings is not None else 7
        header = f"n {self.n} levels {self.levels} strategies {self.strategies}"
        out = [f"QAP-STATE {version}",
               header + (f" problem {self.problem}" if self.problem else ""),
               " ".join(["incumbent", repr(self.obj), str(self.found)] + list(self.perm)),
               f"root_bound {self.root_bound}",
               "counters " + " ".join(map(str, self.counters)),
               "times " + " ".join(repr(x) for x in self.times)]
        if self.settings is not None:
            out.append("settings " + " ".join(self.settings))
        # the strong-branching arrays close the statistics of a version 10 file (zeros for one
        # the files read did not all have) and are not in a version 7 or 9 one
        arrays = collections.OrderedDict((k, v) for k, v in self.arrays.items() if k not in self.SB)
        if version >= 10:
            for k in self.SB:
                arrays[k] = self.arrays.get(k) or [0.0 if k in self.FLOATS else 0] * len(self.arrays["n_level"])
        for k, v in arrays.items():
            out.append(" ".join([k] + [repr(x) if isinstance(x, float) else str(x) for x in v]))
        ids = {}
        for _, w in nodes:
            if w is not None and id(w) not in ids:
                ids[id(w)] = (len(ids), w)
        out.append(f"warm_starts {len(ids)}")
        out += ["warm " + w.line(state_dir, link_dir, inline) for _, w in sorted(ids.values(), key=lambda x: x[0])]
        out.append(f"nodes {len(nodes)}")
        out += [f"{t} {ids[id(w)][0] if w is not None else -1}" for t, w in nodes]
        out.append("end")
        os.makedirs(state_dir, exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w") as f:
            f.write("\n".join(out) + "\n")
        os.replace(tmp, path)


def symmetry_flags(flags):
    if "-s" not in flags:
        return []
    i = flags.index("-s")
    return list(flags[i:i+2])


def solver_problem_id(solver, instance, flags=()):
    """Use the driver's own QAP reader and symmetry lookup, even for an empty resume."""
    solver = os.path.abspath(solver)
    r = subprocess.run([solver, "--print-problem-id", *symmetry_flags(flags), os.path.abspath(instance)],
                       cwd=os.path.dirname(solver), capture_output=True, text=True)
    match = re.search(r"^problem ([0-9a-f]{16})$", r.stdout, re.M)
    if r.returncode or not match:
        raise ValueError(f"could not identify {instance}: {r.stdout[-500:]}{r.stderr[-500:]}")
    return match[1]


def solver_tables(solver, params, state, instance, flags=()):
    """The per-level tables of the solver's own report for a state file with
    no open nodes (bnbdrv -r prints the statistics it read and stops): the
    level table, the strategy breakdown and the gap table, and after a DNN run
    the DNN, cut-phase and fathoms-by-cause tables. "" if the solver fails."""
    solver = os.path.abspath(solver)
    try:
        # statistics only, so the policy flags the run used need not be repeated: --allow-settings-change
        r = subprocess.run([solver, "--allow-settings-change", "-p", params, *symmetry_flags(flags),
                            "-r", os.path.abspath(state), os.path.abspath(instance)],
                           cwd=os.path.dirname(solver), capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.SubprocessError):
        return ""
    i = r.stdout.find("\nlevel ")
    return r.stdout[i + 1:].rstrip() + "\n" if r.returncode == 0 and i >= 0 else ""
