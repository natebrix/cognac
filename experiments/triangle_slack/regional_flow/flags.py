"""Check the reported Mac diagnostics and the scope for two membership flags."""
from decimal import Decimal as D
import json
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tai100b"))
from structure import below, load

OTHER = (7, 42, 59, 63, 79)
LOW, HIGH = 185318, 199859


def observations():
    _, *blocks = (HERE/"full.txt").read_text().strip().split("\n\n")
    cases = [("root", "full", "wide/root"), ("6:0", "full", "wide/path"), ("6:49", "peak", "6-49")]
    assert len(blocks) == len(cases)
    for block, (name, archive, stem) in zip(blocks, cases):
        with ZipFile(HERE.parent / "tai80b" / f"{archive}.zip") as z:
            record = json.loads(z.read(stem + ".json"))
        header, _, _, *lines = block.splitlines()
        steps = record["dnn"].split("iters ")[-1].split()[0]
        assert header.split()[2:4] == [name, steps]
        assert header.split()[-1] == record["warm_sha256"][:12]
        assert record["node"].split()[2] == ("-" if name == "root" else name)
        rows = {}
        for line in lines:
            form, *data = line.rsplit(None, 4)
            f, p, rhs, slack = map(D, data)
            # Rounding to 6 places in p, 2 places on each cost.
            assert 0 <= p <= 1 and abs(rhs - (HIGH - (HIGH-LOW)*p)) <= D(".013")
            assert abs(f - rhs - slack) <= D(".011")
            rows[form] = (p, slack)
        assert list(rows) == ["crossing", "internal", "CP diagonal", "centered"]
        yield name, rows


def main():
    if not __debug__:
        raise SystemExit("Verification requires assertions. Run without -O.")
    _, flow, _, _ = load(80)
    # Exact integer enumeration through a cap. Each feasible flag pattern
    # must have a witness below the cap, hence its minimum is exact.
    small = below(flow, 6, 210000)
    for name, rows in observations():
        fixed = None if name == "root" else int(name.split(":")[1])
        allowed = [(f, t) for f, t in small if fixed not in t]
        bits = (0,) if fixed == 49 else (0, 1)
        print(name)
        for i in bits:
            f, t = min((f, t) for f, t in allowed if (49 in t) == i)
            assert f == (LOW if i else HIGH)
            print(f"  z49={i}  min {f}  facilities {t}")
        print("  other    F00     F01     F10     F11    (first bit is 49)")
        tables = {}
        for a in OTHER:
            tables[a] = [min(f for f, t in allowed if (49 in t)==i and (a in t)==j)
                         for i in bits for j in (0, 1)]
            print(f"  {a:5}", *(f"{v:7}" for v in tables[a]))
        print("  form           slack    max extra RHS    balance")
        for form, (p, slack) in rows.items():
            assert fixed != 49 or p == 0
            # For any consistent joint distribution of the two bits, each
            # conditional cost is at most the larger of its two minima.
            extra = max((1-p)*(max(t[:2])-HIGH) + p*(max(t[2:], default=LOW)-LOW)
                        for t in tables.values())
            print(f"  {form:12} {slack:8.2f} {extra:15.2f} {slack-extra:10.2f}")


if __name__ == "__main__":
    main()
