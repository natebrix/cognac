#!/usr/bin/env python3
"""Matched depth-one probes for tai80b. Run from a local Cognac checkout, on the pilot Mac."""
import argparse
import csv
import fcntl
from hashlib import sha256
import io
import json
import math
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import subprocess
import sys
from tempfile import mkdtemp
import time
from zipfile import ZipFile, ZIP_DEFLATED

REV = "5cd9e8df8b1e832d34e21be7c2af0cd1dd337d9d"
RECORDS = "f0c443f702f542f757c384c0aa8933998da2c56c"
EXP = Path("experiments/triangle_slack/tai80b")
# rank, r6 location, c7 facility, inverse sampling probability
DRAW = [(2, 37, 76, 3), (1, 0, 74, 3), (20, 50, 27, 7),
        (10, 20, 21, 7), (25, 49, 28, 30), (72, 10, 4, 30)]
ARCHIVE = {"6:0": ("full", "wide/path.json"), "6:37": ("nearby", "6-37.json"),
           "6:49": ("peak", "6-49.json")}
POLICY = "fa7b7422111ce50c"
UB = 818415044


def say(*args):
    print(time.strftime("%H:%M:%S"), *args, flush=True)


def require(test, why):
    if not test:
        raise ValueError(why)


def digest(file):
    h = sha256()
    with file.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def dump(obj):
    return json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n"


def save(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(dump(obj))
    tmp.replace(path)


def env():
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("QAP_", "DNN_"))}
    return dict(clean, VECLIB_MAXIMUM_THREADS="1", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")


def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args])


def archives(repo):
    try:
        files = {key: git(repo, "show", f"{RECORDS}:{EXP}/{key}.zip")
                 for key in ("full", "nearby", "peak")}
    except subprocess.CalledProcessError:
        raise ValueError("Run from ~/dev/cognac. If the old commits are missing, fetch origin research/triangle-slack.")
    old = {}
    with ZipFile(io.BytesIO(files["full"])) as z:
        require(z.read("revision.txt").decode().strip() == REV, "Pilot revision mismatch")
        manifest = z.read("inputs.sha256")
        root = json.loads(z.read("wide/root.json"))
        par = z.read("wide/pilot.par")
    for fix, (key, name) in ARCHIVE.items():
        with ZipFile(io.BytesIO(files[key])) as z:
            prefix = "wide/" if key == "full" else ""
            require(z.read("inputs.sha256") == manifest and z.read(prefix+"pilot.par") == par
                    and json.loads(z.read(prefix+"root.json")) == root, "Inconsistent archived pilots")
            old[fix] = json.loads(z.read(name))
            validate(old[fix], fix)
    hashes = {line.split()[1]: line.split()[0] for line in manifest.decode().splitlines()}
    require(root["settings"] == POLICY, "Unexpected archived root policy")
    return hashes, root, old


def setup(repo, lab, hashes):
    """Extract one revision without switching, cleaning or building in the user's tree."""
    src = lab / "src"
    lock = lab / "build.json"
    if not src.exists():
        say("Preparing isolated pilot revision", REV[:8])
        tmp = Path(mkdtemp(prefix="build-", dir=lab))
        tar = git(repo, "archive", REV, "Makefile", "latest", "coord", "bench/*.py",
                  "qaplib/tai80b.dat", "QAPSOLN/tai80b.sln", str(EXP))
        subprocess.run(["tar", "-xf", "-", "-C", tmp], input=tar, check=True)
        existing = repo / "latest/bnbdrv"
        if existing.is_file() and digest(existing) == hashes["latest/bnbdrv"]:
            say("Matched the pilot executable in the checkout.")
            shutil.copy2(existing, tmp / "latest/bnbdrv")
        else:
            say("Building the pinned solver under", lab)
            with (lab / "build.log").open("w") as f:
                subprocess.run(["make", "-j4", "solver"], cwd=tmp, env=env(),
                               stdout=f, stderr=subprocess.STDOUT, check=True)
        save(lock, {"revision": REV, "sha256": digest(tmp / "latest/bnbdrv")})
        tmp.rename(src)
    info = json.loads(lock.read_text())
    require(info["revision"] == REV, "Wrong lab revision")
    solver = src / "latest/bnbdrv"
    verify(src, hashes, info["sha256"])
    out = subprocess.check_output([solver, "-p", src / EXP / "pilot.par", "--print-settings"],
                                  cwd=solver.parent, text=True, env=env())
    require(re.search(r"^settings \d+ hash " + POLICY + r"\b", out, re.M), "Wrong solver settings")
    sys.path.insert(0, str(src / EXP))
    import pilot
    require(pilot.ROOT == src and pilot.UB == UB and pilot.score("tai80b") == UB-1, "Wrong pilot")
    return pilot, info["sha256"]


