"""Isolate inheritance on the tai20b 6:13,9:8 path only. Never a proof run."""
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from order import build, check, problem, HERE, ROOT

# Discard unrelated siblings in this temporary executable. The two unmodified
# paths must reproduce the complete trees' prefix bounds and target decisions.
def patch(work):
    src = work / 'bnb.C'
    code = src.read_text()
    edits = {
        'if (dnn_warm && node.warm && node.warm->dnn &&': '''
          const int mode = node.depth == 2 ? atoi(getenv("ORDER_DROP")) : 0;
          if (mode/2 != 1 && dnn_warm && node.warm && node.warm->dnn &&''',
        'if (warm_y > 0 && dnn_warm_child(pw, di, dj, start, warm_y)': '''
          const int how = mode/2 == 2 ? 0 : mode/2 == 3 ? 1 : warm_y;
          if (how > 0 && dnn_warm_child(pw, di, dj, start, how)''',
        'bool have_pool = dnn_pool && node.warm': 'bool have_pool = !(mode & 1) && dnn_pool && node.warm',
        'kid[i].set_warm(warm);': '''kid[i].set_warm(warm);
        if (node.depth < 2) {
          int selected = 0;
          for (int k = 0; k < kids; ++k)
            if ((kid[k].p[6] == NONE || kid[k].p[6] == 13) &&
                (kid[k].p[9] == NONE || kid[k].p[9] == 8)) {
              if (k) kid[0] = kid[k];
              ++selected;
            }
          if (selected != 1) exit(2);
          kids = 1;
        }'''
    }
    for anchor, replacement in edits.items():
        check(code.count(anchor) == 1, 'Review bnb.C at ' + anchor)
        code = code.replace(anchor, replacement)
    src.write_text(code)


def run(work):
    _, ub = problem('tai20b')
    cmd = [work / 'bnbdrv', '-s', 'none.sym', '-u', str(ub), '-p', HERE / 'demo.par',
           '-d', '2', ROOT / 'qaplib/tai20b.dat']
    env = {k:v for k,v in os.environ.items() if not k.startswith(('DNN_', 'QAP_'))}
    env.update(OPENBLAS_NUM_THREADS='1', VECLIB_MAXIMUM_THREADS='1', OMP_NUM_THREADS='1')
    with gzip.open(HERE/'records.json.gz','rt') as f:
        ref = [x for x in json.load(f) if x['case']=='tai20b'][:2]
    print('order start   QPB           first DNN      cut bound      outcome kids  pool   iterations')
    for mode, start in enumerate(('YZ+P', 'YZ', 'P', 'cold', 'Z+P', 'Z', 'RZ+P', 'RZ')):
        for case in ref:
            rows = ','.join(map(str,case['rows']))
            name = work / f'path-{mode}-{rows}'
            env.update(ORDER_ROWS=rows, ORDER_DROP=str(mode), QAP_NODE_TRACE=str(name),
                       QAP_DNN_TRACE=str(name)+'.dnn')
            subprocess.run(cmd, cwd=work, env=env, check=True, stdout=subprocess.DEVNULL)
            lines = [s.split() for s in name.read_text().splitlines()]
            check(len(lines)==3, 'Expected just the two-step path')
            old = {s.split()[2]:s.split() for s in case['nodes']}
            for p in lines[:2]:
                check(p[:10]==old[p[2]][:10], 'Prefix changed')
            y = lines[2]
            check(set(y[2].split(','))=={'6:13','9:8'}, 'Wrong pair')
            check(y[:4]==old[y[2]][:4] and y[6]==old[y[2]][6], 'QPB or cutoff changed')
            if not mode:
                check(y[:-1]==old[y[2]][:-1], 'Full-run decision changed')
            t = Path(str(name)+'.dnn').read_text().splitlines()[-1].split()
            field = lambda f: t[t.index(f)+1]
            check(int(field('warm'))==int(mode//2 != 1) and int(field('pool'))==int(mode%2 == 0), 'State mismatch')
            print(rows, f'{start:6}', *y[3:6], f'  {y[7]:4} {y[10]:4} {field("kept"):5}', '/'.join(t[i+1] for i,a in enumerate(t) if a=='iters'), flush=True)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as folder:
        build(Path(folder), patch)
        run(Path(folder))
