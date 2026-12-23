"""Switch solver build options without cleaning or disturbing the caller's build."""
from pathlib import Path
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]


def exercise(work):
    for src in (ROOT / "latest").iterdir():
        if src.name == "makefile" or src.suffix in (".C", ".c", ".h"):
            shutil.copy2(src, work / src.name)

    # Simulate changing LAPACK defines even on hosts with only one provider.
    (work / "extra.mk").write_text("override DNN_LAPACK_DEFS += -DTEST_LAPACK_SWITCH\n")

    def build(dnn, *extra):
        cmd = ["make", "-j2", "-f", "makefile", f"DNN={dnn}", "CF=-O0 -ffp-contract=off", *extra]
        subprocess.run(cmd, cwd=work, check=True, stdout=subprocess.DEVNULL)
        check = subprocess.run([work / "bnbdrv", "--print-settings", "-p", ROOT / "tests/par/rows.par"],
                               cwd=work, capture_output=True, text=True)
        if dnn:
            assert check.returncode == 0 and "DNN bound in blocks" in check.stdout, check.stderr
        else:
            assert check.returncode == 2 and "this build has none" in check.stderr, check.stderr
        return {f.name: f.stat().st_mtime_ns for f in work.glob("*.o")}

    full = build(1)
    assert build(1) == full, "an unchanged build recompiled objects"
    switched = build(1, "-f", "extra.mk")
    assert {k for k in full if switched[k] != full[k]} == {"dnn.o"}
    restored = build(1)
    assert restored["dnn.o"] != switched["dnn.o"]
    simple = build(0)
    assert build(0) == simple
    build(1)
    print("PASS incremental builds with and without DNN, LAPACK flag changes and unchanged builds")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        exercise(Path(tmp))
