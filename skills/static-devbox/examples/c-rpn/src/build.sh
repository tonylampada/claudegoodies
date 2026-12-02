#!/bin/sh
# The whole build: one compiler call. -Wall asks tcc for warnings.
set -e
tcc -Wall -o rpn main.c stack.c
