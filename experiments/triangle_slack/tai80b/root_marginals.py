"""Read the CP-final marginal scores from the tai80b pilot. No solver invocation."""
import argparse
from base64 import b64decode
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from struct import unpack_from
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent


def marginals(token):
    # latest/state.C ships the fp32 upper triangles of Z and Y, in that order.
    # Only Y[0,1:] enters the rule 9 marginal ranking (latest/bnb.C).
    with token.open("rb") as f:
        head = f.read(96).split(b":", 4)
        if len(head) != 5 or head[0] != b"dnn32" or head[3] != b"1":
            raise ValueError("Expected a 32-bit DNN state containing Y")
        n = int(head[1])
        size = n*n + 1
        offset = 4*(size*(size+1)//2 + 1)
        blocks, skip = divmod(offset, 3)
        f.seek(96 - len(head[4]) + 4*blocks)
        data = b64decode(f.read(4*((skip + 4*n*n + 2)//3)), validate=True)
        x = unpack_from(f"<{n*n}f", data, skip)
    if not all(map(isfinite, x)):
        raise ValueError("Nonfinite marginals")
    return [x[i*n:(i+1)*n] for i in range(n)]


def report(matrix):
    for side, lines in (("r", matrix), ("c", list(zip(*matrix)))):
        sums = [sum(x*x for x in line) for line in lines]
        order = sorted(range(len(lines)), key=lambda i: -sums[i])
        print("Top five", " ".join(f"{side}{i}={sums[i]:.6f}" for i in order[:5]))
        for i in ([6, 10] if side == "r" else [20]):
            line = lines[i]
            top = sorted(range(len(line)), key=lambda j: -line[j])[:4]
            print(f"{side}{i} rank {order.index(i)+1}, sum of squares {sums[i]:.6f}, largest entries",
                  " ".join(f"{j}={line[j]:.5f}" for j in top))


def main(source):
    with ZipFile(HERE / "full.zip") as z:
        root = json.loads(z.read("wide/root.json"))
    folders = [source] if source else (Path.home() / "Downloads").glob("tai80b-full-*")
    for folder in folders:
        for token in (folder / "wide/warm").glob("*.dnn"):
            if token.stat().st_size != root["warm_bytes"]:
                continue
            digest = sha256()
            with token.open("rb") as f:
                for block in iter(lambda: f.read(1024*1024), b""):
                    digest.update(block)
            if digest.hexdigest() == root["warm_sha256"]:
                print("Matched the full pilot root. CP-final rankings at 32-bit precision.")
                report(marginals(token))
                return
    raise SystemExit("No matching warm token. Pass the original tai80b-full-XXXXXX folder.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, nargs="?", help="original tai80b-full-XXXXXX directory")
    main(parser.parse_args().source)
