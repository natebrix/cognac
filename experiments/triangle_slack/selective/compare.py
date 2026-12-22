"""Matched four-arm solves on independent, single-node tai60b warm checkpoints."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from bench.parallel import State
from coord.common import objective, read_instance

DATA = ROOT / "qaplib/tai60b.dat"
LIVE = ROOT / "infra/phase1/recipes/tai60b_live.par"
INSTANCE = read_instance(DATA)
REFERENCE = (ROOT / "QAPSOLN/tai60b.sln").read_text().split()
OPT = int(REFERENCE[1])
ARMS = ("base", "retry", "split", "both")


def digest(file):
    return sha256(Path(file).read_bytes()).hexdigest()


def policy(arm, profile):
    text = LIVE.read_text()
    if profile in ("early", "short"):
        # Restrict the shorter CP phase to the 25-free node. Descendants
        # inherit the unmodified live DNN policy in all four arms.
        block = """[dnn early]
cut.cp_iters = 10
cut.rc_frozen_nodes = 0
cut.rc_probe_nodes = 0

[block at25]
when = depth 35
branch = r9-la25-c5
bounds = qpb100, early

"""
        if profile == "short":
            block = block.replace("[dnn early]", "[dnn early]\ncut.rc_nodes = 200000")
        # Repurpose an unreachable block to preserve the checkpoint block count.
        text = text[:text.index("[block d1-2-gt0.20]")] + block + text[text.index("[block d1-2-gt0.12]"):]
    settings = []
    if arm in ("split", "both"):
        settings.append("cut.rc_split = 1")
    if arm in ("retry", "both"):
        settings.append("cut.rc_child_retry = 500000")
    if settings:
        text = text.replace("[settings]", "[settings]\n"+"\n".join(settings), 1)
    return text


def validate(source):
    state = State(source)
    if state.obj != OPT+1 or state.n != 60 or state.found or any(state.counters+state.times):
        raise ValueError("Require a clean tai60b checkpoint with the starting cutoff")
    [(line, warm)] = state.nodes
    if not warm or not warm.ref:
        raise ValueError("Expected a warm input with a DNN reference")
    fields = line.split()
    fixed = list(map(int, fields[5:65]))
    indices = list(map(int, fields[65:65+int(fields[1])]))
    prefix = ",".join(f"{i}:{fixed[i]}" for i in indices)
    on_path = all(fixed[i] == int(REFERENCE[i+2])-1 for i in indices)
    return prefix, on_path, digest(source), digest(warm.ref)


def trial(args, source, arm, signature):
    case = source.stem
    prefix, on_path, state_hash, warm_hash = signature
    folder = args.out/case/arm
    folder.mkdir(parents=True, exist_ok=False)
    env = {k:v for k,v in os.environ.items() if not k.startswith(("DNN_", "QAP_"))}
    env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1",
               QAP_RC_TRACE=str(folder/"rc"), QAP_NODE_TRACE=str(folder/"nodes"),
               QAP_DNN_TRACE=str(folder/"dnn"), QAP_DNN_WARM_DIR=str(folder/"warm"))
    (folder/"warm").mkdir()
    par = folder/"run.par"
    par.write_text(policy(arm, args.profile))
    cmd = [args.solver, "-p", par, "--allow-settings-change", "-r", source, "-o", folder/"out.state"]
    if args.seconds:
        cmd += ["-t", str(args.seconds)]
    start = time.monotonic()
    with (folder/"solver.log").open("x") as log:
        proc = subprocess.run([*cmd, DATA], cwd=ROOT/"latest", env=env, stdout=log,
                       stderr=subprocess.STDOUT)
    if proc.returncode != 0 and not (args.seconds and proc.returncode == 3):
        raise RuntimeError(f"Solver exit {proc.returncode} in {folder}")
    wall = time.monotonic()-start
    if validate(source) != signature:
        raise ValueError("Input changed")
    result = State(folder/"out.state")
    nodes = [line.split() for line in (folder/"nodes").read_text().splitlines()]
    # P records count as popped children but never reach anotherNode.
    count = sum(r[7] != "P" for r in nodes)
    if count != result.counters[0] or not nodes or nodes[0][2] != prefix:
        raise ValueError("Unexpected root or node count")
    # Every branch is accounted for, including a saved frontier on a time limit.
    paths = {r[2]: r for r in nodes}
    if len(paths) != len(nodes):
        raise ValueError("Repeated node")
    produced = Counter({k: int(r[10]) for k, r in paths.items() if r[7] == "B"})
    seen = Counter(r[2].rsplit(",",1)[0] for r in nodes[1:])
    for raw, _ in result.nodes:
        fields = raw.split()
        parent = ",".join(f"{i}:{fields[5+i]}" for i in map(int,fields[65:65+int(fields[1])-1]))
        seen[parent] += 1
    if produced != seen:
        raise ValueError((produced-seen,seen-produced))
    if result.found:
        p = list(map(int, result.perm))
        if (sorted(p) != list(range(60)) or objective(INSTANCE,p) != result.obj or result.obj != OPT
                or any(p[i] != j for i,j in (map(int,t.split(":")) for t in prefix.split(",")))):
            raise ValueError("Invalid incumbent")
    elif result.obj != OPT+1 or (not result.nodes and on_path):
        raise ValueError("Lost optimum")
    rc = []
    if (folder/"rc").exists():
        for line in (folder/"rc").read_text().splitlines():
            tokens = line.split()
            record = dict(zip(tokens[::2],tokens[1::2]))
            if int(record.get("child_invalid",0)) or int(record.get("retry_invalid",0)):
                raise ValueError(record)
            rc.append(record)
    def total(key):
        return sum(int(r.get(key,0)) for r in rc)
    root = next((r for r in rc if r["fixes"] == prefix), {})
    row = dict(case=case, profile=args.profile, arm=arm, reference=int(on_path), found=int(result.found),
               obj=int(result.obj) if result.found else "", cpu=round(result.times[0],6),
               wall=round(wall,4), nodes=count, frontier=len(result.nodes),
               root=nodes[0][7], line=nodes[0][9], made=nodes[0][10], base=root.get("base",""),
               bound=root.get("bound",""), parent_visits=total("parent_nodes"),
               child_visits=total("child_nodes"), child_limited=total("child_limited"),
               retries=total("retry_count"), extra_visits=total("retry_visits"),
               exclusions=total("retry_excluded"), solved=total("retry_solved"),
               retry_cpu=round(sum(float(r.get("retry_cpu",0)) for r in rc),6),
               state_sha256=state_hash, warm_sha256=warm_hash)
    with (folder/"result.csv").open("x") as f:
        writer = csv.DictWriter(f,fieldnames=row,lineterminator="\n")
        writer.writeheader()
        writer.writerow(row)
    print(case,arm,result.times[0],count,"nodes",len(result.nodes),"open",flush=True)
    return row


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("states", nargs="+", type=Path)
    p.add_argument("--solver", type=Path, default=ROOT/"latest/bnbdrv")
    p.add_argument("--jobs", type=int, default=1)
    p.add_argument("--reverse", action="store_true", help="reverse the starting arm order")
    p.add_argument("--seconds", type=int, default=0)
    p.add_argument("--profile", choices=["live","early","short"], default="live")
    args = p.parse_args()
    args.solver, args.out = args.solver.resolve(), args.out.resolve()
    for idx, source in enumerate(args.states):
        source = source.resolve()
        signature = validate(source)
        if args.profile != "live" and len(signature[0].split(",")) != 35:
            p.error("early and short require a 25-free input")
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            arms = ARMS[::-1] if bool(idx % 2) != args.reverse else ARMS
            runs = list(pool.map(lambda arm: trial(args, source, arm, signature), arms))
        finished = {(r["found"],r["obj"]) for r in runs if not r["frontier"]}
        if len(finished) > 1:
            raise ValueError("Inconsistent completed results")


if __name__ == "__main__":
    main()
