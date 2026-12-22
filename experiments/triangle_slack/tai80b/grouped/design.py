"""Reconstruct the small-root grouping from the saved solver warm start."""
import base64
from pathlib import Path
import struct
import sys


def clusters(a):
    limit = max(map(max, a)) // 10
    unseen = set(range(len(a)))
    groups = []
    while unseen:
        stack = [min(unseen)]
        block = set()
        while stack:
            i = stack.pop()
            if i in unseen:
                unseen.remove(i)
                block.add(i)
                stack.extend(j for j, d in enumerate(a[i]) if d <= limit)
        groups.append(sorted(block))
    return groups


def diag(token, n):
    head = token.split(b":", 4)
    if head[0] != b'dnn32' or int(head[1]) != n or head[3] != b'1':
        raise ValueError("Expected a 32-bit state with Y")
    dim = n*n + 1
    size = dim*(dim+1)//2
    # Read the diagonal of Y, the second packed upper triangle.
    mem = base64.b64decode(head[4].strip(), validate=True)
    if len(mem) != 8*size:
        raise ValueError("Truncated or incompatible warm state")
    y = {}
    for k in range(1, dim):
        offset = 4*(size + k*dim - k*(k-1)//2)
        y[divmod(k-1, n)] = max(0., struct.unpack_from("<f", mem, offset)[0])
    return y


def draw(n, token, path):
    x = list(map(int, path.read_text().split()))
    groups = clusters([x[1+n*i:1+n*(i+1)] for i in range(n)])
    y = diag(token, n)
    ranked = sorted(range(n), key=lambda j: (-sum(y[i, j]**2 for i in range(n)), j))
    for rank, j in enumerate(ranked[:3], 1):
        order = sorted(range(n), key=lambda i: (y[i, j], i))
        start = 0
        for h, group in enumerate(sorted(groups, key=lambda g: (sum(y[i, j] for i in g), g))):
            control = sorted(order[start:start+len(group)])
            start += len(group)
            for label, ids in [('geo', group), ('mass', control)]:
                print(f'{rank}-{h}-{label}', j, 60, 0, *ids)


if __name__ == '__main__':
    n = int(sys.argv[1])
    draw(n, next(Path(f'n{n}/warm').glob('*.dnn')).read_bytes(), Path(f'qaplib/tai{n}b.dat'))
