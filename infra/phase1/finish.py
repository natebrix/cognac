#!/usr/bin/env python3
"""Collect and check a completed Phase 1 solve. Only --push commits and pushes."""

import argparse
import gzip
import json
import os
from pathlib import Path
import re
import subprocess
import sys


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = HERE / "runs"
EXPORTS = Path(os.environ.get("QAP_EXPORT_DIR") or HERE / "exports").resolve()


def run_name(value):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}", value):
        raise argparse.ArgumentTypeError("expected a Phase 1 run name")
    return value


def geo_report(path):
    """Keep only the packet section and the node key from a traced solve."""
    attempts = []
    removed = 0
    cpu = 0.
    with gzip.open(path, 'rt') as trace:
        for line in trace:
            prefix, sep, packet = line.partition(' | geo ')
            if not sep:
                continue
            packet = packet.partition(' | ')[0].strip()
            fields = packet.split(' ids ')[0].split()[1:]
            stats = dict(zip(fields[::2], fields[1::2]))
            removed += int(stats['removed'])
            cpu += float(stats['cpu'])
            attempts.append(prefix.split(' | ')[0].split(' depth ')[-1] + ' | ' + packet)
    if not attempts:
        return ''
    return (f'Warm packets, {len(attempts)} attempts, {removed} children removed, '
            f'{cpu:.3f} CPU s included in node CPU\n' +
            ''.join('depth ' + row + '\n' for row in attempts))