def verify(src, hashes, binary):
    for name, expected in hashes.items():
        if name == "latest/bnbdrv":
            expected = binary
        require(digest(src / name) == expected, "Changed lab input: " + name)


def fields(text):
    t = text.split()
    return dict(zip(t[::2], t[1::2]))


def validate(r, fix):
    line = r["node"].split()
    require(r["settings"] == POLICY and len(line) == 12 and line[:3] == ["node", "1", fix],
            f"{fix}: unexpected settings or processed node")
    require(line[7] in ("B", "C", "D", "Q") and
            r["children"] == (int(line[10]) if line[7] == "B" else 0), f"{fix}: inconsistent frontier")
    # A legitimate dnn.retry can drop the pool after the initial warm attempt.
    require(f" depth 1 fixes {fix} |" in r["dnn"] and " warm 1 " in r["dnn"],
            f"{fix}: missing the parent warm start")
    met = fields(r["metrics"])
    require(met["rc"] == "0" and all(0 < float(x) < math.inf for x in
            [met["process_s"], met["wall_s"], r["solver_cpu_s"]]), f"{fix}: invalid timing")
    if r["objective"] is None:
        require(float(line[6]) == UB-0.95, f"{fix}: cutoff changed")
    if "survivors" in r:
        require(len(set(r["survivors"])) == len(r["survivors"]) == r["children"],
                f"{fix}: duplicate or missing grandchild")


def frontier(state):
    """Check the state's inherited bound, shared warm payload, and full r6 frontier."""
    require(state.n == 80 and not state.found and state.obj == UB and state.counters[0] == 1
            and state.settings[0] == POLICY and abs(float(state.root_bound)-610181274.1633) < .001
            and len(state.nodes) == 80, "Unexpected wide root header or frontier size")
    warm = state.nodes[0][1]
    bycol = {}
    for line, w in state.nodes:
        row = line.split()
        require(w is warm and warm and warm.ref and len(row) == 165 and row[:2] == ["node", "1"]
                and row[4] == "1" and row[85:] == ["6"] + ["-1"]*79, "Bad r6 history or warm start")
        col = int(row[11])
        require(row[5:85] == ["-1"]*6 + [str(col)] + ["-1"]*73 and col not in bycol,
                "Bad r6 assignment")
        bycol[col] = (line, warm)
    require(sorted(bycol) == list(range(80)), "Incomplete r6 frontier")
    bounds = {float(line.split()[2]) for line, _ in state.nodes}
    require(len(bounds) == 1 and 0 < min(bounds) < UB, "Inconsistent inherited bound")
    inherited = min(bounds)
    require(all(float(node[0].split()[3]) <= inherited for node in bycol.values()),
            "A row prediction exceeds the inherited bound. Stop for review.")
    lines = [line for line, _ in state.nodes] + [warm.text.rpartition(" ")[0]]
    return bycol, sha256("\n".join(lines).encode()).hexdigest()


