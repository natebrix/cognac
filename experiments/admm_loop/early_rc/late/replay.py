"""Compare live CP probes from identical saved inputs. See README.md for commands."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
from coord.common import State

CASES = {
    "a55": "44:58,43:45,1:55",
    "b55": "44:45,43:58,1:55",
    "b33": "44:45,43:58,1:33",
    "t40": "23:31",
}
LIVE = "cut.rc_probe_nodes = 200000\ncut.rc_probe_late = 1\ncut.rc_probe_max = 60\n"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def history(line, n):
    t = line.split()
    return ",".join(f"{i}:{t[5 + int(i)]}" for i in t[5+n:5+n+int(t[4])])


def fingerprint(nodes):
    # The warm path is machine-specific. Compare the pointed-to matrices,
    # metadata, FW state, inherited cuts, predictions and fixing histories.
    files, hashes = {}, []
    for line, warm in nodes:
        require(warm and warm.ref, "expected an external warm state")
        if warm.ref not in files:
            files[warm.ref] = sha256(Path(warm.ref).read_bytes()).hexdigest()
        payload = line + "\n" + warm.text.rpartition(" ")[0] + "\n" + files[warm.ref]
        hashes.append(sha256(payload.encode()).hexdigest())
    return hashes


def prepare(folder, roots):
    folder.mkdir(parents=True)
    with ZipFile(ROOT / "experiments/triangle_slack/child_witness/tai40b-warm-root.zip") as archive:
        archive.extractall(folder)
    for name, path in CASES.items():
        if name == "t40":
            source = folder / "tai40b-warm-root/root.state"
        elif roots:
            source = roots / name[0] / "parent.state"
        else:
            continue
        st = State(source)
        h = "c8cc9525b476fad9" if name == "t40" else "dc837d778269d821"
        require(st.settings[0] == h and not st.found, f"unexpected parent policy or incumbent at {source}")
        node, = [v for v in st.nodes if history(v[0], st.n) == path]
        st.zero_stats()
        st.write(str(folder / (name + ".state")), nodes=[node], link_dir=str(folder / "warm"))
    # The new t40 state references warm/ like the others. The extracted
    # parent can be kept for inspection, but is unnecessary to run the pair.


def policy(name, live):
    if name == "t40":
        with ZipFile(ROOT / "experiments/admm_loop/early_rc/dec13/laptop-data.zip") as archive:
            text = archive.read("tai40b-child/policy.par").decode()
        text = text.replace("cut.rc_nodes = 0", "cut.rc_nodes = 5000000")
    else:
        text = (ROOT / "infra/phase1/recipes/tai60b_frozen.par").read_text()
        if name == "b33":
            text = text.replace("cut.cp_iters = 3000", "cut.cp_iters = 270")
    require(text.count("[settings]") == 1 and "cut.rc_nodes = 5000000" in text, name)
    if live:
        text = text.replace("[settings]\n", "[settings]\n" + LIVE)
    return text


def evidence(name, live, before, after, policy_file, stem):
    n, ub = (40, 637250949) if name == "t40" else (60, 608215055)
    old = State(before)
    require(old.n == n and old.obj == ub and not old.found and not any(old.counters)
            and len(old.nodes) == 1 and history(old.nodes[0][0], n) == CASES[name], "wrong checkpoint")
    require(policy_file.read_text() == policy(name, live), "policy mismatch")
    result = State(after)
    require(result.n == n and result.counters[0] == 1, "expected one processed node")
    row = dict(case=name, live=live, input_sha256=fingerprint(old.nodes)[0],
               output_sha256=fingerprint(result.nodes), cpu_s=result.times[0], ub=ub,
               objective=result.obj, permutation=list(map(int, result.perm)) if result.found else None)
    for tag in ("node", "rc", "dnn"):
        line, = stem.with_suffix("." + tag).read_text().splitlines()
        row[tag] = line
    return row


def run(solver, inputs, out, name, live):
    before = inputs / (name + ".state")
    stem = out / (name + ("-live" if live else "-base"))
    par, after = stem.with_suffix(".par"), stem.with_suffix(".state")
    par.write_text(policy(name, live))
    env = {k: v for k, v in os.environ.items() if not k.startswith(("QAP_", "DNN_"))}
    env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1",
               QAP_DNN_WARM_DIR=str(out / "warm"), QAP_DNN_TRACE_HIST="1")
    for k in ("NODE", "DNN", "RC"):
        env[f"QAP_{k}_TRACE"] = str(stem.with_suffix("." + k.lower()))
    depth, data = ("1", "tai40b") if name == "t40" else ("3", "tai60b")
    with stem.with_suffix(".log").open("x") as log:
        subprocess.run([solver, "-p", par, "-r", before, "--allow-settings-change",
                        "-d", depth, "-o", after, ROOT / f"qaplib/{data}.dat"],
                       cwd=ROOT / "latest", env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    return evidence(name, live, before, after, par, stem)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("inputs", type=Path)
    p.add_argument("--prepare", action="store_true", help="extract t40 and optionally the tai60b cases")
    p.add_argument("--roots", type=Path, help="tai60b root replay directory with a/ and b/")
    p.add_argument("--out", type=Path, help="fresh output folder for a comparison")
    p.add_argument("--cases", nargs="+", choices=CASES, default=list(CASES))
    p.add_argument("--solver", type=Path, default=ROOT / "latest/bnbdrv")
    args = p.parse_args()
    inputs = args.inputs.resolve()
    if args.prepare:
        prepare(inputs, args.roots)
    if args.out:
        out = args.out.resolve()
        out.mkdir(parents=True)
        (out / "warm").mkdir()
        with (out / "records.jsonl").open("x") as f:
            for k, name in enumerate(args.cases):
                for live in ((False, True) if k % 2 == 0 else (True, False)):
                    row = run(args.solver.resolve(), inputs, out, name, live)
                    print(json.dumps(row), file=f, flush=True)
                    print(name, live, row["node"], flush=True)
    elif not args.prepare:
        p.error("specify --prepare or --out")
