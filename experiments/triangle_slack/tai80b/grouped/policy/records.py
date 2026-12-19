"""Replay tai35b in a clean scratch build. Write one compressed trace bundle to stdout."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parents[4] / 'bench')]
from below import child
from design import diag
from parallel import State


def digest(data):
    return hashlib.sha256(data).hexdigest()


def solve(folder, exe, parent, pick, depth):
    """One open node at a time. Keep a fingerprint of each surviving checkpoint."""
    if not args.existing:
        (folder / 'warm').mkdir(parents=True)
        parent.zero_stats()
        parent.write(str(folder / 'in.state'), nodes=[pick])
        env = dict(os.environ, QAP_DNN_WARM_DIR=str((folder / 'warm').absolute()))
        for ext in ('node', 'dnn', 'rc'):
            env[f'QAP_{ext.upper()}_TRACE'] = str((folder / f'parent.{ext}').absolute())
        with (folder / 'parent.log').open('w') as log:
            subprocess.run([f'./{exe}', '-p', 'screen.par', '--allow-settings-change',
                            '-d', str(depth), '-r', folder / 'in.state', '-o', folder / 'parent.state',
                            'qaplib/tai35b.dat'], env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    x = {f.suffix[1:]: f.read_text().strip() for f in folder.glob('parent.*')
         if f.suffix in ('.node', '.rc', '.dnn')}
    for line in (folder / 'parent.log').read_text().splitlines():
        if line.startswith(('geo ', 'contest ')):
            x[line.split()[0]] = line
    if depth == 3 or x['node'].split()[7] != 'B':
        return x, None
    st = State(folder / 'parent.state')
    line = x['node'].split()[9]
    x['kept'] = {}
    w = st.nodes[0][1]
    token = Path(w.ref).read_bytes()
    x['warm'] = [digest(w.text.rpartition(' ')[0].encode()), digest(token)]
    for node, warm in st.nodes:
        assert warm.text == w.text
        p = node.split()[5:40]
        label = p[18] if line == 'r18' else str(p.index(line[1:]))
        assert label not in x['kept']
        x['kept'][label] = digest(node.encode())
    if line == 'r18':
        y = diag(token, 34)
        free = [j for j in range(35) if j != int(x['node'].split()[2][3:])]
        x['row'] = dict(zip(free, (y[18, j] for j in range(34))))
    return x, st


def run():
    root = State('n35/root.state')
    panel = {}
    for i in range(35):
        prefix = 'below35' if i in (26, 15, 1, 30, 18, 4, 11, 7) else 'policy'
        folder = Path(prefix) / f'r19-19-{i}'
        pick = child(root, 19, i)
        a, row = solve(folder, 'base', root, pick, 1)
        panel[i] = a
        if row is None:
            continue
        a['alternative'], _ = solve(folder / 'verified', 'contest', root, pick, 1)
        if i in (8, 12):
            others = sorted(int(j) for j in a['kept'] if j != '26')
            rest = [k for k in range(35) if k not in (18, 19)]
            test = f"row-other 18 200 0 {' '.join(map(str, others))}\nforbid 26 200 0 {' '.join(map(str, rest))}\n"
            if not args.existing:
                (folder / 'test').write_text(test)
                with (folder / 'result').open('w') as out:
                    subprocess.run(['./group_probe', 'qaplib/tai35b.dat', folder / 'parent.state',
                                    '283315445.05'], text=True, input=test, stdout=out, check=True)
            assert (folder / 'test').read_text() == test
            a['test'], a['result'] = test, (folder / 'result').read_text()
        a['children'] = {}
        for j in a['kept']:
            path = folder / f'j{j}'
            k = child(row, 18, int(j))
            b, col = solve(path, 'base', row, k, 2)
            a['children'][j] = b
            if col is None:
                continue
            b['screen'], _ = solve(path / 'treated', 'screened', row, k, 2)
            if i != 26:  # Original three lines already timed in below.zip.
                b['children'] = {r: solve(path / f'i{r}', 'base', col, child(col, int(r), 5), 3)[0]
                                 for r in b['kept']}
    return panel


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--existing', action='store_true', help='only read completed scratch outputs')
    args = parser.parse_args()
    sys.stdout.buffer.write(gzip.compress(json.dumps(run(), indent=1).encode(), mtime=0))
