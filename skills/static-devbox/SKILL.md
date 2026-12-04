---
name: Static devbox
description: Build a "lab in a tab" when the lesson needs a shell, a compiler, a non-JS language (Python, C, Lua, shell) or Node with npm/pip installs: file tree, editor tabs, rendered LESSON.md and a real Linux terminal in the browser, as one self-contained HTML file any static host serves. For web pages (HTML/CSS/JS in an iframe), use static-codepen instead.
---

# Static devbox

One self-contained HTML page that opens like a tiny VS Code: a **file tree**, **editor tabs**, `LESSON.md` rendered as the first tab, and a **real terminal** on a Linux that boots in the tab ([unkernel](https://github.com/pithings/unkernel) via [run-in-linux](https://github.com/tonylampada/run-in-linux)). Editor and shell share `~/project`. **Run** types the project's command into the terminal.

## Helpers

Next to this `SKILL.md`:

- `new-devbox.py` — instantiate a devbox; the template is embedded, so the script stands alone. `--help` lists every flag.
- `template.html` — the page shell; pass `--template` to iterate on it.
- `examples/` — `python-package` (main.py + a two-module package), `c-rpn` (three C files, a build script, two steps) and `packages` (`npm install` and `pip install` with `--net`). Copy from these.

If you only have this `SKILL.md`, get `new-devbox.py` from the [claudegoodies static-devbox folder](https://github.com/tonylampada/claudegoodies).

## What the image has

The default image (`pen-v2`) is Alpine with busybox (`sh`, `awk`, `sed`, coreutils), `python3`, `pip`, `tcc`, `lua5.4`, `node` 24, `npm` 11 and `curl`. Anything else from Alpine (`make`, `gcc`, `ruby`) needs a baked image, see [`IMAGES.md`](IMAGES.md).

By default the box has no network. Pass `--net` when the lesson installs packages: `pip install` and `npm install` then reach pypi.org, files.pythonhosted.org, registry.npmjs.org and cdn.jsdelivr.net through the page's `fetch()`, and every other host is refused. Installs take tens of seconds (emulated CPU) and last until the tab closes, so install once in a script (`[ -d node_modules/x ] || npm install`) and let later Runs skip it. `node_modules/` stays out of the file tree.

## Workflow

1. Write the project as a directory of text files: a few files, one idea. The reader builds binaries in the terminal.
2. Pick the **run command**: what a person types in the project folder (`python3 main.py`, `sh build.sh && ./rpn`, `node main.js`), using what the image has plus what `--net` installs.
3. Write `LESSON.md` in that directory (or pass `--lesson`): the idea, what to run, what to edit, what to type in the terminal, what to notice. It opens first, rendered, with a Rendered / Source toggle.
4. Optional steps: `--steps-dir`, whose *immediate* subfolders are steps sorted by name (`01-the-bug`, `02-fixed`); a leading `NN-` is stripped for the title. `step.json` holds `{title, note}`; other files **override** the base set. Steps change files; they never delete them.
5. Instantiate:

       python3 new-devbox.py --title "..." --description "..." \
         --dir ./src --steps-dir ./steps --run "python3 main.py" \
         -o out/index.html

   `--open main.c` picks the file opened beside the lesson (default: the first file named in `--run`). `--net` turns on the package network.
6. Serve `out/` over http (`python3 -m http.server`; `file://` fails). Done when: `<html data-vm="ready">` is set and the terminal shows a prompt; **Run** prints what the lesson says; an edit shows on the next Run; **Reset** restores the files. `window.StaticDevbox` (`getState`, `edit`, `run`, `reset`, `exec(cmd)`) drives these checks from a test. Then hand over the one HTML file.

## Didactic conventions

- One concept per devbox; one change per step. Put the complete solution in the base files and start the reader at step 1.
- Everything the project needs is in its files: the build is a visible script (`build.sh`), or a Makefile when the image has make.
- Make the terminal part of the lesson: things to type, programs that read stdin, files to create. That is what a devbox has that a pen lacks.
- Comment the *why*, not the *what*. Print visible output.
- CPU-bound code runs ~25x slower than native (emulated aarch64): teach with small inputs.
- Browsers need WebAssembly JSPI: Chrome/Edge 137+, Firefox 153+, Safari 27+. Others get a message in the terminal header; the editor still works.
- First load pulls ~5 MiB of kernel plus the image parts the run touches (Python's first run reads ~12 MiB more; Node's and the installers' more again). Mention it in the lesson for slow-link audiences, and say how long an install takes.
