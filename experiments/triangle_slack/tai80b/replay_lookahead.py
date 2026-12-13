"""Replay only the rule 9 QPB scores for externally supplied tai80b root shortlists."""
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
# Rank order from the full Mac CP iterate. Include our two additional lines last.
ROWS = (6, 75, 79, 9, 74, 10)
COLS = (49, 79, 59, 63, 7, 20)


def prepare(out):
    with ZipFile(HERE / "full.zip") as z:
        root = json.loads(z.read("wide/root.json"))["node"].split()
        settings = z.read("wide/pilot.par").decode()
    src = ROOT / "latest"
    for pattern in ("*.C", "*.c", "*.h", "makefile"):
        for path in src.glob(pattern):
            shutil.copyfile(path, out / path.name)
    # Run the pilot's root QPB, then inject the post-RC bound used in
    # weighted_row_col_sums. Supply the reported shortlist after ranking.
    file = out / "branch.C"
    code = file.read_text()
    start = code.index("void select_ind_lookahead(")
    a = code.index("  row_col_rank_sum(", start)
    b = code.index("  std::vector<LaCell> la_cells;", a)
    c = code.index("  bool size_chose = false;", b)
    code = (code[:a] + f"""
  if (m != 80 || assign.nfix != 0 || !xbar_lines || fabs(bound - {root[3]}) > 0.001) {{
    fprintf(stderr, "Unexpected pilot dimension, depth, rule or QPB bound\\n");
    exit(2);
  }}
  assign.bound = {root[5]};
""" + code[a:b] + f"""
  kr = kc = 1;
  for (int t=0; t<m; ++t) row_order[t] = col_order[t] = 1;
  for (int t : {{{', '.join(map(str, ROWS))}}}) row_order[t] = 0;
  for (int t : {{{', '.join(map(str, COLS))}}}) col_order[t] = 0;
""" + code[b:c] + r"""
  for (int t=0; t<m; ++t) {
    if (row_order[t]<kr) printf("score r%d %.3f\n", t, u_row_sum[t]);
    if (col_order[t]<kc) printf("score c%d %.3f\n", t, u_col_sum[t]);
  }
  exit(0); // Scores only. Do not dispatch children or write a checkpoint.
""" + code[c:])
    file.write_text(code)
    params = settings[settings.index("[qpb qpb150]"):settings.index("[qpb qpb100]")]
    params += settings[settings.index("[branch r9-la25-c30]"):settings.index("[branch r9-la12-c3]")]
    (out / "look.par").write_text(params + "[block all]\nbranch = r9-la25-c30\nbounds = qpb150\n")


def main():
    with TemporaryDirectory() as temp:
        folder = Path(temp)
        prepare(folder)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("DNN_", "QAP_"))}
        subprocess.run(["make", "-s", "-j2", "DNN=0"], env=env, cwd=folder, check=True)
        text = subprocess.check_output([folder / "bnbdrv", "-p", "look.par", "-d", "0",
                                        "-u", "818415044", ROOT / "qaplib/tai80b.dat"],
                                       cwd=folder, env=env, text=True)
        scores = {x[1]: float(x[2]) for x in map(str.split, text.splitlines()) if x and x[0] == "score"}
        for side, lines in (("r", ROWS), ("c", COLS)):
            for i in lines:
                key = side + str(i)
                print(f"{key:<4} {scores[key]:.3f}")
        for k in (1, 2, 3, 4, 5):
            keys = [s + str(i) for s, lines in (("r", ROWS), ("c", COLS)) for i in lines[:k]]
            print(f"{k} per side, winner {max(keys, key=scores.get)}")


if __name__ == "__main__":
    main()
