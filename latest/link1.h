// The search stack owns a copy of each open assignment. Remove only from a nonempty stack.
#ifndef LINK1_H  
#define LINK1_H
#include "assign.h"

struct Node
{
  typedef QAPAssignment Item;
  Item data;
  Node *link;
};


void list_head_insert(Node*& head_ptr, const Node::Item& entry); 
void list_head_remove(Node*& head_ptr);
void list_clear(Node*& head_ptr);
int list_length(Node *head_ptr);

#endif
