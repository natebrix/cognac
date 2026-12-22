"""Launch and audit the matched tai80b NBEST survey. No solve runs on the laptop."""
import argparse
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import panel_cost
import panel_qpb
import panel_warm
import rows
from rows import check

PHASE = rows.ROOT / 'infra/phase1'
RUN, SEED = 'tai80b-nbest', 20261221
FOLDER = PHASE / 'runs' / RUN
SPEC = PHASE / 'specs' / (RUN + '.spec')


def parents():
    """One independent draw per original branching row in the high gap band."""
    archive = json.loads((PHASE/'runs/tai80b-depth2/sample.json').read_text())
    eligible = [p for p in archive['parents'] if p['gap'] >= 1e7 and not p['known']
                and p['generated'] == 79 and p['key'] not in rows.PARENTS]
    def rank(p):
        return sha256(('tai80b-nbest:' + p['key']).encode()).digest()
    chosen = [min((p for p in eligible if p['line'] == r), key=rank) for r in ('r9', 'r11', 'r75')]
    check([p['key'] for p in chosen] == ['6:44', '6:37', '6:56'], 'Parent draw changed')
    return chosen


def shortlist(record, original):
    key, stock = original['key'], original['line']
    expected = {f'{s}{i}' for s, fixed in [('r', 6), ('c', int(key[2:]))] for i in range(80) if i != fixed}
    ranking = record['ranking']
    labels = [k for k, _ in ranking]
    check(record['key'] == key and record['line'] == stock and
          abs(rows.CUTOFF - record['bound'] - original['gap']) < .001 and
          re.fullmatch(r'[0-9a-f]{16}\.dnn', record['warm']) and
          re.fullmatch(r'[0-9a-f]{64}', record['state_sha256']), f'{key} source changed')
    check(len(labels) == len(expected) and set(labels) == expected
          and all(math.isfinite(x) and x >= 0 for _, x in ranking)
          and ranking == sorted(ranking, key=lambda item: (-item[1], item[0][0] == 'c', int(item[0][1:]))),
          f'{key} bad marginal ranking')
    # The saved cut-phase marginals can differ from those that produced the
    # original choice. Protect that choice and the strongest line of each side.
    top = [next(x for x in labels if x.startswith(side)) for side in 'rc']
    return list(dict.fromkeys([stock, *top, *labels]))[:8]


def design(records):
    selected = parents()
    check(set(records) == {p['key'] for p in selected}, 'Unexpected parents')
    lists = {p['key']: shortlist(records[p['key']], p) for p in selected}
    plan = panel_qpb.cached(lists)
    for key, labels in lists.items():
        p = plan[key]
        stock = labels[0]
        order = sorted(labels, key=lambda line: -p['scores'][line])
        # Charge every distinct QPB cell of the eight lines once, even the
        # baseline pair. A conservative surcharge given the missing losing line.
        extra = math.fsum(p['cpu'].values()) / 3600
        check(0 <= extra <= panel_cost.BUDGET - panel_cost.TWO_LINES, 'Unaffordable QPB panel')
        p.update(lines=[stock] + [x for x in order if x != stock][:2], wide=order[0],
                 extra=extra, bound=records[key]['bound'])
    return plan


def sample_spec(plan):
    cols = ','.join(k[2:] for k in plan)
    groups = ','.join('.'.join(p['lines']) for p in plan.values())
    return f'rows:6:{cols}:{groups}:2'


def describe(plan):
    for key, p in plan.items():
        stock, a, b = p['lines']
        print(f"{key}  stock {stock}  rivals {a} {b}  wide QPB {p['wide']}  QPB charge {3600*p['extra']:.2f} s")


def launch(dry):
    check(not FOLDER.is_symlink() and not (FOLDER/'launches.tsv').exists(),
          f'Existing launch for {RUN}. Collect it instead.')
    region = 'eu-north-1'
    account = subprocess.check_output(['aws', '--region', region, 'sts', 'get-caller-identity',
                                      '--query', 'Account', '--output', 'text'], text=True).strip()
    check(re.fullmatch('[0-9]{12}', account), 'Missing AWS account')
    backend = f'aws:qap-coord-{account}-{region}?region={region}'
    print('Reading three saved parent states from tai80b-frontier.', flush=True)
    records = panel_warm.rankings(backend, [p['key'] for p in parents()])
    plan = design(records)
    describe(plan)
    sample = sample_spec(plan)
    print('Private survey, up to 711 depth-two decisions and 1,422 follow-ups.', flush=True)
    command = [PHASE/'start.sh', '--spec', SPEC]
    if dry:
        command.extend(['--dry-run', '--yes'])
    else:
        # start.sh includes the draw in its normal run-record commit.
        FOLDER.mkdir(exist_ok=True)
        dest = FOLDER/'panel.json'
        data = json.dumps(dict(records=records, sample=sample,
                               qpb_sha256=sha256(panel_qpb.ARCHIVE.read_bytes()).hexdigest()),
                          allow_nan=False, indent=1) + '\n'
        check(not dest.is_symlink(), 'Unexpected panel symlink')
        if dest.exists():
            check(dest.read_text() == data, f'The saved {dest} differs from this draw')
        else:
            with dest.open('x') as f:
                f.write(data)
    subprocess.run(command, cwd=rows.ROOT, env=dict(os.environ, QAP_NBEST_SAMPLE=sample), check=True)
    if not dry and (FOLDER/'launches.tsv').exists():
        print('For the paired report when complete, run')
        print(f'python3 -B {HERE.relative_to(rows.ROOT)}/panel.py --collect --push')


