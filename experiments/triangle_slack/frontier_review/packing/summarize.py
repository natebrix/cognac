"""Validate the search signatures and display median initialization CPU."""
import csv
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import INPUTS

paths = ['baseline', 'compact', 'stream']
source = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name('timings.csv')
with source.open() as f:
    rows = list(csv.DictReader(f))
if len(rows) != 27:
    raise ValueError('incomplete measurements')
print('input           path      CPU s   vs baseline   new MiB  process MiB')
for case in INPUTS:
    records = [r for r in rows if r['case'] == case]
    signature = {tuple(r[k] for k in ('gl_loss','direct','c0','cmid','clast')) for r in records}
    if len(signature) != 1:
        raise ValueError((case, 'search difference'))
    if case != 'synthetic' and records[0]['direct'] != 'limit/0/100000/0':
        raise ValueError((case, 'different from production search'))
    for path in paths:
        trials = [r for r in records if r['path'] == path]
        if sorted(r['rep'] for r in trials) != ['1','2','3']:
            raise ValueError((case,path))
        cpu = median(float(r['init_cpu_s']) for r in trials)
        peak, = {int(r['peak_new_bytes']) / 2**20 for r in trials}
        rss = max(int(r['process_kib']) / 1024 for r in trials)
        if path == 'baseline':
            base = cpu
        print(f'{case:14} {path:9} {cpu:.4f} {cpu/base-1:12.1%} {peak:9.2f} {rss:12.2f}')
