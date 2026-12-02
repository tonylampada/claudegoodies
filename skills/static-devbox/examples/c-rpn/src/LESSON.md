# An RPN calculator in C, built in your tab

Three C files and a build script. **Run** compiles them with `tcc` (a small C compiler) and starts the calculator. It reads from the terminal, so type into it:

```
3 4 + 2 *
```

and press Enter. It prints `14`. `Ctrl-D` quits.

## Try it

1. Press **Run**, type a few expressions: `1 2 3 + +`, `10 3 /`, `5 dup *`.
2. Add an operator: in `main.c`, find the `switch` and add `case '%'`. Press **Run** again: `build.sh` recompiles first.
3. Look at the steps at the top. **1. The bug** swaps in a `stack.c` that checks its bounds off by one. Run it and type `1 2 3 4 5 6 7 8 9` (nine pushes into an eight-slot stack): it should say `stack full` and doesn't.

## What to notice

- `stack.h` is the contract; `main.c` only sees `push`, `pop` and `depth`. The array lives in `stack.c`, `static`, invisible to the rest.
- `build.sh` is the whole build. This image has no `make`; a Makefile would need an image with make baked in (see the skill's notes).
- The binary `rpn` appears in the file tree once built. It is a real aarch64 Linux executable: try `ls -l rpn`, or `echo "2 3 *" | ./rpn`.
