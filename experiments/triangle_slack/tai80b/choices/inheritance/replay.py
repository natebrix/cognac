"""Paired inherited-state diagnostics, using the small forced-order and strong-branching panels."""
import argparse
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'order'))
from order import ROOT, build, check, problem

CASES = [('tai20b', a) for a in ('r18','r16','c17','c12')]
CASES += [(name, a) for name in ('tai20b','tai12b','tai15a') for a in ('6,9','9,6')]


def inject(work):
    # Match the two archived root shortlists in warm/live.py and order/order.py.
    f = work / 'branch.C'
    source = f.read_text()
    edits = [
        ('      if (size_score)\n\tla_cells.push_back({di, dj,',
         '''      if (assign.nfix == 1)
        fprintf(stderr,"cell %d:%d %.9f\\n",i,j,U->me[di][dj]+bound);
      if (size_score)
\tla_cells.push_back({di, dj,'''),
        ('if (assign.nfix < 2) {', 'if (getenv("ORDER_ROWS") && assign.nfix < 2) {'),
        ('kr = kc = (shortlist_mode == 2) ? 1 : xbar_lines_per_side();',
         'kr = kc = assign.nfix ? xbar_lines_per_side() : 2;'),
        ('  const BranchLine line{chose_row, row_in_assign};', """
  if (!assign.nfix && getenv("ROOT_LINE")) {
    const char *p = getenv("ROOT_LINE");
    chose_row = *p=='r';
    row_in_assign = row_in_U = atoi(p+1);
  }
  const BranchLine line{chose_row, row_in_assign};""")]
    for start, new in edits:
        check(source.count(start) == 1, start)
        source = source.replace(start, new)
    f.write_text(source)
    f = work / 'bnb.C'
    source = f.read_text()
    anchor = 'if (export_cut_state && !dnn_fathomed) *save = std::move(cut_state);'
    check(source.count(anchor) == 1, 'Review saved Y')
    source = source.replace(anchor, anchor + '''
          if (!node.depth && !atoi(getenv("TEST_DEPTH")) && save) {
            const int size = m*m;
            if (int(dnn_xbar.size()) != size || save->Y.size()!=size_t(size+1)*(size+1)) exit(3);
            for (int a=0;a<size;a++)
              fprintf(stderr, "rootY %d:%d %.17g %.17g %.17g\\n",a/m,a%m, dnn_xbar[a],
                      save->Y[size_t(a+1)*(size+2)],save->Y[a+1]);
          }''')
    anchor = 'if (warm_y > 0 && dnn_warm_child(pw, di, dj, start, warm_y)'
    check(source.count(anchor)==1, anchor)
    f.write_text(source.replace(anchor, 'int how = warm_y;\n' + (HERE/'parent.inc').read_text() +
                                '          if (how > 0 && dnn_warm_child(pw, di, dj, start, how)'))


def one(work, name, lines, mode):
    depth = 0 if not lines else 2 if ',' in lines else 1
    _, ub = problem(name)
    env = {k:v for k,v in os.environ.items() if not k.startswith(('DNN_','QAP_')) and
           k not in {'ORDER_ROWS','ROOT_LINE','RESTRICT_Y'}}
    env.update(OPENBLAS_NUM_THREADS='1', VECLIB_MAXIMUM_THREADS='1', OMP_NUM_THREADS='1')
    if lines:
        env['ORDER_ROWS' if depth==2 else 'ROOT_LINE'] = lines
    if mode != 'regular':
        env[mode] = '1'
    base = work / f'{name}-{lines}-{mode}'
    env.update(TEST_DEPTH=str(depth), QAP_NODE_TRACE=str(base), QAP_DNN_TRACE=str(base)+'.dnn')
    t = os.times()
    cmd = [work/'bnbdrv', '-s','none.sym','-u',str(ub),'-p',HERE.parent/'order/demo.par',
           '-d',str(depth),ROOT/'qaplib'/f'{name}.dat']
    result = subprocess.run(cmd,cwd=work,env=env,capture_output=True,text=True,check=True)
    u = os.times()
    cpu = u.children_user-t.children_user+u.children_system-t.children_system
    obs = [s.split()[1:] for s in result.stderr.splitlines() if s.startswith('pair ')]
    nodes = [x.split() for x in base.read_text().splitlines()]
    if not lines:
        qp = {x.split()[1]:float(x.split()[2]) for x in result.stderr.splitlines() if x.startswith('cell ')}
        print(name,len(qp),round(cpu,3),flush=True)
        xy = {x[1]:list(map(float,x[2:])) for x in map(str.split,result.stderr.splitlines())
              if x and x[0]=='rootY' and x[1] in qp}
        check(set(xy)==set(qp),'Missing root marginals')
        return dict(name=name,cpu=cpu,qp=qp,nodes=nodes,xy=xy)
    dnn = Path(str(base)+'.dnn').read_text().splitlines()
    calls = [s.split(' | ')[1] for s in dnn if int(s.split()[3]) == depth]
    check(len(calls) == len(obs) and all(' warm 1 ' in s for s in calls), 'Unexpected cold call')
    if (name,lines) in CASES:
        check(all(' pool 1 ' in s for s in calls), 'Paired arm missing pool')
    print(name,lines,mode,round(cpu,3),len(obs),flush=True)
    return dict(name=name,lines=lines,mode=mode,cpu=cpu,obs=obs,nodes=nodes)


def collect(work, out):
    rows = []
    for i,(name,lines) in enumerate(CASES):
        modes = ['regular','RESTRICT_Y']
        if i%2: modes.reverse()
        for mode in modes:
            rows.append(one(work,name,lines,mode))
            out.write_bytes(gzip.compress(json.dumps(rows).encode(),mtime=0))


def panel(work, out):
    trials = [one(work,'tai20b','','regular')]
    for name in ('tai12b','tai15b','tai25b'):
        n,_ = problem(name)
        root = one(work, name, '', 'regular')
        qp = root['qp']
        lines = [side + str(i) for side in 'rc' for i in range(n)
                 if all((f'{i}:{j}' if side=='r' else f'{j}:{i}') in qp for j in range(n))]
        check(len(lines)==4, lines)
        root['arms'] = [one(work,name,line,'regular') for line in lines]
        trials.append(root)
        out.write_bytes(gzip.compress(json.dumps(trials).encode(),mtime=0))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',type=Path,required=True)
    args = parser.parse_args()
    args.run.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        build(work,inject)
        collect(work,args.run/'paired.json.gz')
        panel(work,args.run/'panel.json.gz')
