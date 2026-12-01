---
name: Static codepen
description: Create a didactic, interactive multi-file static-pen page (file tree, editor tabs, live preview) for code you wrote and publish it to a shareable URL (here.now or GitHub Pages).
---

# Static codepen

Build one self-contained HTML page that looks like a tiny CodePen: a **file tree**, **editor tabs**, a live preview, a console, and a lesson panel. Then publish it and return the URL.

Use this when you wrote (or are about to write) example code and want a shareable, interactive walkthrough — not when the user only wants a gist, a repo, or a static doc.

## Helpers

This skill ships with three files next to this `SKILL.md`:

- `new-pen.py` — instantiate a pen (the template is **embedded**, so this script is enough on its own)
- `template.html` — the page shell; use `--template` if you are iterating on it
- `publish.sh` — publish a folder and print the URL

If those files are already in the same directory as this skill, use them. If you only have this `SKILL.md` (some skill stores drop helpers), copy `new-pen.py` and `publish.sh` from the [claudegoodies static-codepen folder](https://github.com/tonylampada/claudegoodies) (or save them from a checkout). `new-pen.py` does not need `template.html` unless you pass `--template`.

## Workflow

1. Create a directory of files, with `index.html` as the entry. It must **explicitly** reference the others (`<link href="styles.css">`, `<script type="module" src="main.jsx">`). JS modules import each other with relative paths (`import { useDebounce } from './hooks/useDebounce.js'`). Bare specifiers (`react`) go in a visible `<script type="importmap">` in `index.html` or in an `importmap.json` file — never rely on hidden injection. CDN URLs are fine; no build step.
2. Write a short lesson (`LESSON.md` in the dir, or `--lesson lesson.md`): what the idea is, how to play with the preview, what to notice. Mention the import map if you use one.
3. Optional steps: a `--steps-dir` whose *immediate* subfolders are steps, sorted by name. A leading `NN-` is stripped for the title. Put `{title, note}` in `step.json` / `_step.json` / `meta.json` (not added as a pen file). Other files in the subfolder **override** the base set (diff-friendly: only the files that change).
4. Instantiate:

       python3 new-pen.py --title "..." --description "..." \\
         --dir ./src --steps-dir ./steps --lesson src/LESSON.md \\
         -o out/index.html

   `--data pen.json` also works (object with `title`, `description`, `lesson_md`, `files`, `entry`, `steps`). `--entry` defaults to `index.html`. Legacy `--html` / `--css` / `--js` still synthesize a tiny file set.
5. Open `out/index.html`, click through the file tree and steps, confirm the preview and console, then **Reset**.
6. Publish (URL on stdout, logs on stderr):

       bash publish.sh out/ --title "..."
       bash publish.sh out/ --slug existing-slug    # update a here.now site
       bash publish.sh out/ --dry-run
       bash publish.sh out/ --target gh-pages --repo owner/repo --slug my-pen
       bash publish.sh out/ --target local

7. Return the URL. If you published to here.now without an API key, say the link expires in 24 hours.

## Publishing

**here.now** is the default. Documented flow ([docs](https://here.now/docs), [skill](https://here.now/skill.md), [OpenAPI](https://here.now/openapi.json)): `POST /api/v1/publish` with a `files` array, `PUT` each file to the returned presigned URL, then `POST` the `finalizeUrl`. Official installer: `npx skills add heredotnow/skill --skill here-now -g`. Auth: `$HERENOW_API_KEY`, else `~/.herenow/credentials` (one line, the key). No key → anonymous site, 24h expiry. Update with `--slug`. If `https://here.now` times out, pass `--base-url https://api.here.now`. Pass `--client` as the agent platform name (`claude-code`, `grok-bot`, …). Never print the API key or claim token.

**GitHub Pages:** `--target gh-pages --repo owner/repo --slug dest` prints `https://owner.github.io/repo/dest/`. **local:** prints `file://.../index.html`. Use `--dry-run` first if you are only testing.

## Didactic conventions

- One concept per pen; one change per step. Put the complete solution in the base files; start the reader at step 1.
- Everything the example depends on must be **visible in the files** (import map, imports, script and link tags). The preview is tooling: it resolves local files in the browser and transpiles JSX/TS with Babel standalone. It does not inject React or Babel into the reader's files. A short footer on the page says this.
- Comment the *why*, not the *what*. Prefer visible output (DOM plus `console.log`).
- No frameworks unless the lesson *is* the framework. The preview iframe is sandboxed (`allow-scripts` only): no parent access, cookies, or `localStorage`.
- The reader can edit any file, **Run** (Cmd/Ctrl+Enter), **Reset** to the original, and **Share** a URL whose hash stores the edited files. Ship the canonical lesson in `#pen-data`, not only in the hash.

## Data format

The generated page carries a `#pen-data` JSON block:

```json
{
  "title": "…",
  "description": "…",
  "lesson_md": "markdown…",
  "entry": "index.html",
  "files": { "index.html": "…", "main.jsx": "…", "hooks/useDebounce.js": "…" },
  "steps": [{ "title": "useState", "note": "…", "files": { "App.jsx": "…" } }]
}
```

If `lesson_md` is empty and `files` contains `LESSON.md`, that file is rendered in the lesson panel.
