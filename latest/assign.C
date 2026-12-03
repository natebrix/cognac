#include "assign.h"
#include <float.h>
#include <math.h>
#include "util.h"

QAPAssignment::QAPAssignment()
{
  n = 0;
  nfix = 0;
  depth = 0;
  bound = 0.0;
  predicted_bound = 0.0;

  p = NULL;
  pinv = NULL;
  history = NULL;
  warm = NULL;

}

/*
============================================================

 QAPAssignment a(n);

 A new QAP assignment of size n is created.  All assignments
 are permitted initially.
============================================================
 */
QAPAssignment::QAPAssignment(int m)
{
  int i;
  n = m;
  nfix = 0;
  depth = 0;
  bound = 0.0;
  predicted_bound = 0.0;

  p = new Index[n];
  pinv = new Index[n];
  history = new Index[n];
  warm = NULL;

  for(i=0;i<n;i++)
    {
      p[i] = NONE;
      pinv[i] = NONE;
      history[i] = NONE;
    }

}

/*
============================================================
 QAPAssignment a1(a);
============================================================
 */
QAPAssignment::QAPAssignment(const QAPAssignment &s)
{
  n = s.n;
  nfix = s.nfix;
  depth = s.depth;
  bound = s.bound;
  predicted_bound = s.predicted_bound;

  p = copy_array<Index>(s.p,n);
  pinv = copy_array<Index>(s.pinv,n);
  history = copy_array<Index>(s.history,n);
  warm = s.warm;  warm_start_retain(warm);

}

/*
============================================================
  a = a1;
============================================================
 */
void QAPAssignment::operator =(const QAPAssignment &s)
{
  if(s.p != p)
  {
    clear();

    n = s.n;
    nfix = s.nfix;
    depth = s.depth;
    bound = s.bound;
    predicted_bound = s.predicted_bound;

    p = copy_array<Index>(s.p,n);
    pinv = copy_array<Index>(s.pinv,n);
    history = copy_array<Index>(s.history,n);
    warm = s.warm;  warm_start_retain(warm);

  }
}

/*
============================================================
  A.clear();

  resets A to a size zero QAPAssignment.
============================================================
 */
void QAPAssignment::clear()
{
  delete [] p;   p = NULL;
  delete [] pinv;   pinv = NULL;
  delete [] history;   history = NULL;
  warm_start_release(warm);

  n = 0; nfix = 0; depth = 0;

}

/*
============================================================
(destructor)
============================================================
 */
QAPAssignment::~QAPAssignment()
{
  clear();
}

/*
============================================================
 a.fix(i,j);

 fix X_ij to 1, i.e. make the assignment i-->j.
============================================================
 */
void QAPAssignment::fix(int i,int j) 
{
  p[i] = j;
  pinv[j] = i;

  history[nfix] = i;
  depth++;
  nfix++;
}

void QAPAssignment::unfix(int i,int j) 
{
  p[i] = NONE;
  pinv[j] = NONE;

  depth--;
  nfix--;
  history[nfix] = NONE;
}

/*
============================================================
 ok = a.isPermutation();

 Returns true when all facilities have been assigned 
 locations.

============================================================
 */
bool QAPAssignment::isPermutation()
{
  for(int i=0;i<n;i++)
    if(p[i] < 0)
      return false;
  return true;
}


void write_permutation(std::ostream &outs,Index *p,int n)
{
  int i;
  outs << "[";
  
  for(i=0;i<n;i++)
    {
      if(p[i]==NONE)
	outs << "- ";
      else
	outs << (int)p[i] << " ";
    }
  outs << "]";
}

void QAPAssignment::print(std::ostream& outs)
{
  outs << "depth = " << depth 
       << "  bnd = " << bound
       << "  est.bnd = " << predicted_bound
       << std::endl;

  outs << "  ";  write_permutation(outs,p,n);  outs << std::endl;
  outs << "  ";  write_permutation(outs,pinv,n);  outs << " (inv)" <<std::endl;
  outs << "  ";  write_permutation(outs,history,n);  outs << " (history)" <<std::endl;

}

std::ostream& operator <<(std::ostream& outs, const QAPAssignment &a)
{
  outs << "  ";  write_permutation(outs,a.p,a.n);  outs << std::endl;
  outs << "  ";  write_permutation(outs,a.pinv,a.n);  outs << " (inv)" <<std::endl;
  outs << "  ";  write_permutation(outs,a.history,a.n);  outs << " (history)" <<std::endl;

  
  return outs;
}