def check(folder, collected):
    run = folder.name
    verdict = (folder / "collect.txt").read_text().strip()
    if not verdict.endswith(f" {run}: COMPLETE; collect complete"):
        sys.exit(f"Cannot archive this solve. Check collect.txt and readout.md.\n{verdict}")
    status = json.loads((folder / "status.json").read_text())
    if status.get("run") != run or status.get("status") != "finished":
        sys.exit(f"Expected finished status for {run}. Check status.json.")
    readout = (folder / "readout.md").read_text()
    if not (folder / "results.txt").stat().st_size or "**COMPLETE**: solved" not in readout:
        sys.exit("Expected a finished solve with results and a complete readout. Collect again.")
    comparison = (folder / "compare.txt").read_text().strip()
    if not comparison.split("\n")[-1].startswith("PASS:"):
        sys.exit(f"Acceptance check did not pass.\n{comparison}")

    export = EXPORTS / run
    manifest = export / "manifest.json"
    summaries = {}
    # collect.sh can report a complete collect even when export returned 2.
    if manifest.exists():
        info = json.loads(manifest.read_text())
        if (info.get("run") != run or info.get("status") != "finished" or
                info.get("units_without_nodes") != 0 or info.get("dnn_missing") != 0):
            sys.exit(f"Wrong run, unfinished export or missing traces. See {manifest}.")
        geo = geo_report(export / "dnn.txt.gz")
        if geo:
            summaries[folder / "geo.txt"] = geo
            print(geo.splitlines()[0], flush=True)
        reports = ROOT / "experiments/admm_loop/early_rc"
        for name, report in (("frozen.txt", reports / "validation/gap_report.py"),
                             ("live.txt", reports / "late/live_report.py")):
            summary = subprocess.check_output(
                [sys.executable, "-I", report, export / "dnn.txt.gz", "--if-present"], text=True)
            if summary:
                summaries[folder / name] = summary
                print(summary, end="", flush=True)
                if name == "live.txt":
                    progress = subprocess.check_output(
                        [sys.executable, "-I", report, export / "dnn.txt.gz", "--progress"], text=True)
                    summaries[folder / "live_progress.csv"] = progress
                    print(f"Live probe progress: {len(progress.splitlines()) - 1} observations.", flush=True)
    elif ", traced |" in readout:
        if not collected or not (folder / "nodes.txt.gz").exists():
            sys.exit(f"Missing {manifest}. Check QAP_EXPORT_DIR or collect again.")
        print("Using archived nodes only. No local export to verify DNN coverage.", flush=True)

    nodes = folder / "nodes.txt.gz"
    if nodes.exists():
        subprocess.run([sys.executable, "-I", ROOT / "tools/tree_check.py", nodes], check=True)
    elif manifest.exists():
        if not (export / "nodes.txt.gz").is_file():
            sys.exit(f"No node trace in {export}. Collect again.")
        print(f"Node trace retained separately in {export}.")
    return comparison, summaries


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def publish(folder, summaries, *, sample_files=None):
    branch = git("symbolic-ref", "--short", "HEAD")
    path = folder.relative_to(ROOT)
    ref = f"refs/heads/{branch}"
    git("fetch", "--quiet", "origin", ref)
    if git("rev-list", "HEAD..FETCH_HEAD"):
        sys.exit(f"Update {branch} first, then retry with --collected --push.")
    # A failed push may have left the run commit locally. Allow that retry
    # without publishing unrelated local work on this branch.
    if git("log", "-1", "--format=%H", "FETCH_HEAD..HEAD", "--", ".", f":(exclude){path}"):
        sys.exit(f"{branch} also has unpushed changes outside {path}. Review them before pushing.")

    # Only the collector's solve records. Keep bucket.txt, userdata, raw
    # exports and any personal files in the run directory out of the commit.
    names = ("collect.txt", "collect_times.txt", "compare.txt", "incumbent.json", "nodes.txt.gz",
             "readout.md", "region.txt", "results.txt", "status.json")
    if sample_files is None:
        records = [folder / name for name in names if (folder / name).is_file()]
        records.extend(f for f in folder.glob("hosts/*/out/*") if f.is_file())
    else:
        records = [folder / name for name in sample_files]
    records.extend(summaries)
    bucket = folder / "bucket.txt"
    account = re.search(rb"qap-coord-(\d{12})-", bucket.read_bytes()) if bucket.exists() else None
    for f in records:
        if f.is_symlink() or folder not in f.resolve().parents:
            sys.exit(f"Unexpected path in run records: {f}")
        if f in summaries:
            f.write_text(summaries[f])
            continue
        if f.suffix == ".gz":
            continue
        data = f.read_bytes()
        masked = re.sub(rb"qap-coord-\d{12}-", b"qap-coord-<account>-", data)
        if account:
            masked = masked.replace(account[1], b"<account>")
        if masked != data:
            f.write_bytes(masked)
    files = [f.relative_to(ROOT) for f in records]
    git("add", "--", *files)
    if git("diff", "--cached", "--name-only", "--", *files):
        git("commit", "-q", "--only", "-m", f"phase 1 runs/{folder.name}: collect", "--", *files)
        print(git("log", "-1", "--oneline"))
    elif git("rev-parse", "HEAD") == git("rev-parse", "FETCH_HEAD"):
        print(f"{folder.name} already committed and pushed.")
        return
    git("push", "origin", f"HEAD:{ref}")
    print(f"Pushed {folder.name} to origin/{branch}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=run_name)
    parser.add_argument("--collected", action="store_true", help="reuse a completed local collect without AWS")
    parser.add_argument("--against", type=run_name, metavar="BASE", help="compare by depth with a local run")
    parser.add_argument("--push", action="store_true", help="commit the solve records and push the current branch")
    args = parser.parse_args()
    folder = RUNS / args.run
    if folder.is_symlink():
        sys.exit("Expected a local run directory.")
    if not args.collected:
        collect = [HERE / "collect.sh", args.run]
        previous = folder / "collect.txt"
        if (previous.is_file() and previous.read_text().strip().endswith(
                f" {args.run}: UNKNOWN; collect INCOMPLETE: no readout") and
                all((folder / name).is_file() for name in
                    ("results.txt", "status.json", "compare.txt", "nodes.txt.gz")) and
                (EXPORTS / args.run / "manifest.json").is_file()):
            print("Reusing the local export. Retrying only the readout.", flush=True)
            collect.append("--readout-only")
        subprocess.run(collect, cwd=ROOT, check=True,
                       env=dict(os.environ, QAP_EXPORT_DIR=str(EXPORTS)))
    comparison, summaries = check(folder, args.collected)
    if args.collected:
        print(comparison, flush=True)
    if args.against:
        subprocess.run([sys.executable, "-I", ROOT / "experiments/sko42_ab/arms_by_depth.py",
                        RUNS / args.against, folder], check=True)
    if args.push:
        publish(folder, summaries)
    else:
        print("Checks passed. Add --collected --push to publish without another download.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"finish failed: {error}")
