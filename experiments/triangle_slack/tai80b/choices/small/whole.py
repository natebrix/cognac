"""Compare QPB lookahead scores on complete small Taillard b solves. Build latest/bnbdrv first."""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import gzip
import json
import os
import subprocess
from statistics import mean

ROOT = Path(__file__).resolve().parents[5]


def run(tmp, n, rule, width, proof=False):
    name = f'tai{n}b'
    instance = ROOT / f'qaplib/{name}.dat'
    spec = (ROOT / 'infra/phase1/recipes/tai80b_frontier.par').read_text()
    regions = ROOT / f'experiments/bound_lab/regions/regions/{name}.comb.txt'
    if n < 20:
        regions = Path(__file__).with_name(f'{name}.comb.txt')
    if rule == '11@4':
        # Duplicate the depth 3–4 policies with only the selector changed.
        branches = spec[spec.index('[branch r9-la12'):spec.index('[dnn dnn-nogiveup]')]
        blocks = spec[spec.index('[block d3-4-gt'):spec.index('[block d5-')]
        d4 = blocks.replace('d3-4', 'd4').replace('3:4', '4').replace('r9-', 'r11-')
        alt = branches.replace('r9-', 'r11-').replace('rule = 9', 'rule = 11')
        spec = spec.replace(branches, branches + alt).replace(blocks, d4 + blocks)
    elif rule == 11:
        spec = spec.replace('rule = 9', 'rule = 11')
    # Keep the root inexpensive, and exercise branching even where RC would close it.
    spec = (spec.replace('../infra/phase1/recipes/tai80b.regions', str(regions))
            .replace('cut.cp_iters = 3000', 'cut.cp_iters = 100')
            .replace('cut.rc_max_free = 80', 'cut.rc_max_free = 0')
            .replace('dnn.packet_geo = 1', 'dnn.packet_geo = 0')
            .replace('5:78', f'5:{n-2}')
            .replace('[settings]', f'[settings]\nbranch.la_exp = 32\nbranch.xbar_lines = {width}'))
    (tmp / 'test.par').write_text(spec)
    _, best, *ref = map(int, (ROOT / f'QAPSOLN/{name}.sln').read_text().split())
    env = {k: v for k, v in os.environ.items() if not k.startswith(('QAP_', 'DNN_'))}
    env.update(OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', QAP_NODE_TRACE='nodes.txt')
    subprocess.run([ROOT / 'latest/bnbdrv', '-p', 'test.par', '-u', str(best if proof else best+1), '-o', 'result',
                    instance], cwd=tmp, env=env, stdout=subprocess.DEVNULL, check=True)
    state = {k: v for k, *v in map(str.split, (tmp/'result').read_text().splitlines())}
    # With the optimal cutoff, the solver has no better permutation to report.
    perm = [i-1 for i in ref] if proof else list(map(int, state['incumbent'][2:]))
    assert state['nodes'] == ['0']
    return dict(instance=name, proof=proof, rule=rule, width=width, cpu=float(state['times'][0]),
                objective=int(state['incumbent'][0]), permutation=perm, nodes=int(state['counters'][0]),
                trace=list(map(str.split, (tmp/'nodes.txt').read_text().splitlines())))


def check(r, n, rule, width, proof):
    name = f'tai{n}b'
    assert (r['instance'], r['rule'], r['width'], r['proof']) == (name, rule, width, proof)
    size, *data = map(int, (ROOT / f'qaplib/{name}.dat').read_text().split())
    best = int((ROOT / f'QAPSOLN/{name}.sln').read_text().split()[1])
    perm = r['permutation']
    assert size == n and len(data) == 2*n*n and sorted(perm) == list(range(n))
    obj = sum(data[i*n+j] * data[n*n+perm[i]*n+perm[j]] for i in range(n) for j in range(n))
    assert obj == best == r['objective']
    rows = r['trace']
    assert len(rows) == r['nodes'] + sum(x[7] == 'P' for x in rows)
    assert rows[0][:3] == ['node', '0', '-']
    lines = {x[2]: int(x[10]) for x in rows if x[7] == 'B'}
    counts = Counter(x[2].rpartition(',')[0] or '-' for x in rows if x[2] != '-')
    assert len(rows) == len(set(x[2] for x in rows))
    assert counts == Counter(lines)


def plan():
    order = [(9, 1), (11, 1), (11, 2), (9, 2)]
    for n in (20, 15, 12):
        for rule, width in order + order[::-1]:
            yield n, rule, width, False
    for rule in (9, 11):
        yield 20, rule, 1, True
    for rule in (9, '11@4', '11@4', 9):
        yield 20, rule, 1, False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, metavar='OUTPUT.json.gz',
                        help='repeat the solves and write a new archive')
    out = parser.parse_args().run
    if out:
        results = []
        for config in plan():
            with TemporaryDirectory() as work:
                result = run(Path(work), *config)
            check(result, *config)
            results.append(result)
        out.write_bytes(gzip.compress(json.dumps(results).encode(), mtime=0))
    else:
        results = json.loads(gzip.decompress(Path(__file__).with_name('small.json.gz').read_bytes()))
    assert len(results) == len(list(plan()))
    for r, config in zip(results, plan()):
        check(r, *config)
    print('problem width   rule9 nodes seconds   rule11 nodes seconds   CPU change   first change')
    for i, w in [(i, w) for i in (0, 8, 16) for w in (1, 2)] + [(24, 1), (26, 1)]:
        size = 8 if i < 24 else 2 if i == 24 else 4
        panel = [r for r in results[i:i+size] if r['width'] == w]
        a = next(r for r in panel if r['rule'] == 9)
        b = next(r for r in panel if r['rule'] != 9)

        def cpu(rule):
            group = [r for r in panel if r['rule'] == rule]
            assert all([z[:-1] for z in x['trace']] == [z[:-1] for z in group[0]['trace']] for x in group)
            return mean(r['cpu'] for r in group)

        t, u = cpu(a['rule']), cpu(b['rule'])
        change = next((f"depth {x[1]} {x[9]}/{x[10]} -> {y[9]}/{y[10]}"
                       for x, y in zip(a['trace'], b['trace']) if x[9] != y[9]), 'same lines')
        label = ' (optimal cutoff)' if a['proof'] else ' (depth 4 only)' if i == 26 else ''
        print(f"{a['instance']} {w:5} {a['nodes']:12} {t:7.3f} {b['nodes']:14} {u:7.3f} "
              f"{100*(u/t-1):+10.1f}%   {change}{label}")


if __name__ == '__main__':
    main()
