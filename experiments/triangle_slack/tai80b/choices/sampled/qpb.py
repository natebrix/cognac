"""Recover QPB lookahead child order in a temporary solver, without touching latest/."""
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[3]
ROOT = EXP.parent


def studies():
    for problem, study in [('tho30', 'tho30_solve/line_truth'), ('tho40', 'tho40_line_truth')]:
        for path in sorted((EXP / study / 'results').glob('*.json')):
            rec = json.loads(path.read_text())
            tag = problem + '_' + rec['node'].replace(':', '-').replace(',', '-')
            yield tag, rec


def build(folder, env):
    for pattern in ('*.C', '*.c', '*.h', 'makefile'):
        for path in (ROOT / 'latest').glob(pattern):
            shutil.copyfile(path, folder / path.name)
    path = folder / 'branch.C'
    code = path.read_text()
    a = code.index('u_row_sum[di] += J3_child_dim*', code.index('void select_ind_lookahead('))
    b = code.index('  bool size_chose = false;', a)
    path.write_text(code[:a] + r'''
      printf("qcell %d:%d %.12g %.12g\n", i, j, bound, J3_child_dim*(bound + U->me[di][dj]) + best_u1_sum);
      ''' + code[a:b] + r'''
  std::vector<double> rs, cs;
  la_size_scores(la_cells, qpbp->inc - DELTA_BRANCH - bound, m, rs, cs);
  for (int i=0; i<m; ++i) printf("qsize %d %.12g %.12g\n", i, rs[i], cs[i]);
  exit(0);
''' + code[b:])
    subprocess.run(['make', '-s', '-j2', 'DNN=0'], env=env, cwd=folder, check=True)


def replay(tag, rec, folder, env):
    # The archived Strategy breakdown selects qpb150, with 25 or 12 lookahead FW steps.
    n, fw, dat = (30, 25, 'tho30') if tag.startswith('tho30') else (40, 12, 'tho40t')
    recipe = (ROOT / 'infra/phase1/recipes/nug30.par').read_text()
    qpb = recipe[recipe.index('[qpb qpb150]'):recipe.index('[qpb qpb100]')]
    # Rules 10 and 11 use the same score once the lines are chosen.
    (folder / 'probe.par').write_text("[settings]\nbranch.la_exp = 32\n" + qpb + f"""[branch la]
rule = 10
lookahead_fw = {fw}
candidates = all
[block all]
branch = la
bounds = qpb150
""")
    cmd = [folder / 'bnbdrv', '-p', folder / 'probe.par', '-F', rec['node'],
           '-d', str(rec['node'].count(':')), '-u', str(rec['ub']), ROOT / f'qaplib/{dat}.dat']
    result = subprocess.check_output(cmd, cwd=ROOT / 'latest', env=env, text=True)
    dump = (EXP / 'line_signals/dumps' / (tag + '.err')).read_text().splitlines()
    ref = dump[0].split()
    rows, cols = (s.split()[1:] for s in dump[1:3])
    values, size = {}, {}
    for line in result.splitlines():
        if line.startswith('qcell '):
            _, cell, bound, score = line.split()
            if abs(float(bound) - float(ref[ref.index('bound') + 1])) > .001:
                raise ValueError((tag, 'wrong parent QPB', bound, ref))
            values[cell] = float(score)
        elif line.startswith('qsize '):
            _, i, row, col = line.split()
            size['row' + rows[int(i)]] = row
            size['col' + cols[int(i)]] = col
    assert len(values) == (n - rec['node'].count(':'))**2
    for name, line in rec['lines'].items():
        yield ' '.join([tag, name, size[name], *sorted(line['children'], key=lambda k: (values[k], k))])


if __name__ == '__main__':
    env = {k: v for k, v in os.environ.items() if not k.startswith(('DNN_', 'QAP_'))}
    with TemporaryDirectory() as d:
        build(Path(d), env)
        for tag, rec in studies():
            for line in replay(tag, rec, Path(d), env):
                print(line)