/*
============================================================

   Return a matrix B = A(r,c) where
    r = {i | row[i]<0 }
    c = {j | col[j]<0 }
  
   m: (size of matrix to create) = (# true vals in row and col)
   n: size of A = length of row and col.
============================================================
 */
MAT *submatrix(MAT *A,int *row,int *col,int m,int n)
{
  MAT *B;
  int i,ii,j,jj;

  B = m_get(m,m);
  for(ii=-1,i=0;i<n;i++) {
    if(row[i]<=NONE) {
      ii++;
      for(jj=-1,j=0;j<n;j++) {
	if(col[j]<=NONE) {
	  jj++;
	  //printf("ii jj %d %d   i j %d %d  size %d %d   sizeA %d %d\n", ii, jj, i, j, B->m, B->n, A->m, A->n);
	  B->me[ii][jj] = A->me[i][j];
	}
      }
    }
  }
  return B;
}


/*
============================================================
 add linear term due to fixing variables
============================================================
 */
// The shift and the linear term of a reduced problem, as lower bounds on
// the sums of products (LowerSum, exact for integer data of moderate size):
// every bound on the subproblem inherits their rounding, and bnb.C fathoms
// on the child bounds branch.C predicts through reduceC as well as on the
// node bound through reduceQAP, so both take this one routine (review D:
// the old reduceC used plain double sums). q1->C must already hold the
// free rows and columns of C.
static void reduceShiftAndC(QAP *q, QAP *q1, const QAPAssignment &a)
{
  const int n = a.n;
  LowerSum shift;
  for (int i = 0; i < n; i++)
    if (a.p[i] > NONE) {
      shift.add(q->C->me[i][a.p[i]]);
      for (int j = 0; j < n; j++)
	if (a.p[j] > NONE) shift.add_product(q->A->me[i][j], q->B->me[a.p[i]][a.p[j]]);
    }
  q1->shift = shift.lower();
  for (int ii = -1, i = 0; i < n; i++) {
    if (a.p[i] > NONE) continue;
    ii++;   // the ii_th free row
    for (int jj = -1, j = 0; j < n; j++) {
      if (a.pinv[j] > NONE) continue;
      jj++;   // the jj_th free column
      LowerSum c;
      c.add(q1->C->me[ii][jj]);
      for (int k = 0; k < n; k++)
	if (a.p[k] > NONE) {
	  c.add_product(q->A->me[i][k], q->B->me[j][a.p[k]]);
	  c.add_product(q->A->me[k][i], q->B->me[a.p[k]][j]);
	}
      q1->C->me[ii][jj] = c.lower();
    }
  }
}


/*
============================================================
 reduceQAP(q,qr,a);

 Given a QAP q = (A,B,C), produce a (possibly smaller) 
 QAP qr = (A',B',C') that takes into account the assignments
 made in the given QAPAssignment a.  For each assignment
 i-->j, row and column i are removed from A, row and column
 j are removed from B, and a linear term is added on to C.

============================================================
 */
void reduceQAP(QAP *q,QAP *q1,const QAPAssignment &a)
{
  int ii,jj,i,j,k,n,m;

  n = a.n; 
  m = n - a.nfix; 
  q1->shift = 0.0;

  if(a.nfix>0)
    {
      // get q1 = (A1,B1,C1), then the shift and the linear term
      M_FREE(q1->A);M_FREE(q1->B);M_FREE(q1->C);

      q1->A = submatrix(q->A,a.p,a.p,m,n);
      q1->B = submatrix(q->B,a.pinv,a.pinv,m,n);
      q1->C = submatrix(q->C,a.p,a.pinv,m,n);
      reduceShiftAndC(q,q1,a);
    }
  else
    {
      M_FREE(q1->A);M_FREE(q1->B);M_FREE(q1->C);
      q1->A = m_copy(q->A,MNULL);
      q1->B = m_copy(q->B,MNULL);
      q1->C = m_copy(q->C,MNULL);
    }


}

// m = size of A, n = size of A1
void reduceA(MAT *A, MAT *&A1, int *p, int m, int n)
{
  M_FREE(A1);
  if (m != n) {
    A1 = submatrix(A, p, p, m, n);
  }
  else {
    A1 = m_copy(A, MNULL);
  }
}

void reduceB(MAT *B, MAT *&B1, int *pinv, int m, int n)
{
  M_FREE(B1);
  if (m != n) {
    B1 = submatrix(B,pinv,pinv,m,n);
  }
  else {
    B1 = m_copy(B,MNULL);
  }
}

