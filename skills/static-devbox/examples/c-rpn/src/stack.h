#ifndef STACK_H
#define STACK_H

/* A fixed-size stack of doubles. push/pop return 0 on success, -1 when full/empty. */
#define STACK_MAX 8

int push(double x);
int pop(double *out);
int depth(void);

#endif
