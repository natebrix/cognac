#include "util.h"
#include <fstream>
#include <iostream>
#include <cstdio>
#include <cstring>
#include <time.h>
#include <stdio.h>
#include <math.h>
#include <stdlib.h>
#include <string>

// see util.h; set per instance by set_fathom_tolerance()
double DELTA        = 0.0;
double DELTA_BRANCH = 0.0;

double drand()
{
  return ((double)rand())/RAND_MAX;
}

double score(double opt,double root_bound,double predicted_bound,
	     double scoring_exponent)
{
  double gap = computeRelativeGap(opt,root_bound,predicted_bound);
  //    return 1.0;
  //  return gap;
  return pow(gap,scoring_exponent);
}

void print_time(std::ostream &outs)
{
  char *t;
  time_t ct = time(0);
  t = ctime( &ct );
  t[19] = '\0';
  outs << t << " ";
}

// print_bnb_params and qap_read_params, version 1's params reader, were replaced by params.C
// (params version 2) on Dec 6, 2026: git tag params-v1 has them.

void ins_sort_ascending(double *v, int *order,int n)
{
  double save;
  int j,k,save_p;
  for(k=n-1;k>0;k--)
    {
      j = k;
      save = v[k-1];
      if ( order != NULL )
	save_p = order[k-1];
      while((j<n)&&(save > v[j]))
	{
	  v[j-1] = v[j];
	  if ( order != NULL )
	    order[j-1] = order[j];
	  j = j + 1;
	}
      v[j-1] = save;
      if ( order != NULL )
	order[j-1] = save_p;
    }
}

void ins_sort_descending(double *v, int *order, int n)
{
  double save;
  int j,k,save_p;
  for(k=n-1;k>0;k--)
    {
      j = k;
      save = v[k-1];
      if ( order != NULL )
	save_p = order[k-1];
      while((j<n)&&(save < v[j]))
	{
	  v[j-1] = v[j];
	  if ( order != NULL )
	    order[j-1] = order[j];
	  j = j + 1;
	}
      v[j-1] = save;
      if ( order != NULL )
	order[j-1] = save_p;
    }
}

void nice_array_print(double *d, int n, char delim)
{
  for (int j = 0; j < n; j++) {
    printf("%.3f%c",d[j], delim);
  }
  std::cout << std::endl;
}


void nice_matrix_print(double **d, int m, int n)
{
  for(int i = 0; i < m; i++) {
    for(int j = 0; j < n; j++) {
      printf("%.2f ",d[i][j]);
    }
    std::cout << std::endl;
  }
  std::cout << std::endl;
}

void nice_int_array_print(int *d,int n)
{
  for(int j=0; j<n; j++) {
    printf("%2d ",d[j]);
  }
  std::cout << std::endl;
}

// return true if item occurs in the array list, false otherwise.
bool find(int *list, int n, int item)
{
  for(int i=0;i<n;i++)
    if(list[i] == item)
      return true;
  return false;
}