def archived_root(pilot, lab, source, expected):
    """Keep a private copy so the original lab may move or be archived."""
    if source:
        folders = [source if source.name == "wide" else source / "wide"]
    else:
        folders = sorted((Path.home() / "Downloads").glob("tai80b-full-*/wide"))
    for wide in folders:
        try:
            s = pilot.State(wide / "root.state")
            nodes, fingerprint = frontier(s)
            require(fingerprint == expected["frontier_sha256"], "frontier digest mismatch")
            warm = nodes[0][1]
            # Both pilot arms shipped the same token. Only the wide frontier is valid here.
            options = [Path(warm.ref), *wide.glob("warm/*.dnn"), *wide.parent.glob("control/warm/*.dnn")]
            token = next((f for f in dict.fromkeys(options) if f.is_file() and
                          f.stat().st_size == expected["warm_bytes"] and digest(f) == expected["warm_sha256"]), None)
            require(token, "missing or different warm file")
        except (OSError, ValueError, AssertionError, IndexError, StopIteration) as e:
            say("Skipping", wide, "-", e)
            continue
        say("Matched the archived wide root in", wide)
        tmp = Path(mkdtemp(prefix="import-", dir=lab))
        (tmp / "warm").mkdir()
        dst = tmp / "warm" / token.name
        shutil.copyfile(token, dst)
        warm.ref = str(dst)
        s.write(str(tmp / "root.state"))
        save(tmp / "root.json", expected)
        tmp.rename(lab / "root")
        return True
    require(not source, "Could not verify the specified pilot. Pass its tai80b-full-XXXXXX directory.")
    return False


def load_root(pilot, lab, expected):
    folder = lab / "root"
    state = pilot.State(folder / "root.state")
    nodes, fp = frontier(state)
    info = json.loads((folder / "root.json").read_text())
    token = Path(nodes[0][1].ref)
    require(info["settings"] == POLICY and info["children"] == 80 and info["objective"] is None
            and info["frontier_sha256"] == fp and info["warm_sha256"] == digest(token)
            and info["warm_bytes"] == token.stat().st_size, "Root or warm data changed")
    trace = info["node"].split()
    require(trace[:3] == ["node", "0", "-"] and trace[9:11] == ["r6", "80"]
            and abs(float(nodes[0][0].split()[2]) - float(trace[5])) < .0001,
            "Unexpected parent line or bound")
    return state, nodes, info, all(info[k] == expected[k] for k in ("warm_sha256", "frontier_sha256"))


def child(nodes, fix):
    i, j = map(int, fix.split(":"))
    if i == 6:
        return nodes[j]
    require(j == 7 and 0 <= i < 80, "Bad c7 assignment")
    inherited, warm = nodes[0][0].split()[2], nodes[0][1]
    # A fresh restriction of the common parent. Never give it another child's prediction.
    p = ["-1"] * 80
    p[i] = str(j)
    history = [str(i)] + ["-1"] * 79
    return " ".join(["node", "1", inherited, inherited, "1", *p, *history]), warm


def invoke(pilot, folder, case):
    cmd = [sys.executable, "-IB", pilot.HERE / "pilot.py", folder, case, "--full"]
    proc = subprocess.Popen(cmd, env=env(), start_new_session=True)
    try:
        require(proc.wait() == 0, f"Pilot failed. Inspect {folder}/{case}.log")
    except BaseException:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait()
        raise


def cases():
    for pos, (rank, col, row, weight) in enumerate(DRAW):
        pair = [("r6", f"6:{col}"), ("c7", f"{row}:7")]
        for side, fix in pair[::1 if pos % 2 == 0 else -1]:
            yield rank, side, fix, weight


def survivors(pilot, folder, case, fix):
    i, j = map(int, fix.split(":"))
    result = []
    for line, _ in pilot.State(folder / (case + ".state")).nodes:
        t = line.split()
        p = list(map(int, t[5:85]))
        h = list(map(int, t[85:87]))
        require(t[1] == t[4] == "2" and h[0] == i and p[i] == j and h[1] != i and 0 <= h[1] < 80
                and 0 <= p[h[1]] < 80 and p[h[1]] != j and sum(x >= 0 for x in p) == 2,
                "Unexpected grandchild")
        result.append(f"{h[1]}:{p[h[1]]}")
    return result


def case_name(pilot, fix):
    i, j = map(int, fix.split(":"))
    perm = list(map(int, (pilot.ROOT / "QAPSOLN/tai80b.sln").read_text().split()[2:]))
    return "path" if perm[i] == j+1 else "sibling"


