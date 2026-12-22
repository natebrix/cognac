"""Compare matched initialization paths, then check a few searches outside timing."""
import csv
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BASE = 'ed22e872f5574b3179f192a189c8981c7285f3f6'
TEST = '40133b4d0f933fc4f08a71b7a09f6787cba2d358'
INPUTS = {'a33-1-33-10': 5, 'b39-1-39-10': 21, 'synthetic': 0}


def show(version, path):
    return subprocess.check_output(['git', 'show', f'{version}:{path}'], cwd=ROOT)


def build(work, version):
    d = work/version
    d.mkdir()
    for source in ('rcbound.h', 'rcbound.C', 'mat.h'):
        (d/source).write_bytes(show(version, 'latest/'+source))
    bench = show(TEST, 'experiments/triangle_slack/frontier/mem_and_modes_bench.C')
    preamble, marker, _ = bench.partition(b'void measure_size(int m)')
    if not marker:
        raise ValueError('missing benchmark helper')
    (d/'frontier_bench.inc').write_bytes(preamble+b'}\n')
    flags = ['-DFRONTIER'] if version == TEST else []
    subprocess.run(['g++','-std=gnu++17','-O3','-march=native','-ffp-contract=off',
                    *flags,'-I',d,'-I',ROOT/'latest',HERE/'bench.C',d/'rcbound.C',
                    '-o', d/'bench'], check=True)
    return d/'bench'


def main(work, folder):
    with (HERE/'../../joint/fresh/meta.csv').open() as f:
        hashes = {r['key']: r['certificate_sha256'] for r in csv.DictReader(f)}
    base, frontier = build(work, BASE), build(work, TEST)
    arms = [('baseline', base), ('compact', frontier), ('stream', frontier)]
    print('case,rep,path,init_cpu_s,peak_new_bytes,process_kib,gl_loss,direct,c0,cmid,clast')
    for case, row in INPUTS.items():
        path = 'synthetic'
        if case != 'synthetic':
            path = folder/(case+'.bin')
            with path.open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest() != hashes[case]:
                    raise ValueError(path)
        reference = None
        for rep in range(3):
            for arm, exe in arms[rep:] + arms[:rep]:
                out = subprocess.check_output([exe,path,str(row),arm], text=True).strip()
                signature = out.split(',')[3:]
                if reference is not None and signature != reference:
                    raise ValueError((case,arm,reference,signature))
                reference = signature
                print(case,rep+1,arm,out,sep=',',flush=True)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as work:
        main(Path(work), Path(sys.argv[1]))
