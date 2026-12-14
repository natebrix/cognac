"""Run just the four selected control children from the percentage study, with dump_probe."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/"selective/quarter"))
from trial import DATA, ROOT, STUDIES, parents, require, validate


def solve(solver, folder, policy, start):
    (folder/"warm").mkdir(parents=True)
    env = {k:v for k,v in os.environ.items() if not k.startswith(("QAP_","DNN_"))}
    env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1",
               QAP_NODE_TRACE=str(folder/"nodes"), QAP_DNN_TRACE=str(folder/"dnn"),
               QAP_RC_TRACE=str(folder/"rc"), QAP_DNN_WARM_DIR=str(folder/"warm"),
               TRACE_CERT_DIR=str(folder))
    with (folder/"log").open("x") as f:
        subprocess.run([solver,"-p",policy,"-r",start,"-o",folder/"out.state",DATA], env=env,
                       cwd=ROOT/"latest", stdout=f, stderr=subprocess.STDOUT, check=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("trial", type=Path, help="percentage work directory after parents")
    p.add_argument("work", type=Path, help="new directory for the instrumented runs")
    p.add_argument("solver", type=Path, help="instrumented binary")
    p.add_argument("--jobs", type=int, default=1)
    p.add_argument("--prepared", action="store_true", help="trial already contains four single-child states")
    args = p.parse_args()
    study = STUDIES[24]
    trial = args.trial.resolve()
    work = args.work.resolve()
    jobs = []
    for case, prefix in study.cases().items():
        if args.prepared:
            for col in ("31","48"):
                start = trial/case/(col+".state")
                require(validate(start)[:2] == (prefix+",22:"+col, False), start)
                require((trial/"p25.par").read_text() == study.control.recipe(), "wrong control")
                jobs.append((args.solver.resolve(),work/case/col,trial/"p25.par",start))
            continue
        group = parents(trial, case, study)
        state, _, _, children = group["p25"]
        retained = group["p40"][3]
        state.zero_stats()
        for fix, node in zip(children,state.nodes,strict=True):
            col = fix.split(":")[-1]
            if col in ("31","48"):
                require(fix in retained, fix)
                folder = work/case/col
                start = folder.with_suffix(".state")
                state.write(str(start),[node])
                require(validate(start)[:2] == (fix, False), fix)
                jobs.append((args.solver.resolve(),folder,trial/"p25.par",start))
    require(len(jobs) == 4, jobs)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        list(pool.map(lambda t: solve(*t),jobs))


if __name__ == "__main__":
    main()