def solve_child(lab, pilot, state, nodes, fix, planid):
    case = case_name(pilot, fix)
    tmp = Path(mkdtemp(prefix="attempt-" + fix.replace(":", "-") + "-", dir=lab))
    (tmp / "warm").mkdir()
    (tmp / "pilot.par").write_text(pilot.recipe(False, False))
    state.write(str(tmp / "root.state"), nodes=[child(nodes, fix)])
    say("Starting", fix, "Log", tmp / (case + ".log"))
    invoke(pilot, tmp, case)
    r = json.loads((tmp / (case + ".json")).read_text())
    r["survivors"] = survivors(pilot, tmp, case, fix)
    validate(r, fix)
    save(tmp / "done.json", {"plan": planid, "result": r})
    tmp.rename(lab / fix.replace(":", "-"))
    return r


def publish(lab, plan, results):
    table = io.StringIO()
    writer = csv.writer(table, lineterminator="\n")
    writer.writerow(("rank", "line", "fix", "weight", "source", "process_s", "solver_s",
                     "wall_s", "outcome", "next_line", "grandchildren", "qpb", "dnn", "cut"))
    totals = {"r6": [0, 0, 0], "c7": [0, 0, 0]}
    for rank, side, fix, w in cases():
        if fix not in results:
            continue
        r = results[fix]
        source = "archive" if fix in plan["reuse"] else "local"
        m, t = fields(r["metrics"]), r["node"].split()
        writer.writerow((rank, side, fix, w, source, m["process_s"], r["solver_cpu_s"], m["wall_s"],
                         t[7], t[9], r["children"], *t[3:6]))
        totals[side][0] += w * float(m["process_s"])
        totals[side][1] += w * r["solver_cpu_s"]
        totals[side][2] += w * r["children"]
    summary = [f"tai80b, {len(results)}/12 children recorded, {len(plan['reuse'])} from the archive.",
               "Immediate child work only. Root choice, parent screens and descendant solves excluded.",
               "Sample weights 3, 7 and 30 per child for ranks 1-6, 7-20 and 21-80."]
    if any(r["objective"] is not None for r in results.values()):
        summary.append("Incumbent updated. Stopped, inspect records before continuing.")
    elif len(results) == 12:
        summary.append("Stratified estimates across 80 children per line. Two observations per stratum.")
        for side, (process, solver, n) in totals.items():
            summary.append(f"{side}   process CPU h {process/3600:.3f}   solver CPU h {solver/3600:.3f}   surviving grandchildren {n}")
    summary = "\n".join(summary) + "\n"
    tmp = lab / "results.zip.tmp"
    with ZipFile(tmp, "w", ZIP_DEFLATED) as z:
        z.writestr("plan.json", dump(plan))
        z.write(lab / "root/root.json", "root.json")
        z.write(lab / "src" / EXP / "pilot.par", "pilot.par")
        z.writestr("comparison.csv", table.getvalue())
        z.writestr("summary.txt", summary)
        for fix, r in sorted(results.items()):
            z.writestr("children/" + fix.replace(":", "-") + ".json", dump(r))
    tmp.replace(lab / "results.zip")
    (lab / "comparison.csv").write_text(table.getvalue())
    (lab / "summary.txt").write_text(summary)
    print(summary, end="", flush=True)


