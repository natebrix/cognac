#!/usr/bin/env python3
"""coord/warm.py, the coordinator's parent-state store: what gc keeps and
deletes, and fetch's cold start for a parent the store has lost.

  python3 tests/warm_test.py
"""
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from coord import warm  # noqa: E402
from coord.backend import open_backend  # noqa: E402


def main():
    tmp = tempfile.mkdtemp(prefix="warmtest-")
    b = open_backend(f"local:{os.path.join(tmp, 'store')}")
    run = "r"
    names = {k: f"{i:016x}.dnn" for i, k in enumerate("abcdefg")}
    now = time.time()
    for k, name in names.items():
        b.put_bytes(warm.warm_key(run, name), b"dnn32:1:1:0:AAAA\n")
        old = now - 3600 if k != "g" else now - 30          # g: written a moment ago
        os.utime(b._path(warm.warm_key(run, name)), (old, old))
    units = [
        {"uid": "u0", "status": "merged", "warm": [names["a"]]},                  # merged: a is free
        {"uid": "u1", "status": "queued", "warm": [names["b"]]},                  # queued: b is kept
        {"uid": "u2", "status": "leased", "warm": [names["c"]], "ckpt_warm": [names["d"]],
         "leased_at": now - 7200},                                               # c, d kept; and since 2 h ago
        {"uid": "u3", "status": "done", "warm": [], "leased_at": now - 600},      # e, f written within its attempt
    ]
    bad = []
    kept, deleted, failed = warm.gc(b, run, units, now=now)
    left = {os.path.basename(k) for k in b.list(f"runs/{run}/warm/")}
    # the leased unit began 2 h ago, so everything written since then is kept
    if left != set(names.values()):
        bad.append(f"with an attempt running since 2 h ago, kept {sorted(left)}")
    units[2]["leased_at"] = now - 60                                              # now only a minute ago
    kept, deleted, failed = warm.gc(b, run, units, now=now)
    left = {os.path.basename(k) for k in b.list(f"runs/{run}/warm/")}
    want = {names[k] for k in "bcdg"}                                             # e, f older than u3's lease less 5 min
    if left != want:
        bad.append(f"kept {sorted(left)}, want {sorted(want)}")
    # fetch: a lost parent is dropped from the state file, the others fetched
    sdir = os.path.join(tmp, "unit")
    os.makedirs(sdir)
    st = os.path.join(sdir, "in.state")
    with open(st, "w") as f:
        f.write(f"warm 3 0 1 2 0 0 - @warm/{names['b']}\nwarm 3 0 1 2 0 0 - @warm/{names['a']}\n")
    missing = warm.fetch(b, run, st, log=lambda *_: None)
    text = open(st).read()
    if missing != [names["a"]] or f"@warm/{names['a']}" in text or f"@warm/{names['b']}" not in text \
            or not os.path.exists(os.path.join(sdir, "warm", names["b"])):
        bad.append(f"fetch: missing {missing}, file {text!r}")
    bad += failed_deletes(tmp)
    print("warm: " + ("all checks passed" if not bad else "FAIL\n  " + "\n  ".join(bad)))
    return 1 if bad else 0


class FailOne:
    """a backend whose delete_many fails one key, as S3's DeleteObjects can inside a successful response"""
    def __init__(self, b, key):
        self.b, self.key = b, key

    def __getattr__(self, name):
        return getattr(self.b, name)

    def delete_many(self, keys):
        keys = list(keys)
        failed = self.b.delete_many([k for k in keys if k != self.key])
        return failed + [(self.key, "AccessDenied: Access Denied")] if self.key in keys else failed


class FakeS3:
    """delete_objects as S3 answers it: HTTP 200, the keys it could not delete under Errors (Quiet: only those)"""
    def __init__(self, deny):
        self.deny, self.calls = deny, []

    def delete_objects(self, Bucket, Delete):
        keys = [o["Key"] for o in Delete["Objects"]]
        self.calls.append(len(keys))
        return {"Errors": [{"Key": k, "Code": "AccessDenied", "Message": "Access Denied"} for k in keys if k in self.deny]}


def failed_deletes(tmp):
    """a delete that fails is counted as not deleted, reported, and left for the next gc (Dec 17); the S3
    backend reads the failures from DeleteObjects' response"""
    bad = []
    b = open_backend(f"local:{os.path.join(tmp, 'store2')}")
    run, old = "r2", time.time() - 3600
    keys = [warm.warm_key(run, f"{i:016x}.dnn") for i in range(3)]
    for k in keys:
        b.put_bytes(k, b"dnn32:1:1:0:AAAA\n")
        os.utime(b._path(k), (old, old))
    kept, deleted, failed = warm.gc(FailOne(b, keys[1]), run, [])
    left = set(b.list(f"runs/{run}/warm/"))
    if (kept, deleted, [k for k, _ in failed]) != (0, 2, [keys[1]]) or left != {keys[1]}:
        bad.append(f"one delete failing: kept {kept}, deleted {deleted}, failed {failed}, left {sorted(left)}")
    kept, deleted, failed = warm.gc(b, run, [])                                # the next gc deletes it
    if (deleted, failed) != (1, []) or b.list(f"runs/{run}/warm/"):
        bad.append(f"the next gc: deleted {deleted}, failed {failed}")
    from coord.backend import AwsBackend
    a = object.__new__(AwsBackend)                                             # no AWS: its S3 client is the fake
    a.bucket, a.prefix = "bucket", "pre"
    a.s3 = FakeS3(deny={"pre/runs/r/warm/x.dnn"})
    got = a.delete_many(["runs/r/warm/x.dnn"])
    if got != [("runs/r/warm/x.dnn", "AccessDenied: Access Denied")]:
        bad.append(f"S3: the only key denied, delete_many returned {got}")
    a.s3 = FakeS3(deny={"pre/k1500"})
    got = a.delete_many([f"k{i}" for i in range(2500)])
    if a.s3.calls != [1000, 1000, 500] or got != [("k1500", "AccessDenied: Access Denied")]:
        bad.append(f"S3: 2,500 keys in {a.s3.calls} requests, failed {got}")
    return bad


if __name__ == "__main__":
    sys.exit(main())
