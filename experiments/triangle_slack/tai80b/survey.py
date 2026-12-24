"""Collect and publish just the checked records for a private survey."""
from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
import shutil
import subprocess
import sys


def collect_report(parser, args, run_id, report, summary):
    if args.folder:
        if args.collect or args.collected or args.push:
            parser.error('An explicit folder is for offline reporting only')
        report(args.folder)
        return
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'infra/phase1'))
    import finish
    run = finish.RUNS / run_id
    export = finish.EXPORTS / run_id
    if run.is_symlink():
        sys.exit('Expected a local run directory')
    if args.collect:
        subprocess.run([finish.HERE / 'collect.sh', run_id], cwd=finish.ROOT, check=True,
                       env=dict(os.environ, QAP_EXPORT_DIR=str(finish.EXPORTS)))
    with redirect_stdout(StringIO()) as text:
        complete = report(export, run/'sample.json')
    print(text.getvalue(), end='', flush=True)
    if args.push:
        if not complete:
            sys.exit('Partial results only. Nothing pushed.')
        files = ('manifest.json', 'nodes.txt.gz', 'dnn.txt.gz')
        for name in files:
            if (run/name).is_symlink():
                sys.exit(f'Unexpected symlink at {run/name}')
            shutil.copyfile(export/name, run/name)
        finish.publish(run, {run/summary: text.getvalue()}, sample_files=('sample.json', *files))
