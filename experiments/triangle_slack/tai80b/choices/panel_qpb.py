"""Replay tai80b Rule 9 lines at 6:j with the same FW states as the earlier study.

Run without arguments to check the packaged archive. --build replaces it
and records new CPU times. Use a separate checkout for timing comparisons.
"""
import argparse
import gzip
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import replay as lab

ARCHIVE = HERE/'panel_qpb.json.gz'
FULL = {f'6:{j}': [f'r{i}' for i in range(80) if i != 6]
                  + [f'c{k}' for k in range(80) if k != j] for j in (44, 37, 56)}


def _instrument(folder, panels):
    """Specialize the original replay and time each distinct requested fix once."""
    lab.instrument(folder)
    table = ['rows[80][6]=1;']
    parents = []
    for key, lines in panels.items():
        if not re.fullmatch(r'6:(0|[1-9][0-9]?)', key) or not lines or len(set(lines)) != len(lines):
            raise ValueError(f'Expected parent 6:j and distinct lines, got {key} {lines}')
        j = int(key[2:])
        if j not in lab.PARENTS:
            raise ValueError(f'Missing archived parent {key}')
        parents.append(f'col_in_assign == {j}')
        table.append(f"lb[{j}]={818415043.05 - lab.PARENTS[j]['gap']:.6f};")
        for line in lines:
            if not re.fullmatch(r'[rc][1-7]?[0-9]', line) or line in ('r6', f'c{j}'):
                raise ValueError(f'Invalid or fixed line {line} at {key}')
            side = 'rows' if line[0] == 'r' else 'cols'
            table.append(f'{side}[{j}][{int(line[1:])}]=1;')

    file = folder/'branch.C'
    src = file.read_text()
    a = src.index('    init=true;', src.index('static bool rows[81]')) + len('    init=true;')
    b = src.index('  }\n  const int parent =', a)
    src = src[:a] + '\n' + '\n'.join(table) + '\n' + src[b:]
    a = src.index('      assign.fix(i,j);', a)
    b = src.index('      printf("cell ', a)
    c = src.index('      if (size_score)', b)
    d = src.index('      assign.unfix(i,j);', c) + len('      assign.unfix(i,j);')
    src = ('#include <ctime>\n' + src[:a] + '      const auto tick = std::clock();\n'
           + src[a:b] + src[c:d] + r"""
      printf("timed %d %d %d %.8f %.8f %.9f\n", parent, i, j, bound, bound + U->me[di][dj],
             double(std::clock() - tick) / CLOCKS_PER_SEC);
""" + src[d:])
    # Only the root generates children. Retain the FW starting point for
    # every selected depth-one assignment, in the ordinary traversal order.
    a = src.index('child[kids] = assign;', src.index('void branch(QAP'))
    file.write_text(src[:a] + 'if (!(' + ' || '.join(parents) + ')) continue;\n          ' + src[a:])


def _parse(output, panels):
    result = {key: dict(scores={}, cells={}) for key in panels}
    for record in output.splitlines():
        f = record.split()
        if not f or f[0] not in ('timed', 'line') or f[1] == '80':
            continue
        info = result['6:' + f[1]]
        if f[0] == 'line':
            _, _, line, score = f
            if line in info['scores'] or not math.isfinite(float(score)):
                raise ValueError(f'Bad QPB line {record}')
            info['scores'][line] = float(score)
        else:
            _, _, i, j, bound, qpb, cpu = f
            key = i + ':' + j
            if (key in info['cells'] or not all(math.isfinite(float(x)) for x in (bound, qpb, cpu))
                    or float(cpu) < 0 or info.setdefault('bound', float(bound)) != float(bound)):
                raise ValueError(f'Bad QPB cell {record}')
            info['cells'][key] = dict(qpb=float(qpb), cpu=float(cpu))

    for key, lines in panels.items():
        info = result[key]
        if set(lines) != info['scores'].keys():
            raise ValueError(f'Incomplete QPB scores at {key}')
        expected = _subset(info, key, lines)
        if expected['cells'].keys() != info['cells'].keys():
            raise ValueError(f'Unexpected QPB samples at {key}')
        result[key] = expected
    return result


