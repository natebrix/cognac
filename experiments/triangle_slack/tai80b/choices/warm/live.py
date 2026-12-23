"""One Taillard root. Measure candidate subtrees and replay six probes per line."""
import gzip
import json
import os
from pathlib import Path
from itertools import product
from collections import Counter
import statistics
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'order'))
import order

CASE = 'tai20b'
N, UB = order.problem(CASE)
PAR = (HERE.parent/'order/demo.par').read_text()
LINES = ('r18','r16','c17','c12')  # sb.k=2, verified from each warm sweep
RECORD = HERE/'warm.json.gz'


def inject(folder):
    # Force the root after Rule 9 has scored the four candidates. Everywhere
    # else use its normal one per side. Copy into a temporary build only.
    for name, changes in {
        'branch.C': [
            ('kr = kc = (shortlist_mode == 2) ? 1 : xbar_lines_per_side();',
             'kr = kc = assign.nfix ? xbar_lines_per_side() : 2;'),
            ('      if (size_score)\n\tla_cells.push_back({di, dj,',
             '''      if (assign.nfix == 1)
        fprintf(stderr,"cell %d:%d %.9f\\n",i,j,U->me[di][dj]+bound);
      if (size_score)
\tla_cells.push_back({di, dj,'''),
            ('  const BranchLine line{chose_row, row_in_assign};', '''
  if (!assign.nfix && getenv("ROOT_LINE")) {
    const char *p=getenv("ROOT_LINE");
    chose_row = *p=='r';
    row_in_assign = row_in_U = atoi(p+1);
  }
  const BranchLine line{chose_row, row_in_assign};''')],
        'bnb.C': [
            ('      sh = shortfall(rr.lb, fath);', '''      sh = shortfall(rr.lb, fath);
      fprintf(stderr, "probe %d:%d %.9f %.6f %d %d\\n", frow[a], fcol[b],
              sh, double(clock()-tc)/CLOCKS_PER_SEC, int(sp!=NULL), int(pooled));''')]
    }.items():
        src = (order.ROOT/'latest'/name).read_text()
        for anchor, replacement in changes:
            assert src.count(anchor) == 1, anchor
            src = src.replace(anchor, replacement)
        (folder/name).write_text(src)


