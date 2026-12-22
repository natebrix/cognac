"""Read final marginals from one pending sibling per tai80b parent, without fetching the matrix.

The archived depth-two draw locates the source units. This read-only preflight
is followed by start.sh's idle-fleet check and the coordinator's verification
of the entire source partition, shared warm line and settings.
"""
from base64 import b64decode
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import struct
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from coord.backend import LocalBackend, open_backend
from coord.common import State, run_key, unit_key
from coord.sample import node_key
from coord.warm import warm_key

SOURCE = 'tai80b-frontier'
PHASE = ROOT / 'infra/phase1'
UB = 818415044


def _range(b, key, start, size):
    """Return only the requested bytes and the full object length."""
    if isinstance(b, LocalBackend):
        path = Path(b._path(key))
        with path.open('rb') as f:
            f.seek(start)
            return f.read(size), path.stat().st_size
    end = start + size - 1
    obj = b.s3.get_object(Bucket=b.bucket, Key=b._key(key), Range=f'bytes={start}-{end}')
    body = obj['Body']
    try:
        span, _, total = obj.get('ContentRange', '').partition('/')
        if span != f'bytes {start}-{end}' or not total.isdigit() or obj['ContentLength'] != size:
            raise SystemExit(f'{key}: unexpected byte range')
        return body.read(), int(total)
    finally:
        body.close()


def _ranking(b, key, parent, n=80):
    """The solver packs the upper triangles of Z and Y into one base64 payload."""
    m = n - 1
    dim = 1 + m*m
    head, size = _range(b, key, 0, 96)
    match = re.match(rb'dnn32:(\d+):([^:]+):1:', head)
    # Two packed float matrices, then a newline after the encoded payload.
    matrix = 4 * dim * (dim+1) // 2
    if (not match or int(match[1]) != m or not 0 < float(match[2]) < math.inf
            or size != match.end() + 4*((2*matrix + 2)//3) + 1):
        raise SystemExit(f'{parent}: expected the full dnn32 token including Y')
    # Skip Y[0,0]. Align the read to complete three-byte base64 groups.
    block, skip = divmod(matrix + 4, 3)
    length = 4*((skip + 4*m*m + 2)//3)
    raw, total = _range(b, key, match.end() + block*4, length)
    if size != total or len(raw) != length:
        raise SystemExit(f'{parent}: truncated warm state')
    x = struct.unpack_from(f'<{m*m}f', b64decode(raw, validate=True), skip)
    if not all(map(math.isfinite, x)):
        raise SystemExit(f'{parent}: nonfinite marginal')
    a, c = map(int, parent.split(':'))
    scores = []
    for i in range(n):
        if i != a:
            r = (i - (i > a))*m
            scores.append((f'r{i}', sum(v*v for v in x[r:r+m])))
    for j in range(n):
        if j != c:
            scores.append((f'c{j}', sum(v*v for v in x[j-(j > c)::m])))
    return sorted(scores, key=lambda pair: -pair[1])  # stable ties, rows then columns


def rankings(backend, parents):
    """Return per-parent source metadata and all free lines in descending xbar order."""
    b = open_backend(backend) if isinstance(backend, str) else backend
    src = b.get_run(SOURCE)
    if (not src or src['status'] not in ('running', 'paused', 'stopped') or not src['config'].get('trace')
            or src['config'].get('sample') or src.get('guide') or src['solver'].get('flags')
            or src['solver'].get('ub') != UB or src['incumbent']['obj'] != UB
            or b.get_bytes(run_key(SOURCE, 'instance.dat')) != (ROOT/'qaplib/tai80b.dat').read_bytes()
            or b.get_bytes(run_key(SOURCE, 'params.par')) != (PHASE/'recipes/tai80b_frontier.par').read_bytes()):
        raise SystemExit(f'Expected the unchanged traced {SOURCE} run')
    draw = json.loads((PHASE/'runs/tai80b-depth2/sample.json').read_text())
    available = {p['key']: p for p in draw['parents'] if not p['known'] and p['generated'] == 79}
    result = {}
    for parent in parents:
        if parent not in available or parent in result or draw['meta']['src'] != SOURCE:
            raise SystemExit(f'{parent}: expected a distinct parent with all 79 siblings pending')
        pick = next(x for x in draw['nodes'] if x['key'].split(',')[0] == parent)
        uid = pick['uid']
        u = b.get_unit(SOURCE, uid)
        if not u or u['status'] == 'merged' or u['in_key'] != unit_key(SOURCE, uid, 'in.state'):
            raise SystemExit(f'{parent}: missing or changed source unit {uid}')
        with TemporaryDirectory() as tmp:
            path = str(Path(tmp) / 'in.state')
            if not b.get_file(u['in_key'], path):
                raise SystemExit(f'{parent}: missing input for {uid}')
            st = State(path)
            matches = [(t, w) for t, w in st.nodes if node_key(t, st.n) == pick['key']]
            if st.n != 80 or st.obj != UB or len(matches) != 1:
                raise SystemExit(f'{parent}: wrong input for {uid}')
            text, warm = matches[0]
            bound = float(text.split()[2])
            p = ['-1'] * st.n
            p[6] = parent.split(':')[1]
            if (not warm or not warm.ref or warm.text.split(' ', 81)[:81] != ['79', *p]
                    or not math.isfinite(bound) or bound >= UB):
                raise SystemExit(f'{parent}: invalid parent state in {uid}')
            name = Path(warm.ref).name
            if not re.fullmatch(r'[0-9a-f]{16}\.dnn', name) or name not in u['warm']:
                raise SystemExit(f'{parent}: inconsistent warm reference')
            result[parent] = dict(key=parent, uid=uid, line=available[parent]['line'], bound=bound,
                                  warm=name, state_sha256=sha256(warm.line(tmp).encode()).hexdigest(),
                                  ranking=_ranking(b, warm_key(SOURCE, name), parent))
    return result
