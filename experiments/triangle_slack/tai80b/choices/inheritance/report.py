"""Validate both archives, compare matched starts, then check two sibling rankings."""
from collections import Counter
import gzip
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from replay import CASES, HERE, check, problem


def read(path):
    with gzip.open(path, 'rt') as handle:
        return json.load(handle)


def by_key(run):
    depth = 1 + int(',' in run['lines'])
    nodes = {x[2]:x for x in run['nodes'] if int(x[1])==depth}
    obs = {x[0]:list(map(float,x[1:])) for x in run['obs']}
    check(len(nodes)==len(obs)==len(run['obs']) and nodes.keys()==obs.keys(), 'Target coverage')
    return nodes, obs


def paired(runs, warm, order):
    check(len(runs)==2*len(CASES), 'Missing arm')
    totals = Counter()
    print('name    line     n  switch    branches C/R/mix    child CPU C/R/mix    score ms')
    for i, (name,line) in enumerate(CASES):
        a,b = runs[2*i:2*i+2]
        if i%2:
            a,b = b,a
        for run, mode in [(a,'regular'),(b,'RESTRICT_Y')]:
            check((run['name'],run['lines'],run['mode'])==(name,line,mode), 'Arm order')
        depth = 1+int(',' in line)
        archive = warm[line] if depth==1 else next(x for x in order if x['case']==name
                                                   and ','.join(map(str,x['rows']))==line)
        expected = {z[2]:z[:-1] for z in map(str.split,archive['nodes']) if int(z[1])<=depth}
        check({z[2]:z[:-1] for z in a['nodes']}==expected, 'Archived baseline changed')
        check([z[:-1] for z in a['nodes'] if int(z[1])<depth] ==
              [z[:-1] for z in b['nodes'] if int(z[1])<depth], 'Prefix changed')
        left,p = by_key(a)
        right,q = by_key(b)
        check(left.keys()==right.keys(), 'Pairs differ')
        stats = Counter()
        for k,x in left.items():
            y = right[k]
            check(x[3]==y[3] and x[6]==y[6] and p[k][:-1]==q[k][:-1], k)
            mass,r,c,_,cost = p[k]
            switch = r<c
            stats.update(n=1, switch=switch, score=cost, active=mass>=.05)
            for arm,z in zip('CRM',(x,y,y if switch else x)):
                stats['t'+arm] += float(z[-1])
                stats['b'+arm] += z[7]=='B'
                stats['f'+arm] += int(z[10]) if z[7]=='B' else 0
            if x[7]!=y[7]:
                print(f'  {k} {x[7]} -> {y[7]}, mass {mass:.4f}, switch {switch}')
        totals.update(stats)
        show(f'{name:7s} {line:5s}',stats)
    show('Total        ',totals)
    print('Children generated C/R/mix',*[totals['f'+arm] for arm in 'CRM'])
    print('At or above 0.05',totals['active'],'   Process CPU',round(sum(x['cpu'] for x in runs),3))


def show(label,s):
    print(f'{label} {s["n"]:4d}  {s["switch"]:4d}     '+
          ''.join(f'{s["b"+arm]:4d}' for arm in 'CRM')+'    '+
          ''.join(f'{s["t"+arm]:7.3f}' for arm in 'CRM')+f'   {1000*s["score"]:7.3f}')


def credit(score,pairs):
    return sum((score(i)>score(j)) + .5*(score(i)==score(j)) for i,j in pairs)


def rank(trial):
    name,arms,qp,xy = (trial[k] for k in ('name','arms','qp','xy'))
    check(all(a['nodes'][0][3:7]==trial['nodes'][0][3:7] for a in arms),'Root changed')
    n,ub = problem(name)
    check(len(qp)==4*n-4 and len(arms)==4,'Expected two rows and two columns')
    stats = Counter()
    fields = ('n','b','pairs','q','m','x','y','q2','m2','x2','y2','open','qo','mo','xo','yo')
    print(name,'line',*(f'{k:>5s}' for k in fields))
    for a in arms:
        nodes,p = by_key(a)
        line = a['lines']
        root = a['nodes'][0]
        check(a['name']==name and a['mode']=='regular' and root[9]==line and
              int(root[10])==len(nodes) and 0<ub-float(root[6])<2, 'Wrong root')
        check(all(x[6]==root[6] and x[7] in ('B','C','D') for x in nodes.values()), line)
        check(all(xy[k][1]==p[k][0] for k in nodes),'Parent diagonal changed')
        b = {k for k in nodes if nodes[k][7]=='B'}
        c = set(nodes)-b
        mixed = [(i,j) for i in b for j in c]
        gap = {i:float(nodes[i][6])-max(float(x) for x in nodes[i][3:6] if x!='-') for i in b}
        open_pairs = [(i,j) for i in b for j in b if gap[i]>gap[j]]
        row = Counter(n=len(nodes),b=len(b),pairs=len(mixed),open=len(open_pairs))
        for key,score in [('q',lambda k:-qp[k]), ('m',lambda k:p[k][0]), ('x',lambda k:xy[k][0]),
                          ('y',lambda k:xy[k][2])]:
            row[key] = credit(score,mixed)
            row[key+'o'] = credit(score,open_pairs)
            best = sorted(nodes,key=lambda k:(-score(k),k))[:2]
            row[key+'2'] = len(b.intersection(best))
        stats.update(row)
        print('       ',line,*(f'{row[k]:5g}' for k in fields))
    print('       all',*(f'{stats[k]:5g}' for k in fields))
    return stats


if __name__=='__main__':
    out = Path(sys.argv[1]) if len(sys.argv)>1 else HERE
    a = read(out/'paired.json.gz')
    w = read(HERE.parent/'warm/warm.json.gz')
    paired(a,w,read(HERE.parent/'order/records.json.gz'))
    pilot,*tests = read(out/'panel.json.gz')
    check(pilot['name']=='tai20b' and pilot['qp']=={x[1]:float(x[2]) for x in map(str.split,w['qpb'])},
          'Pilot shortlist changed')
    pilot['arms'] = [x for x in a if x['mode']=='regular' and ',' not in x['lines']]
    rank(pilot)
    check([x['name'] for x in tests]==['tai12b','tai15b','tai25b'],'Incomplete panel')
    total = Counter()
    for x in tests:
        total.update(rank(x))
    print('Fresh panel totals',dict(total))
    print('Fresh panel process CPU including shortlist runs',
          round(sum(x['cpu']+sum(a['cpu'] for a in x['arms']) for x in tests),3))
    print('Additional pilot root process CPU',round(pilot['cpu'],3))
