// Feed one line per recorded fixed-budget check in node/iteration order.
// Run the production policy before reading the original walk outcome.
#include "dnn.h"
#include <iostream>

int main()
{
  RCProbePolicy policy{.00125, .001, true};
  int node, last = -1;
  double cutoff, best, gl, high = -HUGE_VAL;
  while (std::cin >> node >> cutoff >> best >> gl) {
    if (node != last) high = -HUGE_VAL;
    last = node;
    const char *skip = policy.wide(cutoff, best, policy.cp_gap)
      ? "cp" : policy.after_gl(cutoff, gl, high);
    std::cout << (skip ? skip : "walk") << '\n';
  }
  return std::cin.eof() ? 0 : 1;
}
