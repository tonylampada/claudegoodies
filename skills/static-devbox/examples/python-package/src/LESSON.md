# A Python package, from main.py to modules

This is a small project, not a snippet: `main.py` imports a package called `textstats`, and the package is split into two modules. A real Linux runs in this tab, so the terminal below is a real shell with `python3` in it.

## Try it

1. Press **Run**. It types `python3 main.py` into the terminal.
2. Open `poem.txt`, change a few words, press **Run** again. The editor writes into the same folder the shell sees.
3. In the terminal, type `ls`, `cat textstats/__init__.py`, or `python3` to get a REPL, then `import textstats` and `textstats.top_words("a b a")`.

## What to notice

- `textstats/__init__.py` decides what `from textstats import ...` gives you. Delete a name from it and run again: the import fails, though the function still exists in `counting.py`.
- `main.py` imports the package, never the modules inside it. You can move code between `counting.py` and `report.py` without touching `main.py`.
- Make a new file from the terminal: `echo 'print("hi")' > hello.py`. It shows up in the file tree, and you can open and edit it there.

Python is the stock Alpine `python3`, running on an emulated CPU: expect it to be ~25x slower than on your laptop.
