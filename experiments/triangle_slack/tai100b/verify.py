"""Check the combinatorial and algebraic parts independently of Cognac."""
from itertools import combinations, permutations
import random
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bound import region_prices, transform
from structure import below, crossing


def main():
    rng = random.Random(100)
    checked = cases = 0
    for n in range(4, 9):
        for trial in range(5):
            k = rng.randrange(2, n-1)
            group = set(rng.sample(range(n), k))
            p = rng.sample(range(n), n)
            d = np.asarray([[rng.randint(1, 20) for j in range(n)] for i in range(n)])
            d = np.triu(d, 1) + np.triu(d, 1).T
            b = np.asarray([[rng.randrange(6) for j in range(n)] for i in range(n)])
            np.fill_diagonal(b, 0)
            f = (b+b.T).tolist()
            all_sets = sorted((crossing(f, set(s)), s) for s in combinations(range(n), k))
            cap = rng.choice(all_sets)[0]
            assert below(f, k, cap) == [t for t in all_sets if t[0] <= cap]
            x, mu, without = region_prices(f, group, p)
            assert mu == all_sets[0][0]
            assert without == min(v for v,s in all_sets if x not in s)
            assert without == max(min(v for v,s in all_sets if j not in s) for j in range(n))
            w = min(d[i,j] for i in group for j in range(n) if j not in group)
            a, c = transform(d, group, x, mu, without, w)
            # Score on the original directed flow, avoiding the reduction in below().
            q = np.array(list(permutations(range(n))))
            qb = b[q[:,:,None], q[:,None,:]]
            scores = (qb*d).sum(axis=(1,2))
            shifted = (qb*a).sum(axis=(1,2)) + c[np.arange(n),q].sum(axis=1)
            assert np.all(shifted <= scores) and np.any(shifted == scores)
            checked += len(q)
            cases += 1
    print(f"{cases} cut and price checks, {checked:,} pointwise objective checks passed")


if __name__ == "__main__":
    main()
