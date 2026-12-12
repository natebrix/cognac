#include "nodes.h"

int main(int argc, char **argv) {
  if (argc != 5) return 2;  // instance, parent, children, output prefix
  dnn_set_blas_threads(1);
  settings_load();
  Case c(argv[1]);
  QAPAssignment parent(c.n);
  c.fix(parent, argv[2]);
  QAP r;
  c.reduce(parent, r);
  DNNWarm w;
  DNNPool pool;
  c.cp.pool_out = &pool;
  auto first = dnn_bound(r.A, r.B, r.C, r.shift, c.cutoff, c.p, nullptr, &w);
  require(first.status != DNN_ERROR && first.status != DNN_FATHOMED, "parent first solve");
  auto phase = dnn_cut_cp(r.A, r.B, r.C, r.shift, c.cutoff, c.p, c.rows, c.n,
                          c.cp, &w, first.lb, first.primal);
  require(phase.status != DNN_ERROR && !pool.cuts.empty(), "no active parent cuts");
  printf("parent %.12f cuts %zu it %d cpu %.3f\n", phase.best_lb, pool.cuts.size(), phase.iterations, phase.cpu);
  fflush(stdout);
  // Match fp32 worker handoff before restricting the parent's two matrices.
  for (auto &v : w.Y) v = (float)v;
  for (auto &v : w.Z) v = (float)v;
  auto rows = c.rows, cols = c.cols;
  c.p.warm_primal = 1;
  c.cp.pool_in = &pool;
  c.cp.pool_out = nullptr;
  std::istringstream names(argv[3]);
  for (std::string name; getline(names, name, ','); ) {
    QAPAssignment node = parent;
    c.fix(node, name);
    int i, j;
    sscanf(name.c_str(), "%d:%d", &i, &j);
    int a = std::find(rows.begin(), rows.end(), i) - rows.begin();
    int b = std::find(cols.begin(), cols.end(), j) - cols.begin();
    QAP child;
    c.reduce(node, child);
    DNNWarm start, save;
    require(dnn_warm_child(w, a, b, start, 2), "warm child");
    int kept = 0;
    auto f = dnn_pool_bound(child.A, child.B, child.C, child.shift, c.cutoff, c.p, c.rows, c.n,
                            c.cp, &start, &save, &kept);
    printf("child %s first %.12f kept %d it %d cpu %.3f %s\n", name.c_str(), f.lb, kept,
           f.iterations, f.cpu, dnn_status_name(f.status));
    fflush(stdout);
    require(f.status != DNN_ERROR && kept > 0, "frozen child");
    if (f.status == DNN_FATHOMED) continue;
    std::ofstream out(std::string(argv[4]) + "." + name + ".bin", std::ios::binary);
    out.write((char *)&save.m, sizeof(int));
    out.write((char *)&f.lb, sizeof(double));
    out.write((char *)&f.primal, sizeof(double));
    out.write((char *)&save.scale, sizeof(double));
    out.write((char *)save.Y.data(), save.Y.size()*sizeof(double));
    out.write((char *)save.Z.data(), save.Z.size()*sizeof(double));
    out << dnn_pool_encode(pool);
    out.close();
    require(out.good(), "writing snapshot");
  }
}
