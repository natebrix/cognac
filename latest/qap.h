/*
============================================================
QAP:

Standard form for QAP:
        n   n                          n
       --- ---                        ---
   min \   \    a(i,j) b(p(i),p(j)) + \   c(i,p(i))
       /   /                          /
       --- ---                        ---
       i=1 j=1                        i=1

The QAP structure simply holds matrices A, B, C, which 
are of type MAT *.  MAT is a matrix data structure defined
in mat.h (it keeps the Meschach library's MAT, which the
solver used to link).  If A is of type MAT *, then A->m and
A->n give the dimensions of the matrix, and A->me[i][j] is
the (i,j) component of A.

============================================================
*/

#ifndef QAP_H
#define QAP_H

#include "mat.h"
#include <string>

class QAP
{
public:
  QAP();
  QAP(int n);
  QAP(const QAP &qap);
  ~QAP();
  void clear();

  MAT *A;
  MAT *B;
  MAT *C;
  double shift;
};

QAP *readQAPLIB(char *filename);
void set_fathom_tolerance(QAP *qap);
bool symmetrize_QAP(QAP *qap);

#endif 
