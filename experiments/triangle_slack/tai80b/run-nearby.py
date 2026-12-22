"""Replay selected tai80b children from the archived Mac pilot, one at a time."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import mkdtemp
from zipfile import ZIP_DEFLATED, ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from pilot import ROOT, State, record

# Off-path children with a feasible permutation within 0.05% in neighbors.txt.
TARGETS = (37, 51, 33, 19)
SOLVER = ROOT / "latest/bnbdrv"


def select(state, row, targets):
    selected = {}
    for node in state.nodes:
        t = node[0].split()
        p = list(map(int, t[5:5+state.n]))
        if (t[:2] != ["node", "1"] or len(p) != state.n or
                sum(x >= 0 for x in p) != 1 or p[row] < 0 or p[row] in selected):
            raise ValueError("Expected distinct depth-one assignments on one row")
        selected[p[row]] = node
    if set(selected) != set(range(state.n)):
        raise ValueError("Incomplete root frontier")
    return {j: selected[j] for j in targets}


def prepare(state, node, folder, policy):
    # Present just this child to the pilot's first-off-path selector. State.write
    # retains the root's shared external DNN reference. No parent data is changed.
    folder.mkdir()
    (folder / "warm").mkdir()
    (folder / "pilot.par").write_bytes(policy)
    state.write(str(folder / "root.state"), nodes=[node])


def survivors(state, location):
    """Report the extra assignment on each surviving depth-two node."""
    result = []
    for line, _ in state.nodes:
        t = line.split()
        p = list(map(int, t[5:5+state.n]))
        if t[:2] != ["node", "2"] or p[6] != location:
            raise ValueError("Unexpected grandchild")
        fix, = [f"{i}:{x}" for i, x in enumerate(p) if i != 6 and x >= 0]
        result.append(fix)
    if len(set(result)) != len(result):
        raise ValueError("Repeated grandchild")
    return result


def main(source, check, peak=False):
    with ZipFile(HERE / "full.zip") as z:
        expected = json.loads(z.read("wide/root.json"))
        manifest = z.read("inputs.sha256")
        policy = z.read("wide/pilot.par")
    if source is None:
        downloads = Path.home() / "Downloads"
        matches = [p.parent.parent for p in downloads.glob("tai80b-full-*/wide/root.json")
                   if json.loads(p.read_text()) == expected]
        if len(matches) != 1:
            raise SystemExit("Pass the original tai80b-full-XXXXXX folder as an argument.")
        source = matches[0]
    wide = source.resolve() / "wide"
    if ((wide / "pilot.par").read_bytes() != policy or
            json.loads((wide / "root.json").read_text()) != expected or record(wide, "root") != expected):
        raise SystemExit("The root checkpoint or warm start differs from the archived pilot.")

    def verify_inputs():
        for line in manifest.decode().splitlines():
            digest, path = line.split()
            if not (ROOT / path).is_file() or sha256((ROOT / path).read_bytes()).hexdigest() != digest:
                raise SystemExit(f"{path} is missing or changed since the pilot. Stopping before replay.")

    state = State(wide / "root.state")
    selected = select(state, 6, (49,) if peak else TARGETS)
    verify_inputs()
    print("Matched the original solver, policy, root and warm state.", flush=True)
    if check:
        return
    label = "peak" if peak else "nearby"
    out = Path(mkdtemp(prefix=f"tai80b-{label}-", dir=wide.parent.parent))
    archive = out / f"{label}.zip"
    print(f"Results: {archive}", flush=True)
    with ZipFile(archive, "x", compression=ZIP_DEFLATED) as z:
        z.writestr("inputs.sha256", manifest)
        z.writestr("pilot.par", policy)
        z.writestr("root.json", json.dumps(expected, indent=2) + "\n")
    for j, node in selected.items():
        verify_inputs()
        folder = out / f"6-{j}"
        prepare(state, node, folder, policy)
        print(f"Starting 6:{j}", flush=True)
        subprocess.run([sys.executable, "-I", HERE / "pilot.py", folder, "sibling",
                        "--solver", SOLVER, "--full"], check=True)
        result = json.loads((folder / "sibling.json").read_text())
        if (result["node"].split()[2] != f"6:{j}" or result["settings"] != expected["settings"]):
            raise ValueError("Wrong assignment or policy")
        result["survivors"] = survivors(State(folder / "sibling.state"), j)
        if len(result["survivors"]) != result["children"]:
            raise ValueError("Grandchild count mismatch")
        with ZipFile(archive, "a", compression=ZIP_DEFLATED) as z:
            z.writestr(f"6-{j}.json", json.dumps(result, indent=2) + "\n")
        print(f"Updated {archive}", flush=True)
        if result["objective"] is not None:
            print("Incumbent updated. Review the solution before continuing.")
            break


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, nargs="?", help="original tai80b-full-XXXXXX directory")
    parser.add_argument("--check", action="store_true", help="verify inputs without running the solver")
    parser.add_argument("--peak", action="store_true", help="replay only 6:49, the largest CP entry in row 6")
    args = parser.parse_args()
    main(args.source, args.check, args.peak)
