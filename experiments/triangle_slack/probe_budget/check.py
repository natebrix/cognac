"""Check budget invariants and scale/translation behavior on short probe sequences."""
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from budget import Carry, check, ratio


def limits(gaps, base, ceiling, cutoff, factor):
    policy = Carry(base)
    result = []
    total = 0
    for i, d in enumerate(gaps, 1):
        a = policy.offer(cutoff, cutoff - factor*d)
        b = ratio(base, ceiling, gaps[0]*factor, d*factor)
        if i == 1:
            check(a == b == base, gaps)
        total += a
        check(0 <= policy.reserve <= base and total + policy.reserve == i*base, gaps)
        check(0 < a <= 2*base and 0 < b <= ceiling, gaps)
        result.append((a, b))
    return result


for g in product((0, 1, 3, 9, 100), repeat=5):
    for base in (1, 200000):
        regular = limits(g, base, 5*base, 1000, 1)
        check(limits(g, base, 5*base, -7, 8) == regular, g)
check(limits([2, 4, 1], 100, 500, 1000, 1) == [(100, 100), (50, 50), (150, 200)], "example")
print("6,250 probe sequences checked under translation and rescaling")