def _subset(info, key, lines):
    hit, cost = {}, {}
    j = int(key[2:])
    for line in lines:
        if line in cost or line not in info['scores']:
            raise ValueError(f'Unknown or duplicate QPB line {line} at {key}')
        keys = ([f'{line[1:]}:{b}' for b in range(80) if b != j] if line[0] == 'r'
                else [f'{a}:{line[1:]}' for a in range(80) if a != 6])
        extra = {k: info['cells'][k] for k in keys if k not in hit}
        cost[line] = math.fsum(cell['cpu'] for cell in extra.values())
        hit.update(extra)
    return dict(bound=info['bound'], scores={line: info['scores'][line] for line in lines},
                cells=hit, cpu=cost)


def cached(panels):
    """Return replay(panels) from the published full scans, with panel-specific CPU charges."""
    with gzip.open(ARCHIVE, 'rt') as f:
        data = json.load(f)
    return {key: _subset(data[key], key, lines) for key, lines in panels.items()}


def replay(panels):
    """Map {'6:20': ['r75','c49', ...]} to timed Rule 9 scores for each parent.

    Each parent has bound (QPB), scores by line, cells indexed by i:j
    with qpb and cpu, and cpu by line. Intersections count once, on the
    first supplied line. Times exclude shared setup and the replay prefix.
    """
    if not panels:
        raise ValueError('No QPB panels requested')
    with TemporaryDirectory(prefix='tai80b-qpb-') as temp:
        folder = Path(temp)
        _instrument(folder, panels)
        env = {k: v for k, v in os.environ.items() if not k.startswith(('QAP_', 'DNN_'))}
        subprocess.run(['make', '-s', '-j2', 'DNN=0'], cwd=folder, env=env, check=True)
        output = subprocess.check_output([folder/'bnbdrv', '-p', 'look.par', '-d', '1',
                                          '-u', '818415044', lab.root.ROOT/'qaplib/tai80b.dat'],
                                         cwd=folder, env=env, text=True)
    return _parse(output, panels)


def verify(data):
    """Check all available overlaps with the earlier, narrow QPB replay."""
    if data.keys() != FULL.keys():
        raise ValueError('Missing or extra parents')
    for key, lines in FULL.items():
        info = data[key]
        if (info['scores'].keys() != set(lines) or len(info['cells']) != 79**2
                or not math.isfinite(info['bound'])
                or not all(math.isfinite(x) for x in info['scores'].values())
                or not all(math.isfinite(x['qpb']) and 0 <= x['cpu'] < math.inf for x in info['cells'].values())):
            raise ValueError(f'Incomplete scan at {key}')
        total = math.fsum(x['cpu'] for x in info['cells'].values())
        if not math.isclose(total, math.fsum(_subset(info, key, lines)['cpu'].values())):
            raise ValueError(f'Incorrect CPU charges at {key}')
        print(f'{key}  {len(lines)} lines, {len(info["cells"])} distinct cells, {total:.2f} CPU s')

    cells = count = 0
    with gzip.open(HERE/'scores.gz', 'rt') as archive:
        for record in archive:
            kind, parent, *f = record.split()
            info = data.get('6:' + parent)
            if not info:
                continue
            if kind == 'line':
                if abs(info['scores'][f[0]] - float(f[1])) >= 1:
                    raise ValueError(f'Changed QPB line {record}')
                count += 1
            elif kind == 'cell':
                cell = info['cells'][':'.join(f[:2])]
                if abs(cell['qpb'] - float(f[3])) >= .001 or abs(info['bound'] - float(f[2])) >= .001:
                    raise ValueError(f'Changed QPB bound {record}')
                cells += 1
    if (cells, count) != (473, 6):
        raise ValueError('Unexpected overlap with scores.gz')
    print(f'Matched all {cells} archived cells and {count} line scores.')


def save(data):
    verify(data)
    payload = {k: dict(bound=v['bound'], cells=v['cells'], scores=v['scores']) for k, v in data.items()}
    raw = json.dumps(payload, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    ARCHIVE.write_bytes(gzip.compress(raw, mtime=0))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', action='store_true', help='Regenerate all scores and retime on this host')
    if parser.parse_args().build:
        save(replay(FULL))
    else:
        verify(cached(FULL))