// assumes A',B' already set.
void reduceC(QAP *q, QAP *q1,const QAPAssignment &a)
{
  int n,m;

  n = a.n; 
  m = n - a.nfix; 
  q1->shift = 0.0;

  M_FREE(q1->C);
  if(a.nfix>0)
    {
      q1->C = submatrix(q->C,a.p,a.pinv,m,n);
      reduceShiftAndC(q,q1,a);
    }
  else
    {
      M_FREE(q1->C);
      q1->C = m_copy(q->C,MNULL);
    }
}

/*
============================================================
  obj = QAPobjective(q,a);

  Compute tr AXBX' + CX', where the permutation matrix X
  is determined by a.
============================================================
 */
double QAPobjective(QAP *q,const QAPAssignment &a)
{
  double obj = q->shift;
  int i,j,m=a.n;

  for(i=0;i<m;i++)
    {
      obj += q->C->me[i][a.p[i]];
      for(j=0;j<m;j++)
	{
	  obj += q->A->me[i][j]*q->B->me[a.p[i]][a.p[j]];
	}
    }
  return obj;
}

/*
============================================================
  obj = QAPobjective(q,a);

  Compute tr AXBX' + CX', where the permutation matrix X
  is determined by the array p: X(i,p[i]) = 1.
============================================================
 */
double QAPobjective(QAP *q,Index *p,int m)
{
  return QAPobjective(q->A, q->B, q->C, q->shift, p, m);
}


double QAPobjective(MAT *A, MAT *B, MAT *C, double shift, Index *p, int m)
{
  double obj = shift;
  for (int i = 0;i < m; i++)
    {
      obj += C->me[i][p[i]];
      for (int j = 0; j < m; j++)
	{
	  obj += A->me[i][j] * B->me[p[i]][p[j]];
	}
    }
  return obj;
}


/*
============================================================
 Warm starts (see WarmStart in assign.h).
============================================================
 */
WarmStart *new_warm_start(const Index *p, int n, MAT *X)
{
  WarmStart *w = new WarmStart;
  w->refs = 1;
  w->n = n;
  w->p = new Index[n];
  for (int i = 0; i < n; i++) w->p[i] = p[i];
  w->X = m_copy(X, MNULL);
  w->dnn = NULL;
  w->dnn_free = NULL;
  w->dnn_ext = 0;
  return w;
}

void warm_start_retain(WarmStart *w)
{
  if (w) w->refs++;
}

void warm_start_release(WarmStart *&w)
{
  if (w && --w->refs == 0) {
    delete [] w->p;
    M_FREE(w->X);
    if (w->dnn) w->dnn_free(w->dnn);
    delete w;
  }
  w = NULL;
}

void QAPAssignment::set_warm(WarmStart *w)
{
  if (w == warm) return;
  warm_start_release(warm);
  warm = w;
  warm_start_retain(warm);
}

bool warm_child_offsets(const QAPAssignment &node, int &di, int &dj)
{
  const WarmStart *w = node.warm;
  const int n = node.n;
  int extra = -1;

  if (!w || w->n != n) return false;
  for (int i = 0; i < n; i++) {
    if (w->p[i] == node.p[i]) continue;
    if (w->p[i] == NONE && node.p[i] >= 0 && extra < 0) extra = i;
    else return false;
  }
  if (extra < 0) return false;

  const int col = node.p[extra];
  di = dj = 0;
  for (int i = 0; i < extra; i++)
    if (node.p[i] == NONE) di++;
  for (int j = 0; j < col; j++)
    if (node.pinv[j] == NONE) dj++;
  return true;
}

static bool is_half_multiple(double x)
{
  double y = 2.0 * x;
  return y == floor(y);
}

void LowerSum::add(double t)
{
  sum += t;
  abs += fabsl((long double)t);
  terms++;
  // a multiple of 1/4 counts as exact; see LowerSum in assign.h
  if (dyadic) { double y = 4.0 * t; dyadic = (y == floor(y)); }
}

void LowerSum::add_product(double a, double b)
{
  long double p = (long double)a * b;
  sum += p;
  abs += fabsl(p);
  terms++;
  if (dyadic) dyadic = is_half_multiple(a) && is_half_multiple(b);
}

double LowerSum::lower() const
{
  long double x = sum;
  if (!(dyadic && 4.0L * abs < ldexpl(1.0L, LDBL_MANT_DIG)))
    // each product and each addition rounds by at most u_ld times a
    // magnitude bounded by abs; (terms + 2) also covers rounding abs itself
    x -= (terms + 2) * (LDBL_EPSILON / 2) * abs * (1 + 4 * LDBL_EPSILON);
  double d = (double)x;
  if ((long double)d > x) d = nextafter(d, -HUGE_VAL);
  return d;
}
