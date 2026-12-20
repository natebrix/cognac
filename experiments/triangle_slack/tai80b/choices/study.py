"""Audit the QPB replay against the public tai80b collect. No solver needed."""
from collections import defaultdict
import csv
import gzip
import math
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np
from scipy.stats import spearmanr

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from replay import DATA, PARENTS, RUN, panel

CUTOFF = 818415043.05


def load():
    cells, scores = defaultdict(dict), defaultdict(dict)
    with gzip.open(HERE/'scores.gz','rt') as records:
        for line in records:
            kind, parent, *f = line.split()
            j = int(parent)
            if kind == 'cell':
                i, k = map(int, f[:2])
                assert (i,k) not in cells[j] and (j == 80 or (i != 6 and k != j))
                cells[j][i,k] = tuple(map(float, f[2:]))
            else:
                assert kind == 'line' and f[0] not in scores[j]
                scores[j][f[0]] = float(f[1])
    assert sum(len(v) for v in cells.values())==6726
    assert set(scores) == set(panel()) | {80}
    # Check that all original root lines reproduce before comparing alternative scores.
    for s in (HERE.parent/'replay_lookahead.txt').read_text().splitlines():
        if s[0] in 'rc':
            k, v = s.split()
            assert abs(scores[80][k]-float(v)) < 1.
    return cells, scores


def contest(cells, scores):
    print('Line winners on the fixed slates. Asterisks mark a switch at L=32.')
    print('fix      used    R9     L16   L32   L64   R9 margin %')
    for j in [80, *panel()]:
        alternatives = scores[j]
        keys = sorted(alternatives, key=alternatives.get, reverse=True)
        size = 80 if j==80 else 79
        assert len(keys)==(12 if j==80 else 6)
        shortfalls = {}
        for k in keys:
            axis = int(k[0]=='c')
            sel = [v for ij, v in cells[j].items() if ij[axis] == int(k[1:])]
            assert len(sel)==size
            a = np.array(sel)
            assert np.ptp(a[:,0]) < .01
            assert np.max(a[:,1]) < CUTOFF
            shortfalls[k] = (CUTOFF-a[:,1])/(CUTOFF-a[0,0])
        winners = [min(keys,key=lambda k:np.exp(L*shortfalls[k]).sum()) for L in (16,32,64)]
        margin = 100*(1-alternatives[keys[1]]/alternatives[keys[0]])
        path, used = ('root','r6') if j==80 else (f'6:{j}',PARENTS[j]['line'])
        print(f'{path:8} {used:6} {keys[0]:6} ' + ' '.join(f'{k:5}' for k in winners) +
              f' {margin:9.5f}' + (' *' if winners[1]!=keys[0] else ''))

    print('\nRow 11 minus the recorded row, child QPB bounds in millions.')
    print('Higher favors row 11. Hardest ten selected separately on each line.')
    print('fix      used    mean     lowest    mean of lowest ten')
    for j in panel():
        used = PARENTS[j]['line']
        if used == 'r11':
            continue
        def stats(line):
            b = sorted(v[1]/1e6 for (i, _), v in cells[j].items() if i == int(line[1:]))
            assert len(b) == 79
            return np.array([np.mean(b), b[0], np.mean(b[:10])])
        mean, low, tail = stats('r11') - stats(used)
        print(f'6:{j:<6} {used:5} {mean:+7.3f}   {low:+7.3f}   {tail:+7.3f}')


def root_check(cells):
    # Positive weight for every original child, including the 10 closed cases.
    x = {j:cells[80][6,j][1]/1e6 for j in range(80)}
    gaps = {j:PARENTS[j]['gap']/1e6 if j in PARENTS else 0. for j in x}
    risk = {j:-cells[80][6,j][2] for j in x}
    print(f"\nr6 child lookahead difficulty vs exit gap, Spearman {spearmanr(list(risk.values()),list(gaps.values())).statistic:.3f}")
    # A transfer check on six column alternatives observed in the earlier wide Mac pilot.
    with ZipFile(HERE.parent/'c7.zip') as z:
        rows = list(csv.DictReader(z.read('comparison.csv').decode().splitlines()))
    print('QPB to CP exit gap, fit on r6 only. Paired Mac data, millions.')
    # Exclude the six previous r6 test cases from training for both checks.
    train = [j for j in x if f'6:{j}' not in {r['fix'] for r in rows}]
    assert len(train) == 74
    model = np.polyfit([x[j] for j in train], [gaps[j] for j in train], 1)
    for name in ('r6','c7'):
        xx, yy, w = [], [], []
        for r in rows:
            if r['line']!=name:
                continue
            i,k = map(int,r['fix'].split(':'))
            if name=='r6':
                # Independent first-level QPB from the actual warm Mac probes.
                assert all(abs(b-float(r['qpb'])) < .001 for b, *_ in cells[k].values())
            xx.append(cells[80][i,k][1]/1e6)
            w.append(float(r['weight']))
            yy.append((CUTOFF-float(r['cut']))/1e6)
        assert len(xx)==6
        pred = np.maximum(0, np.polyval(model,xx))
        print(f'{name} weighted predicted {np.average(pred,weights=w):.3f} observed {np.average(yy,weights=w):.3f}'
              f'   equal-weight predicted {pred.mean():.3f} observed {np.mean(yy):.3f}')
    return risk


