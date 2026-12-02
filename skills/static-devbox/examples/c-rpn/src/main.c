#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "stack.h"

/* Reverse Polish notation: numbers are pushed, an operator pops two and pushes the result. */
static int apply(const char *tok) {
    double a, b;
    if (strcmp(tok, "dup") == 0) {
        if (pop(&a) || push(a) || push(a)) return -1;
        return 0;
    }
    if (strlen(tok) != 1 || !strchr("+-*/", tok[0])) {
        char *end;
        double x = strtod(tok, &end);
        if (*end) { printf("unknown: %s\n", tok); return 0; }
        if (push(x)) { puts("stack full"); return -1; }
        return 0;
    }
    if (pop(&b) || pop(&a)) { puts("need two numbers"); return -1; }
    switch (tok[0]) {
        case '+': return push(a + b);
        case '-': return push(a - b);
        case '*': return push(a * b);
        case '/': return push(a / b);
    }
    return -1;
}

int main(void) {
    char line[256];
    printf("rpn> ");
    fflush(stdout);
    while (fgets(line, sizeof line, stdin)) {
        for (char *tok = strtok(line, " \t\n"); tok; tok = strtok(NULL, " \t\n"))
            if (apply(tok)) break;
        double top;
        if (depth() > 0 && pop(&top) == 0) { printf("%g\n", top); push(top); }
        printf("rpn> ");
        fflush(stdout);
    }
    puts("");
    return 0;
}
