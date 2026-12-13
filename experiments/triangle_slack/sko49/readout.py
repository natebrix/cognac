"""Check matched warm inputs and summarize completed replay.py pairs."""

import csv
import sys
from pathlib import Path


def read(folder, stem):
    def line(ext):
        (row,) = (folder / (stem + "." + ext)).read_text().splitlines()
        return row

    node = line("nodes").split()
    phases = line("dnn").split(" | ")
    assert phases[1].startswith("first ") and phases[2].startswith("cut ")
    first = phases[1].split()[1:]
    first = dict(zip(first[::2], first[1::2]))
    assert first["warm"] == first["pool"] == "1" and int(first["kept"]) > 0
    cut = phases[2].split()
    cut = dict(zip(cut[::2], cut[1::2]))
    rc = line("rc").split() if (folder / (stem + ".rc")).is_file() else []
    rc = dict(zip(rc[::2], rc[1::2]))
    cpu = sum(float(rc.get(k, 0)) for k in ("cpu", "probe_cpu", "frozen_cpu"))
    data = {
        "tag": stem,
        "fixes": node[2],
        "m": 49 - int(node[1]),
        "cutoff": node[6],
        "first_iters": first["iters"],
        "cp_iters": cut.get("iters", 0),
        "first_lb": node[4],
        "cut_lb": node[5],
        "status": node[7],
        "line": node[9],
        "children": rc.get("children", 0),
        "excluded": rc.get("excluded", 0),
        "children_kept": node[10],
        "child_visits": rc.get("child_nodes", 0),
        "exit_cpu_s": rc.get("cpu", 0),
        "probe_cpu_s": rc.get("probe_cpu", 0),
        "frozen_cpu_s": rc.get("frozen_cpu", 0),
        "rc_cpu_s": round(cpu, 6),
        "node_cpu_s": node[11],
    }
    assert not int(rc.get("child_invalid", 0))
    if int(data["children"]):
        assert int(node[10]) == int(data["children"]) - int(data["excluded"])
    for when, pre, post in (
        ("frozen", "frozen_", ""),
        ("cp100", "", "100"),
        ("cp250", "", "250"),
        ("exit", "", ""),
    ):
        s = rc.get(pre + "scale" + post)
        loss = rc.get(pre + "gl_loss" + post)
        if s is not None:
            assert int(s) >= 256 and not (int(s) & (int(s) - 1))
            assert -1e-4 <= float(loss) <= (data["m"] + 1) ** 2 / int(s) + 1e-4
            if stem.endswith("-fixed"):
                assert s == "256"
        data[when + "_scale"] = s
        data[when + "_loss"] = loss
        if when != "exit":
            data[when + "_gl"] = rc.get(pre + "gl" + post)
    data["frozen_hit"] = rc.get("frozen_hit")
    data["probe_hit"] = rc.get("probe_hit")
    return data


def main(folder, tags):
    writer = None
    for tag in tags:
        left, right = [folder / (tag + "-" + arm) for arm in ("fixed", "auto")]
        assert (
            left.with_suffix(".input").read_bytes()
            == right.with_suffix(".input").read_bytes()
        )
        fixed = left.with_suffix(".par").read_text()
        assert (
            fixed.replace("cut.rc_auto_scale = 0", "cut.rc_auto_scale = 1")
            == right.with_suffix(".par").read_text()
        )
        a, b = [read(folder, x.name) for x in (left, right)]
        assert a["fixes"] == b["fixes"] and a["cutoff"] == b["cutoff"]
        for k in ("frozen_gl", "cp100_gl", "cp250_gl"):
            if a[k] and b[k]:
                assert a[k] == b[k]
        if writer is None:
            writer = csv.DictWriter(sys.stdout, fieldnames=list(a), lineterminator="\n")
            writer.writeheader()
        control = folder / (tag + "-control.input")
        if control.exists():
            assert control.read_bytes() == left.with_suffix(".input").read_bytes()
            row = read(folder, tag + "-control")
            assert row["fixes"] == a["fixes"] and row["cutoff"] == a["cutoff"]
            writer.writerow(row)
        writer.writerows([a, b])


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2:] or ["a7", "b7", "c35", "c7"])
