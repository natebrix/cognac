// FILE: link1.cxx
// IMPLEMENTS: The ten functions of the linked list toolkit (see link1.h)

#include <assert.h>    // Provides assert
#include <stdlib.h>    // Provides NULL and size_t
#include "link1.h"

void list_head_insert(Node*& head_ptr, const Node::Item& entry)
{
    Node *insert_ptr;

    insert_ptr = new Node;
    insert_ptr->data = entry;
    insert_ptr->link = head_ptr;
    head_ptr = insert_ptr;
}


void list_head_remove(Node*& head_ptr)
{
    Node *remove_ptr;

    remove_ptr = head_ptr;
    head_ptr = head_ptr->link;
    delete remove_ptr;
}

void list_remove(Node* previous_ptr)
{
    Node *remove_ptr;

    remove_ptr = previous_ptr->link;
    previous_ptr->link = remove_ptr->link;
    delete remove_ptr;
}

void list_clear(Node*& head_ptr)
// Library facilities used: stdlib.h
{
    while (head_ptr != NULL)
        list_head_remove(head_ptr);
}


int list_length(Node *head_ptr)
{
  int length = 0;
  for(;head_ptr!=NULL;head_ptr=head_ptr->link)
    length++;
  return length;
}
