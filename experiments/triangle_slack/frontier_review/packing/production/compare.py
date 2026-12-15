"""Time one RC initialization per process and compare the search signatures."""
import csv
import hashlib
from pathlib import Path
import shutil
from statistics import median
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from run import INPUTS, ROOT, build

BASE = '66d9750a098eca1a64e2076be821d38fc034e82a'
ARMS = ('original', 'dense', 'stream')


def measure(work, folder):
    original = build(work, BASE)
    # Use the same allocation counter and synthetic case as the historical
    # benchmark, but include the current RC header for both checkout builds.
    shutil.copy(original.parent/'frontier_bench.inc', work)
    programs = {'original': original}
    for name in ('dense', 'stream'):
        flags = ['-DFRONTIER'] if name == 'stream' else []
        programs[name] = work/name
        subprocess.run(['g++', '-std=gnu++17', '-O3', '-march=native', '-ffp-contract=off',
                        *flags, '-I', work, '-I', ROOT/'latest', HERE.parent/'bench.C',
                        ROOT/'latest/rcbound.C', '-o', programs[name]], check=True)
    with (HERE/'../../../joint/fresh/meta.csv').open() as f:
        hashes = {r['key']: r['certificate_sha256'] for r in csv.DictReader(f)}
    print('case,rep,path,init_cpu_s,peak_new_bytes,process_kib,signature_sha256')
    for case, row in INPUTS.items():
        path = 'synthetic'
        if case != 'synthetic':
            path = folder/(case+'.bin')
            with path.open('rb') as f:
                if hashlib.file_digest(f, 'sha256').hexdigest() != hashes[case]:
                    raise ValueError(path)
        reference = None
        for rep in range(3):
            for name in ARMS[rep:] + ARMS[:rep]:
                out = subprocess.check_output([programs[name], path, str(row), name], text=True)
                cpu, heap, rss, signature = out.strip().split(',', 3)
                if reference is not None and signature != reference:
                    raise ValueError((case, name, reference, signature))
                reference = signature
                digest = hashlib.sha256(signature.encode()).hexdigest()
                print(case, rep+1, name, cpu, heap, rss, digest, sep=',', flush=True)


def report(source):
    with source.open() as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 27:
        raise ValueError('incomplete measurements')
    print('input           path      CPU s   new MiB')
    for case in INPUTS:
        group = [r for r in rows if r['case'] == case]
        if len({r['signature_sha256'] for r in group}) != 1:
            raise ValueError((case, 'search difference'))
        for name in ARMS:
            trials = [r for r in group if r['path'] == name]
            if sorted(r['rep'] for r in trials) != ['1', '2', '3']:
                raise ValueError((case, name))
            cpu = median(float(r['init_cpu_s']) for r in trials)
            peak, = {int(r['peak_new_bytes']) / 2**20 for r in trials}
            print(f'{case:14} {name:9} {cpu:.4f} {peak:9.2f}')


if __name__ == '__main__':
    if len(sys.argv) == 1:
        report(HERE/'timings.csv')
    elif len(sys.argv) == 2:
        with tempfile.TemporaryDirectory() as d:
            measure(Path(d), Path(sys.argv[1]))
    elif len(sys.argv) == 3 and sys.argv[1] == '--report':
        report(Path(sys.argv[2]))
    else:
        sys.exit('usage: compare.py [FRESH | --report timings.csv]')
