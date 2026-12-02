---
name: Static devbox
description: Create a didactic "lab in a tab" page for a mini project in any language the disk image has (Python, C, Lua, shell): file tree, editor tabs, rendered LESSON.md, and a real Linux terminal running in the browser, as one self-contained HTML file that any static host can serve.
---

# Static devbox

Build one self-contained HTML page that opens like a tiny VS Code: a **file tree**, **editor tabs**, `LESSON.md` rendered as the first tab, and a **real terminal** on a Linux that boots in the tab ([unkernel](https://github.com/pithings/unkernel), the Linux kernel compiled to WebAssembly, through [run-in-linux](https://github.com/tonylampada/run-in-linux)). The project files sit in `~/project`; the editor and the shell see the same folder. **Run** types the project's command into the terminal.

It is the sibling of `static-codepen`: same page shape, same lesson and step model, same Reset and Share. Use the codepen for web pages (HTML/JS in an iframe). Use the devbox when the lesson needs a process, a compiler, a shell or a language other than JavaScript.

## Helpers

Next to this `SKILL.md`:

- `new-devbox.py` — instantiate a devbox (the template is **embedded**, so this script is enough on its own)
- `template.html` — the page shell; pass `--template` if you are iterating on it. Keep the embedded copy identical.
- `examples/` — two devboxes to copy from: `python-package` (main.py + a two-module package) and `c-rpn` (three C files, a build script, two steps). Live: [python-package](https://jovial-opera-arg9.here.now/), [c-rpn](https://flowing-lasso-9wm2.here.now/) (here.now slugs `jovial-opera-arg9`, `flowing-lasso-9wm2`; republish with `publish.sh <dir> --slug <slug>`)

If you only have this `SKILL.md`, get `new-devbox.py` from the [claudegoodies static-devbox folder](https://github.com/tonylampada/claudegoodies).

## Workflow

1. Write the project as a directory of text files. Keep it small: a few files, one idea. Binaries are not shipped; the reader builds them in the terminal.
2. Pick the **run command**: what a person would type in the project folder (`python3 main.py`, `sh build.sh && ./rpn`, `lua main.lua`). It must work from `~/project` with only what the image has (see below).
3. Write `LESSON.md` in that directory (or pass `--lesson`): what the idea is, what to run, what to edit, what to type in the terminal, what to notice. It opens first, rendered, with a Rendered / Source toggle.
4. Optional steps: `--steps-dir`, whose *immediate* subfolders are steps sorted by name (`01-the-bug`, `02-fixed`). A leading `NN-` is stripped for the title. `step.json` holds `{title, note}`; other files **override** the base set. Steps can change files, not delete them.
5. Instantiate:

       python3 new-devbox.py --title "..." --description "..." \
         --dir ./src --steps-dir ./steps --run "python3 main.py" \
         -o out/index.html

   `--open main.c` picks the file opened next to the lesson (default: the first file named in `--run`). `--data devbox.json` takes the whole object (see Data format); flags override its fields.
6. Serve `out/` over http (`python3 -m http.server`; `file://` will not do) and check: the terminal boots and shows a prompt, **Run** prints what the lesson says, an edit in the editor shows on the next Run, **Reset** brings the files back. Then hand over the one HTML file: any static host serves it.

## What the reader gets

- The terminal is xterm.js on a pty in the guest (`vm.spawn`): a login shell as `user`, cwd `~/project`. Programs that read stdin are interactive. `exit` ends it; Enter starts a new one.
- Edits are written into the guest as you type (by a guest process, so the next command sees them at once). Files the terminal creates, changes or deletes show up in the tree and the open tabs; non-text files (a compiled binary) are listed in italics and not editable.
- **Run** sends Ctrl-C (stops whatever runs) and then the command. Cmd/Ctrl+Enter does the same.
- **Share** puts the edited text files and the step in the URL hash. **Reset** restores the current step's files in the editor and the guest.
- `window.StaticDevbox` (`getState`, `edit`, `run`, `reset`, `exec(cmd)`) and `data-vm="ready" | "error"` on `<html>` are there for tests.

## Languages: what the image has

The default image is `run-in-linux`'s `pen-v1`: Alpine 3.24 with busybox (`sh`, `awk`, `sed`, coreutils), `python3` (3.14, stdlib only), `tcc` (a small C compiler) and `lua5.4`. **No `make`, `gcc`, `node`, `pip install` or network.** A lesson that needs anything else needs another image.

To bake one, in a clone of [run-in-linux](https://github.com/tonylampada/run-in-linux) (Node 24):

    npm run build:image -- python3 lua5.4 tcc make ruby   # any Alpine packages; ~1 min, needs network
    node scripts/split-image.mjs images/pen.erofs images/my-image   # chunks + manifest

Host the image folder on any static host that answers Range requests with CORS (jsDelivr from a tagged GitHub repo, GitHub Pages, here.now), then pass `--image https://…/my-image/my-image.json`. A chunked manifest is the safe choice: it keeps files under jsDelivr's 20 MB limit and does not need the host to expose `Content-Range`. A bad image silently boots unkernel's base shell instead; the terminal header shows which distro booted.

`--runtime` (or `?cdn=<base>` on the page URL, for local testing) points at another copy of run-in-linux; a relative `--image` resolves against it.

## Didactic conventions

- One concept per devbox; one change per step. Put the complete solution in the base files and start the reader at step 1. Put the walkthrough in `LESSON.md`.
- Everything the project needs is in its files: the build is a visible script (`build.sh`) or a Makefile when the image has make, never hidden page magic.
- Make the terminal part of the lesson: things to type, programs that read input, files to create. That is what a devbox has that a pen doesn't.
- Comment the *why*, not the *what*. Print visible output.
- Expect CPU-bound code to run ~25x slower than native (user space is an emulated aarch64 CPU). Teach with small inputs; don't benchmark.
- Browsers need WebAssembly JSPI: Chrome/Edge 137+, Firefox 153+, Safari 27+. Others get a clear message in the terminal header; the editor still works.
- First load pulls ~5 MiB of kernel plus the image parts the run touches (Python's first run reads ~12 MiB more). Say so in the lesson if the audience is on slow links.

## Data format

The page carries a `#pen-data` JSON block:

```json
{
  "title": "…",
  "description": "…",
  "run": "python3 main.py",
  "open": "main.py",
  "image": "images/pen-v1/pen-v1.json",
  "runtime": "https://cdn.jsdelivr.net/gh/tonylampada/run-in-linux@v0.1.0",
  "files": { "LESSON.md": "…", "main.py": "…", "textstats/__init__.py": "…" },
  "steps": [{ "title": "The bug", "note": "…", "files": { "stack.c": "…" } }]
}
```

`open`, `image` and `runtime` are optional (defaults above). `lesson_md`, if given to the generator, becomes `files["LESSON.md"]`.

## Licenses

The page and generator are MIT. unkernel's SDK is MIT; `unkernel.wasm` contains Linux and busybox (GPL-2.0), loaded as a separate file from jsDelivr, with source at github.com/pithings/unkernel. The image holds Alpine packages under their own licenses (Python PSF, Lua MIT, tcc LGPL-2.1, musl MIT).
