#pragma once

#include "assign.h"
#include "dnn.h"
#include <cstdio>
#include <vector>

// Original indices throughout. Mass is the clipped DNN diagonal for the line.
// Only survivors contribute to the total. Return the alternatives to test.
enum class GeoKind { none, cell, region };
GeoKind geo_select(const MAT *A, bool row, const std::vector<int> &ids,
                   const std::vector<double> &mass, std::vector<int> &members);

struct BranchLine;
void geo_screen(const MAT *A, const QAP &reduced, const QAPAssignment &node, BranchLine choice,
                const WarmStart *warm, QAPAssignment *kid, int &kids, int &kept,
                double cutoff, DNNParams par, FILE *trace);