def children(cells, risk):
    # Each original parent contributes its own sample. Do not pool its siblings
    # into both train and test. The draw analyses below give each draw one vote.
    draw = {r['key']:r for r in DATA['nodes']}
    assert len(draw)==len(DATA['nodes'])==270
    sums = defaultdict(lambda:np.zeros(2))
    for j,p in PARENTS.items():
        for r in p['known']:
            sums[j] += [r['kids'],r['cpu']/3600]
    rows = []
    for t in gzip.open(RUN/'nodes.txt.gz','rt'):
        _,dep,path,qpb,dnn,cp,cut,fate,rule,line,kids,cpu = t.split()
        assert dep=='2' and float(cut)==CUTOFF
        j = int(path.split(',')[0].split(':')[1])
        cell = tuple(map(int,path.split(',')[1].split(':')))
        parent, child, la = cells[j][cell]
        # J3_child_dim stays 80 (original dimension without symmetry).
        n = int(kids) if fate=='B' else 0
        w = draw.pop(path)['w']
        sums[j] += [n*w,float(cpu)*w/3600]
        rows.append((j,PARENTS[j]['gap']/1e6,(child-parent)/1e6,(la/80-child)/1e6,
                     max(0,CUTOFF-float(dnn))/1e6,n,float(cpu)/3600,cp!='-'))
    assert not draw and len(rows)==270
    assert np.allclose(sum(sums.values()),[142912,6276.8],atol=.05,rtol=0)
    full = sorted([j for j,p in PARENTS.items() if p['generated']==79],key=risk.get,reverse=True)
    assert len(full)==55
    print('\nAll 55 full-width parents by root lookahead difficulty, hardest first')
    print('parents    d2 nodes   estimated d2 CPU h   estimated d3 nodes')
    for part in (full[:18],full[18:37],full[37:]):
        kids, hours = sum(sums[j] for j in part)
        print(f'{len(part):7}    {79*len(part):8}   {hours:18.1f}   {kids:18.1f}')
    return np.array(rows).T


def predictions(rows):
    j,gap,gain,grand,dnn,n,cpu,cut = rows
    # Predict first DNN shortfall using only terms available at lookahead.
    # Parent and child QPB run on the same scale, distinct from the DNN bound.
    def heldout(*features, group=j):
        x = np.column_stack((np.ones(len(j)),*features))
        y = np.empty_like(dnn)
        for parent in np.unique(group):
            test = group==parent
            y[test] = x[test] @ np.linalg.lstsq(x[~test], dnn[~test],rcond=None)[0]
        return y
    print('\nFresh draw, 270 nodes. Leave out one parent at a time.')
    print('Predictor             DNN MAE M   rho kids   rho CPU   pairs   CP pairs')
    pairs = (j[:,None]==j) & (n[:,None]>0) & (n==0)
    cp_pairs = pairs & (cut[:,None]>0) & (cut>0)
    print(f'Pairs compare a branching sibling to a closed one. All {pairs.sum()}, both reached CP {cp_pairs.sum()}.')
    for name,s in [('parent',heldout(gap)),('parent + gain',heldout(gap,gain)),
                   ('parent + gain + next',heldout(gap,gain,grand)),('first DNN',dnn)]:
        win = s[:,None]>s
        ties = s[:,None]==s
        def count(mask):
            return (win[mask].sum()+.5*ties[mask].sum())
        print(f'{name:22} {np.mean(abs(s-dnn)):8.3f}   {spearmanr(s,n).statistic:8.3f}  '
              f'{spearmanr(s,cpu).statistic:8.3f}   {count(pairs):5.1f}   {count(cp_pairs):8.1f}')
    line = np.array([PARENTS[k]['line'] for k in j])
    print('Omit one entire chosen row from training. First DNN MAE, millions.')
    base = heldout(gap,group=line)
    pred = heldout(gap,gain,group=line)
    for k in np.unique(line):
        ix = line==k
        print(f'{k:4} {ix.sum():3}   parent {np.mean(abs(base[ix]-dnn[ix])):.3f}   '
              f'parent + gain {np.mean(abs(pred[ix]-dnn[ix])):.3f}')
    print('First DNN shortfall, millions. Descriptive bands only.')
    for low,high in [(0,4),(4,6),(6,math.inf)]:
        mask = (dnn>low)&(dnn<=high)
        print(f'({low},{high}]   {mask.sum():3} draws   {(n[mask]>0).sum():3} branched   {n[mask].sum():5.0f} children')


if __name__=='__main__':
    cells, scores = load()
    contest(cells,scores)
    predictions(children(cells,root_check(cells)))
