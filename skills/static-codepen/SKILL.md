---
name: Static codepen
description: Build an interactive, shareable walkthrough of web code (HTML, CSS, JS, JSX/TS) you wrote: a tiny CodePen with file tree, editor tabs, rendered LESSON.md, live preview and console, as one self-contained HTML file any static host serves. For lessons that need a shell, compiler or non-JS language, use static-devbox.
---

# Static codepen

One self-contained HTML page that looks like a tiny CodePen: a full-height **file tree**, **editor tabs**, a live preview and a console.

## Helpers

Next to this `SKILL.md`:

- `new-pen.py` — instantiate a pen; the template is embedded, so the script stands alone. `--help` lists every flag.
- `template.html` — the page shell; pass `--template` to iterate on it.

If you only have this `SKILL.md`, get `new-pen.py` from the [claudegoodies static-codepen folder](https://github.com/tonylampada/claudegoodies).

## Workflow

1. Create a directory of files with `index.html` as the entry. It references the others **explicitly** (`<link href="styles.css">`, `<script type="module" src="main.jsx">`). Modules import each other by relative path (`import { useDebounce } from './hooks/useDebounce.js'`). Bare specifiers (`react`) go in a visible `<script type="importmap">` in `index.html` or an `importmap.json` file. CDN URLs are fine; there is no build step.
2. Write `LESSON.md` in that directory (or pass `--lesson lesson.md`): the idea, how to play with the preview, what to notice, and the import map if you use one. It opens as the first tab, rendered full width, with a Rendered / Source toggle; any other `.md` file renders the same way.
3. Optional steps: `--steps-dir`, whose *immediate* subfolders are steps sorted by name; a leading `NN-` is stripped for the title. Put `{title, note}` in `step.json` (or `_step.json` / `meta.json`); the note shows in a banner under the step buttons. Other files **override** the base set, so a step holds only the files it changes.
4. Instantiate:

       python3 new-pen.py --title "..." --description "..." \
         --dir ./src --steps-dir ./steps --lesson src/LESSON.md \
         -o out/index.html

5. Open `out/index.html`. Done when: `LESSON.md` is the active rendered tab, every file and step opens, the preview and console show the expected output, and **Reset** restores the files.
6. Hand over `out/index.html`: one static file, servable by any static host.

## Didactic conventions

- One concept per pen; one change per step. Put the complete solution in the base files and start the reader at step 1.
- Everything the example depends on is **visible in the files** (import map, imports, script and link tags). The preview only resolves local files and transpiles JSX/TS with Babel standalone; a page footer says so.
- Comment the *why*, not the *what*. Prefer visible output (DOM plus `console.log`).
- Use plain HTML/CSS/JS; bring in a framework when the lesson *is* the framework. The preview iframe is sandboxed (`allow-scripts` only): no parent access, cookies or `localStorage`.
- The reader edits any file, **Run**s (Cmd/Ctrl+Enter), **Reset**s, and **Share**s a URL whose hash stores the edits. The canonical files ship in `#pen-data`.