def collect(folder):
    import shutil
    for pattern in ('*.C','*.c','*.h','makefile'):
        for path in (order.ROOT/'latest').glob(pattern):
            shutil.copy(path, folder)
    inject(folder)
    cmd = ["make", "-s", "-j1", "DNN=1"]
    if os.getenv("OPENBLAS32_DIR"):
        cmd.append("OPENBLAS32_DIR=" + os.environ["OPENBLAS32_DIR"])
    subprocess.run(cmd, cwd=folder, check=True)
    result = {}
    for name in (30, 50, *LINES):
        nodes = folder/f'{name}.nodes'
        env = {k:v for k,v in os.environ.items() if not k.startswith(('DNN_', 'QAP_'))}
        env.pop('ROOT_LINE', None)
        env.update(OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', QAP_NODE_TRACE=str(nodes))
        params = PAR
        cmd = [folder/'bnbdrv','-s','none.sym','-u',str(UB),'-p','test.par']
        if isinstance(name,int):
            params = PAR.replace('[block all]', f'''[sb test]
sb.k = 2
sb.iters = {name}
[block root]
when = depth 0
branch = b
bounds = q, dnn
strong = test

[block rest]''')
            cmd += ['-d','0']
            env.update(QAP_SB_TRACE=str(folder/f'{name}.sb'))
        else:
            env.update(ROOT_LINE=name)
        (folder/'test.par').write_text(params)
        t = os.times()
        p = subprocess.run(cmd+[order.ROOT/'qaplib'/f'{CASE}.dat'], cwd=folder, env=env,
                           capture_output=True,text=True, check=True)
        elapsed = os.times()
        cpu = elapsed.children_user - t.children_user + elapsed.children_system - t.children_system
        sb = (folder/f'{name}.sb').read_text() if isinstance(name,int) else ''
        result[str(name)] = dict(nodes=nodes.read_text().splitlines(), cpu=round(cpu,3), sb=sb,
                          log=[s for s in p.stderr.splitlines() if s.startswith(('cell ','probe '))])
        print(name, cpu, len(result[str(name)]['nodes']), sb, flush=True)
    result['stock'] = stock(folder)
    result['qpb'] = result[LINES[0]]['log']
    for name in LINES:
        cells = result[name].pop('log')
        assert cells == result['qpb']
    RECORD.write_bytes(gzip.compress(json.dumps(result).encode(),mtime=0))


def stock(folder):
    env = {k:v for k,v in os.environ.items() if not k.startswith(('DNN_', 'QAP_'))}
    env.update(OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', QAP_NODE_TRACE=str(folder/'natural.node'))
    cmd = [order.ROOT/'latest/bnbdrv','-s','none.sym','-u',str(UB),'-d','0','-p',
           HERE.parent/'order/demo.par',order.ROOT/'qaplib'/f'{CASE}.dat']
    subprocess.run(cmd,cwd=folder,env=env,stdout=subprocess.DEVNULL,check=True)
    return (folder/'natural.node').read_text().strip()


def report(raw):
    print('tai20b root. Candidate subtree CPU seconds include the common root.')
    print('Stock Rule 9', raw['stock'].split()[9])
    print('line  nodes   CPU s')
    for name in LINES:
        x = raw[name]
        seen, kids = {}, Counter()
        for line in x['nodes']:
            _, d, path, q, y, cp, cutoff, fate, _, branch, count, cpu = line.split()
            assert path not in seen and cutoff == raw['stock'].split()[6] and 0 < UB-float(cutoff)<2
            if path == '-':
                assert branch == name and int(count) == N
            else:
                parent, _, fix = path.rpartition(',')
                parent = parent or '-'
                kids[parent] += 1
                i,j = fix.split(':')
                assert seen[parent][0] in ('r'+i, 'c'+j)
            seen[path] = branch, int(count) if fate=='B' else 0
        assert all(kids[p]==k for p,(_,k) in seen.items())
        assert x['nodes'][0].split()[:9] == raw['stock'].split()[:9]
        print(f'{name:4}  {len(seen):4}  {x["cpu"]:6.2f}')
    q = {k:float(v) for _,k,v in map(str.split, raw['qpb'])}
    def line_cells(name):
        return sorted([k for k in q if k.split(':')[int(name[0]=='c')]==name[1:]],key=q.get)
    names = {name:line_cells(name) for name in LINES}
    assert all(len(v)==N for v in names.values()) and len(q)==4*N-4
    cut = [2+i*(N-2)//4 for i in range(5)]
    bins = [range(a,b) for a,b in zip(cut,cut[1:])]
    print('steps  sample    picks (line order above)    tree_s    probe_s     sum_s')
    for cap in ('30','50'):
        r = raw[cap]
        assert set(k.split(':')[0] for k in r['sb'].split('|')[-1].split())==set(names)
        probe = {k:(float(gap),float(cpu)) for _,k,gap,cpu,w,p in map(str.split,r['log']) if w==p=='1'}
        assert probe.keys()==q.keys()
        for mode in ('six','all'):
            costs, trees, chosen = [], [], Counter()
            for ranks in (product(*bins) if mode=='six' else [range(N)]):
                if mode=='six':
                    indices=[(0,1),(1,1)]+[(i,len(group)) for i,group in zip(ranks,bins)]
                else:
                    indices=[(i,1) for i in ranks]
                pick=min(names,key=lambda k:sum(probe[names[k][i]][0]*w for i,w in indices))
                chosen[pick]+=1
                used={v[i] for v in names.values() for i,_ in indices}
                costs.append(sum(probe[j][1] for j in sorted(used)))
                trees.append(raw[pick]['cpu'])
            if mode=='all':
                assert r['sb'].split('chose ')[1].split()[0]==pick
            a,b=map(statistics.mean,(trees,costs))
            print(f'{cap:5}  {mode:5}  {str([chosen[k] for k in names]):>24} {a:8.2f} {b:10.2f} {a+b:9.2f}')


if __name__ == '__main__':
    if sys.argv[1:]==['--run']:
        with tempfile.TemporaryDirectory() as tmp:
            collect(Path(tmp))
    report(json.loads(gzip.decompress(RECORD.read_bytes())))