def frame_for(plan):
    return {f'{key},{i}:{j}' for key, p in plan.items()
            for i in range(80) if i != 6 for j in range(80) if j != int(key[2:])
            if f'r{i}' in p['lines'] or f'c{j}' in p['lines']}


def verify(panel, sample):
    check(panel['qpb_sha256'] == sha256(panel_qpb.ARCHIVE.read_bytes()).hexdigest(),
          'QPB timing archive differs from the launch')
    records = panel['records']
    plan = design(records)
    check(sample_spec(plan) == panel['sample'], 'Changed preflight decision')
    frame = frame_for(plan)
    m = sample['meta']
    check((m['src'], m['by'], m['level'], m['parents'], m['seed'], m['follow'], m['count']) ==
          (panel_warm.SOURCE, 'rows', 2, list(plan), SEED, 2, len(frame))
          and m['lines'] == {k: p['lines'] for k, p in plan.items()}, 'Wrong survey design')
    check(len(sample['parents']) == len(plan) and {p['key'] for p in sample['parents']} == plan.keys(),
          'Unexpected parent records')
    for p in sample['parents']:
        expected = records[p['key']]
        check(all(p[k] == expected[k] for k in ('warm', 'line', 'state_sha256', 'bound')),
              f"Parent changed during launch at {p['key']}")
    check(len(sample['nodes']) == len(frame) and {n['key'] for n in sample['nodes']} == frame
          and all(n['depth'] == 2 and n['w'] == n['pi'] == 1 for n in sample['nodes']),
          'Incorrect or duplicate depth-two assignments')
    # Independently check each retained marginal score against shipped samples.
    for key, p in plan.items():
        scores = dict(records[key]['ranking'])
        for line in p['lines']:
            axis = int(line[0] == 'c')
            values = [n['xbar'] for n in sample['nodes'] if n['key'].startswith(key + ',')
                      and n['key'].split(',')[1].split(':')[axis] == line[1:]]
            check(len(values) == 79 and math.isclose(sum(x*x for x in values), scores[line], abs_tol=1e-13),
                  f'{key} {line} marginals disagree with preflight')
    return plan, frame


def report(folder, run):
    panel = json.loads((run/'panel.json').read_text())
    sample = json.loads((run/'sample.json').read_text())
    plan, frame = verify(panel, sample)
    manifest = json.loads((folder/'manifest.json').read_text())
    first = {}
    roots, draws, counts = rows.traces(folder, manifest, frame, run=RUN, seed=SEED, first_solves=first)
    print(f"{RUN}  ledger {manifest['status']}  depth two {len(roots)}/{len(frame)}, "
          f"depth three {sum(map(len, draws.values()))}. Warm starts {counts['warm']}, "
          f"without-pool retries {counts['without_pool']}, cold retries {counts['cold_retry']}.")
    if (manifest['status'] != 'finished' or manifest['units_not_merged'] or roots.keys() != frame or
            any(len(draws[k]) != min(2, v.kids) for k, v in roots.items())):
        print('Incomplete sample. Estimates withheld.')
        return False
    describe(plan)
    actual = sum(x.hours for x in roots.values()) + sum(x.hours for group in draws.values() for x in group)
    print(f'Measured survey CPU {actual:.2f} h. This includes the unused alternatives.')
    panel_cost.report(plan, roots, draws, first)
    return True


def collect(download, push):
    sys.path.insert(0, str(PHASE))
    import finish
    export = finish.EXPORTS / RUN
    check(not FOLDER.is_symlink(), 'Unexpected run symlink')
    if download:
        subprocess.run([PHASE/'collect.sh', RUN], cwd=rows.ROOT, check=True,
                       env=dict(os.environ, QAP_EXPORT_DIR=str(finish.EXPORTS)))
    with redirect_stdout(StringIO()) as text:
        complete = report(export, FOLDER)
    print(text.getvalue(), end='', flush=True)
    if push:
        check(complete, 'Partial results only. Nothing pushed.')
        names = ('manifest.json', 'nodes.txt.gz', 'dnn.txt.gz')
        for name in names:
            check(not (FOLDER/name).is_symlink(), f'Unexpected symlink at {name}')
            shutil.copyfile(export/name, FOLDER/name)
        finish.publish(FOLDER, {FOLDER/'nbest.txt': text.getvalue()},
                       sample_files=('panel.json', 'sample.json', *names))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--launch', action='store_true', help='read the source and call start.sh with confirmation')
    mode.add_argument('--dry-run', action='store_true', help='preflight plus start.sh dry run')
    mode.add_argument('--collect', action='store_true')
    mode.add_argument('--collected', action='store_true', help='use the previous local export')
    mode.add_argument('--report', type=Path, help='offline replay of published records')
    parser.add_argument('--push', action='store_true', help='publish a complete and verified collect')
    args = parser.parse_args()
    if args.push and not (args.collect or args.collected):
        parser.error('--push needs --collect or --collected')
    if args.launch or args.dry_run:
        launch(args.dry_run)
    elif args.report:
        check(report(args.report, args.report), 'Incomplete sample')
    else:
        collect(args.collect, args.push)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f'{RUN} failed: {exc}')