def experiment(a, lab, repo):
    hashes, expected, old = archives(repo)
    pilot, binary = setup(repo, lab, hashes)
    exact = binary == hashes["latest/bnbdrv"]
    say("Original binary matched." if exact else "Different build of the pinned source. All child timings will be local.")
    if not (lab / "root").exists() and not archived_root(pilot, lab, a.source, expected):
        require(not (lab / "plan.json").exists(), "Missing the root for this study. Restore the lab before resuming.")
        say("No verified saved wide root. A run will compute just the wide root first (about 2 CPU hours).")
        if a.check:
            if exact and not a.fresh_children:
                say("Then 9 child probes if the regenerated root matches, otherwise 12.")
            else:
                say("Then 12 child probes.")
            return
        tmp = Path(mkdtemp(prefix="attempt-root-", dir=lab))
        say("Starting wide root. Log", tmp / "root.log")
        invoke(pilot, tmp, "root")
        fresh = json.loads((tmp / "root.json").read_text())
        require(fresh["objective"] is None, f"Root updated the incumbent. Inspect {tmp}.")
        tmp.rename(lab / "root")
    state, nodes, root, matched = load_root(pilot, lab, expected)
    planfile = lab / "plan.json"
    reuse = sorted(old) if exact and matched and not a.fresh_children else []
    if planfile.exists() and not a.fresh_children:
        reuse = json.loads(planfile.read_text())["reuse"]
    require(not reuse or (matched and exact and sorted(reuse) == sorted(old)), "Unsafe archive reuse")
    plan = dict(version=1, revision=REV, references=RECORDS, binary_sha256=binary, settings=POLICY,
                root_sha256=root["frontier_sha256"], warm_sha256=root["warm_sha256"],
                root_bound=state.root_bound, draw=list(map(list, DRAW)), reuse=reuse, machine=platform.machine(),
                target=UB, rule="One wide parent. Direct restrictions, no replay of root RC screening.",
                metric="Process CPU s, including screening at the child. No grandchild solves.")
    if planfile.exists():
        require(json.loads(planfile.read_text()) == plan, "Study settings changed. Use another --lab for a different plan.")
    planid = sha256(dump(plan).encode()).hexdigest()
    results = {fix: old[fix] for fix in reuse}
    for _, _, fix, _ in cases():
        folder = lab / fix.replace(":", "-")
        if not folder.exists():
            continue
        done = json.loads((folder / "done.json").read_text())
        case = case_name(pilot, fix)
        require(done["plan"] == planid and fix not in results, f"Unexpected completed case {fix}")
        r = pilot.record(folder, case)
        r["survivors"] = survivors(pilot, folder, case, fix)
        validate(r, fix)
        require(r == done["result"], f"Changed result for {fix}")
        results[fix] = r
    pending = [fix for _, _, fix, _ in cases() if fix not in results]
    say("Archived children:", ", ".join(reuse) or "none")
    say("Complete locally:", len(results)-len(reuse), "  Remaining:", len(pending), " ".join(pending))
    if a.check:
        return
    if not planfile.exists():
        save(planfile, plan)
    publish(lab, plan, results)
    require(not any(r["objective"] is not None for r in results.values()), "Incumbent updated. Review results.")
    for fix in pending:
        verify(pilot.ROOT, hashes, binary)
        require(digest(Path(nodes[0][1].ref)) == root["warm_sha256"], "Parent warm data changed")
        r = solve_child(lab, pilot, state, nodes, fix, planid)
        results[fix] = r
        publish(lab, plan, results)
        require(r["objective"] is None, "Incumbent updated. Review the solution before continuing.")
    say("Complete. Share", lab / "results.zip")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lab", type=Path, default=Path.home() / "dev/tai80b-c7")
    parser.add_argument("--source", type=Path, help="pilot folder containing wide/root.state")
    parser.add_argument("--fresh-children", action="store_true", help="ignore the archived child timings")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check", action="store_true", help="prepare and verify, without running any nodes")
    action.add_argument("--run", action="store_true", help="start or resume")
    action.add_argument("--status", action="store_true", help="read the most recent results")
    a = parser.parse_args()
    lab = a.lab.expanduser().resolve()
    if a.status:
        if not (lab / "results.zip").exists():
            say("No child report yet. Check the current build or root log under", lab)
            return
        with ZipFile(lab / "results.zip") as z:
            print(z.read("summary.txt").decode() + "\n" + z.read("comparison.csv").decode())
        return
    if a.source:
        a.source = a.source.expanduser().resolve()
    require(not any(c.isspace() for c in str(lab)), "Use a --lab directory without spaces for native warm references")
    lab.mkdir(parents=True, exist_ok=True)
    with (lab / ".lock").open("a") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("This lab is active already. Use --status.")
        say("Study folder", lab)
        experiment(a, lab, Path.cwd())


def interrupted(sig, frame):
    raise KeyboardInterrupt


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGHUP, interrupted)
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("Interrupted. Repeat the same --run command to resume. Incomplete attempts are kept separately.")
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"Stopped: {error}")
