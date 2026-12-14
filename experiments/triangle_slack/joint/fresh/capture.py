"""Export 20 CP exits from the fixed adaptive and early-RC snapshots."""
import argparse
import csv
import hashlib
import math
import os
from pathlib import Path
import runpy
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
ADAPTIVE = ROOT / "experiments/admm_loop/adaptive"
EARLY = ADAPTIVE.parent / "early_rc"
FIELDS = ("key m instance fixes cp_iters scale cutoff first best poly offset reference baseline "
          "visits leaves value snapshot_sha256 certificate_sha256").split()


def cases(args):
    recipe = runpy.run_path(str(ADAPTIVE / "run.py"))
    with (ADAPTIVE / "cases.csv").open() as f:
        pilots = {r["name"]: r for r in csv.DictReader(f)}
    more = runpy.run_path(str(EARLY / "capture.py"))["selected"]
    histories = {name: parent for name, parent, _ in more()}
    with (EARLY / "results.csv").open() as f:
        for row in csv.DictReader(f):
            tag, fix = row["case"], row["child"]
            if row["budget"] != "100000" or tag not in ("m22", "m23", *recipe["SNAPSHOTS"]):
                continue
            if tag in histories:
                instance, parent, source = "tai60b", histories[tag], args.early
            else:
                instance, parent, source = pilots[tag]["instance"], recipe["parent"](pilots[tag]), args.pilot
            for it in ([10, 50] if tag == "t60m25" else [10]):
                yield tag, fix, instance, parent, source / f"{tag}.{fix}.bin", row["sha256"], it
    refs = runpy.run_path(str(ADAPTIVE / "capture.py"))["REFERENCE"]
    for tag in ("a33", "b39"):
        yield tag, pilots[tag]["child"], "tai60b", recipe["CAPTURED"][tag], getattr(args, tag), refs[tag], 10


def sha(path):
    with path.open("rb") as f:
        h = hashlib.sha256()
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
        return h.hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("binary", "out", "pilot", "early", "a33", "b39"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    if sys.byteorder != "little":
        raise SystemExit("Little-endian inputs only")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("QAP_", "DNN_"))}
    env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
    selected = list(cases(args))
    if len(selected) != 20:
        raise ValueError("Unexpected snapshot set")
    args.out.mkdir(exist_ok=True, parents=True)
    with (args.out / "meta.csv").open("x") as f:
        writer = csv.DictWriter(f, FIELDS, lineterminator="\n")
        writer.writeheader()
        for tag, child, name, parent, snap, digest, limit in selected:
            key = f"{tag}-{child.replace(':','-')}-{limit}"
            dst = (args.out / (key + ".bin")).resolve()
            if dst.exists() or sha(snap) != digest:
                raise ValueError(f"Unexpected input hash or existing output for {key}")
            fixes = parent + "," + child
            n, ref, *p = map(int, (ROOT / f"QAPSOLN/{name}.sln").read_text().split())
            known = {f"{i}:{j-1}" for i, j in enumerate(p)}
            on_path = known.issuperset(fixes.split(","))
            cmd = [args.binary.resolve(), name, fixes, snap.resolve(), str(limit), dst]
            raw = subprocess.check_output(cmd, cwd=ROOT, env=env, text=True)
            line, = [s for s in raw.splitlines() if s.startswith("fresh,")]
            _, m, it, scale, cutoff, first, best, poly, offset, status, visits, leaves, value = line.split(",")
            with dst.open("rb") as stream:
                header = struct.unpack("<3q3d", stream.read(48))
            if (header[:4] != (int(m), int(offset), int(scale), float(poly))
                    or not math.isfinite(header[4]) or header[5] != float(cutoff)):
                raise ValueError("Bad header")
            size = header[0]
            if (size + len(fixes.split(",")) != n or int(it) != limit or
                    dst.stat().st_size != 48 + 8 * (3 * size**2 + (size**2 + 1)**2)):
                raise ValueError("Bad dimension or size")
            if on_path and status != "limit" and (status != "solved" or int(value) != ref):
                raise ValueError("Lost reference assignment")
            writer.writerow(dict(key=key, m=m, instance=name, fixes=fixes, cp_iters=it,
                                 scale=scale, cutoff=cutoff, first=first, best=best, poly=poly,
                                 offset=offset, reference=ref if on_path else "", baseline=status,
                                 visits=visits, leaves=leaves, value=value, snapshot_sha256=digest,
                                 certificate_sha256=sha(dst)))
            f.flush()
            print(key, status, visits, leaves, flush=True)


if __name__ == "__main__":
    main()
