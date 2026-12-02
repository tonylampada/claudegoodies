#include "stack.h"

/* static: only this file can touch the array. */
static double items[STACK_MAX];
static int top = 0;

int push(double x) {
    if (top > STACK_MAX) return -1;   /* off by one */
    items[top++] = x;
    return 0;
}

int pop(double *out) {
    if (top == 0) return -1;
    *out = items[--top];
    return 0;
}

int depth(void) { return top; }
