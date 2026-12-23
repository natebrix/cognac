"""Re-run QPB lookahead in a disposable build. Send no frontier to a solver."""
import gzip
import hashlib
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import replay_lookahead as root

RUN = root.ROOT / 'infra/phase1/runs/tai80b-depth2'
DATA = json.loads((RUN/'sample.json').read_text())
PARENTS = {int(p['key'].split(':')[1]): p for p in DATA['parents']}


def panel():
    # Four per parent-gap band by a fixed hash, independent of second-level outcomes.
    def order(j):
        return hashlib.sha256(f'tai80b-lines:6:{j}'.encode()).digest()
    for band in range(3):
        group = [j for j, p in PARENTS.items() if min(2, int(p['gap']//5e6)) == band]
        yield from sorted(group, key=order)[:4]


def instrument(folder):
    for pattern in ('*.C','*.c','*.h','makefile'):
        for f in (root.ROOT/'latest').glob(pattern):
            shutil.copyfile(f, folder/f.name)
    params = (root.ROOT/'infra/phase1/recipes/tai80b_frontier.par').read_text()
    qpb = params[params.index('[qpb qpb150]'):params.index('[dnn dnn-nogiveup]')]
    qpb = qpb[:qpb.index('[branch r9-la12-c3]')] + qpb[qpb.index('[branch r9-la25-c5]'):]
    (folder/'look.par').write_text(qpb + """
[block root]
when = depth 0
branch = r9-la25-c30
bounds = qpb150

[block rest]
branch = r9-la25-c5
bounds = qpb100
""")
    table = []
    def line(j, rows, cols):
        table.extend(f'rows[{j}][{x}]=1;' for x in rows)
        table.extend(f'cols[{j}][{x}]=1;' for x in cols)
    line(80, root.ROWS, root.COLS)
    for j in panel():
        line(j, [9,11,75], [c for c in root.COLS if c != j][:3])
    for j, p in PARENTS.items():
        table.append(f"lb[{j}]={818415043.05 - p['gap']:.6f};")
    for x in DATA['nodes']:
        a, b = x['key'].split(',')
        i, k = b.split(':')
        table.append(f"need[{a.split(':')[1]}][{i}][{k}]=1;")

    # Use the production functions for the QPB warm point, bounds, grandchildren
    # and line sums. The recorded root gap sets the tiny initial U weights.
    # Log a fixed slate at each panel node, skipping all unrequested cells.
    # Force r6 at the root and discard all depth-two children.
    src = (root.ROOT/'latest/branch.C').read_text()
    start = src.index('void select_ind_lookahead(')
    a = src.index('  row_col_rank_sum(', start)
    c = src.index('      if((row_order[di] >= kr)', a)
    d = src.index('      assign.fix(i,j);', c)
    e = src.index('      if (size_score)', d)
    f = src.index('  bool size_chose = false;', e)
    body = src[:a] + """
  static bool rows[81][80], cols[81][80], need[81][80][80];
  static double lb[81];
  static bool init=false;
  if (!init) {
    init=true;
""" + '\n'.join(table) + """
  }
  const int parent = m==80 ? 80 : assign.p[6];
  if ((m!=79 && m!=80) || parent<0 || !xbar_lines || qpbp->maxier!=25) exit(3);
  if (m==80) {
    if (fabs(bound - 610181274.1633)>0.001) exit(4);
    assign.bound=801982800.05;
  } else if (lb[parent]) assign.bound=lb[parent];
""" + src[a:c] + """
      if (!rows[parent][i] && !cols[parent][j] && !need[parent][i][j]) continue;
""" + src[d:e] + r"""
      printf("cell %d %d %d %.8f %.8f %.8f\n",parent,i,j,bound,bound+U->me[di][dj],
             J3_child_dim*(bound+U->me[di][dj])+best_u1_sum);
""" + src[e:f] + r"""
  for (int t=0; t<80; t++) {
    if (rows[parent][t]) printf("line %d r%d %.8f\n",parent,t,u_row_sum[t-(m==79 && t>6)]);
    if (cols[parent][t]) printf("line %d c%d %.8f\n",parent,t,u_col_sum[t-(m==79 && t>parent)]);
  }
  fflush(stdout);
""" + src[f:]
    hook = '  const BranchLine line{chose_row, row_in_assign};'
    assert body.count(hook) == 1
    body = body.replace(hook, """
  if (!assign.nfix) { chose_row=true; row_in_U=row_in_assign=6; }
  else { kids=loc_in_row=loc_kept=0; return {chose_row, row_in_assign}; }
""" + hook)
    (folder/'branch.C').write_text(body)


def main():
    with TemporaryDirectory() as temp:
        folder = Path(temp)
        instrument(folder)
        env = {k:v for k,v in os.environ.items() if not k.startswith(('QAP_', 'DNN_'))}
        subprocess.run(['make','-s','-j2','DNN=0'],cwd=folder,env=env,check=True)
        log = folder/'scores'
        with log.open('w') as out:
            subprocess.run([folder/'bnbdrv','-p','look.par','-d','1','-u','818415044',
                            root.ROOT/'qaplib/tai80b.dat'],cwd=folder,env=env,stdout=out,check=True)
        rows = [x for x in log.read_bytes().splitlines(True) if x.startswith((b'cell ',b'line '))]
        assert sum(x.startswith(b'line ') for x in rows)==84
        (HERE/'scores.gz').write_bytes(gzip.compress(b''.join(sorted(rows)), mtime=0))


if __name__=='__main__':
    main()
