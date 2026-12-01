#!/usr/bin/env python3
"""Instantiate a self-contained multi-file static-pen HTML page."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PLACEHOLDER_RE = re.compile(
    r'<script type="application/json" id="pen-data">.*?</script>',
    re.DOTALL | re.IGNORECASE,
)
STEP_META = {"step.json", "_step.json", "meta.json"}
SKIP_NAMES = {".DS_Store"}


def json_for_script(obj) -> str:
    s = json.dumps(obj, ensure_ascii=False, indent=2)
    return (
        s.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def esc_html(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def inject(template: str, data: dict) -> str:
    block = (
        '<script type="application/json" id="pen-data">\n'
        + json_for_script(data)
        + "\n  </script>"
    )
    if not PLACEHOLDER_RE.search(template):
        sys.exit("error: template is missing the #pen-data JSON script block")
    html = PLACEHOLDER_RE.sub(lambda _m: block, template, count=1)
    title = data.get("title") or "Static pen"
    html = re.sub(
        r"<title>[^<]*</title>",
        f"<title>{esc_html(title)}</title>",
        html,
        count=1,
        flags=re.IGNORECASE,
    )
    return html


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def iter_files(root: Path):
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root)
        if any(part.startswith(".") for part in rel.parts):
            continue
        if p.name in SKIP_NAMES:
            continue
        yield p, rel.as_posix()


def load_dir(root: Path) -> dict[str, str]:
    if not root.is_dir():
        sys.exit(f"error: not a directory: {root}")
    files = {}
    for p, rel in iter_files(root):
        files[rel] = read_text(p)
    if not files:
        sys.exit(f"error: no files found in {root}")
    return files


def title_from_dirname(name: str) -> str:
    return re.sub(r"^\d+[-_]\s*", "", name).replace("-", " ").replace("_", " ")


def load_steps_dir(root: Path) -> list:
    if not root.is_dir():
        sys.exit(f"error: not a directory: {root}")
    steps = []
    for child in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")):
        meta = {"title": title_from_dirname(child.name), "note": "", "files": {}}
        for p, rel in iter_files(child):
            if p.name in STEP_META and "/" not in rel:
                extra = json.loads(read_text(p))
                if not isinstance(extra, dict):
                    sys.exit(f"error: {p} must be a JSON object")
                if extra.get("title"):
                    meta["title"] = extra["title"]
                if extra.get("note") is not None:
                    meta["note"] = extra["note"]
                continue
            meta["files"][rel] = read_text(p)
        steps.append(meta)
    return steps


def wrap_legacy(html: str | None, css: str | None, js: str | None) -> dict[str, str]:
    files: dict[str, str] = {}
    if css:
        files["styles.css"] = css
    if js:
        files["main.js"] = js
    if html and re.search(r"<html", html, re.I):
        files["index.html"] = html
    elif html:
        links = '<link rel="stylesheet" href="styles.css">\n' if css else ""
        script = '<script type="module" src="main.js"></script>\n' if js else ""
        files["index.html"] = (
            "<!DOCTYPE html>\n<html>\n<head>\n<meta charset=\"utf-8\">\n"
            + links
            + "</head>\n<body>\n"
            + html
            + "\n"
            + script
            + "</body>\n</html>\n"
        )
    else:
        links = '<link rel="stylesheet" href="styles.css">\n' if css else ""
        script = '<script type="module" src="main.js"></script>\n' if js else ""
        files["index.html"] = (
            "<!DOCTYPE html>\n<html>\n<head>\n<meta charset=\"utf-8\">\n"
            + links
            + "</head>\n<body>\n"
            + script
            + "</body>\n</html>\n"
        )
    return files


def build_data(args) -> dict:
    if args.data:
        data = json.loads(read_text(Path(args.data)))
        if not isinstance(data, dict):
            sys.exit("error: --data must be a JSON object")
    else:
        data = {}

    if args.dir:
        data["files"] = load_dir(Path(args.dir))
    elif args.html or args.css or args.js:
        data["files"] = wrap_legacy(
            read_text(Path(args.html)) if args.html else None,
            read_text(Path(args.css)) if args.css else None,
            read_text(Path(args.js)) if args.js else None,
        )

    if args.steps_dir:
        data["steps"] = load_steps_dir(Path(args.steps_dir))
    elif args.steps:
        raw = json.loads(read_text(Path(args.steps)))
        if not isinstance(raw, list):
            sys.exit("error: --steps must be a JSON array")
        data["steps"] = raw

    if args.lesson:
        data["lesson_md"] = read_text(Path(args.lesson))
    if args.title:
        data["title"] = args.title
    if args.description is not None:
        data["description"] = args.description
    if args.entry:
        data["entry"] = args.entry

    data.setdefault("title", "Untitled pen")
    data.setdefault("description", "")
    data.setdefault("lesson_md", "")
    data.setdefault("entry", "index.html")
    data.setdefault("files", {})
    if not data["files"]:
        sys.exit("error: no files; pass --dir, --data, or --html/--css/--js")
    # lesson_md, if given, becomes a normal LESSON.md file (UI has no separate lesson panel).
    if data.get("lesson_md"):
        data["files"]["LESSON.md"] = data["lesson_md"]
    return data


def main() -> None:
    p = argparse.ArgumentParser(description="Create a self-contained multi-file static-pen HTML page.")
    p.add_argument("--title", help="Pen title")
    p.add_argument("--description", help="One-line subtitle")
    p.add_argument("--dir", help="Directory of pen files (paths relative to this dir)")
    p.add_argument("--steps-dir", dest="steps_dir", help="Directory of step subfolders")
    p.add_argument("--lesson", help="Path to a markdown lesson")
    p.add_argument("--entry", help="Entry file (default: index.html)")
    p.add_argument("--html", help="Legacy: HTML snippet or document")
    p.add_argument("--css", help="Legacy: CSS file → styles.css")
    p.add_argument("--js", help="Legacy: JS file → main.js")
    p.add_argument("--steps", help="Legacy: steps.json array")
    p.add_argument("--data", help="Complete pen.json; other flags override fields")
    p.add_argument("-o", "--output", required=True, help="Output HTML path")
    p.add_argument("--template", help="Use this template file instead of the embedded one")
    args = p.parse_args()
    if not args.data and not args.dir and not (args.html or args.css or args.js):
        p.error("provide --dir, --data, or --html/--css/--js")
    data = build_data(args)
    template = read_text(Path(args.template)) if args.template else TEMPLATE
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(inject(template, data), encoding="utf-8")
    print(out.resolve())


# Embedded copy of template.html so this file is enough on its own.
# Prefer --template if you are iterating on the standalone file.
TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>Static pen</title>
  <style>
    :root {
      --bg: #eef1f4;
      --surface: #fff;
      --ink: #1c2128;
      --muted: #5b6570;
      --line: #d5dbe3;
      --accent: #0f766e;
      --accent-ink: #fff;
      --warn: #b45309;
      --err: #be123c;
      --ok: #047857;
      --console-bg: #16181d;
      --console-ink: #d9dee6;
      --log: #93c5fd;
      --code-bg: #f1f5f9;
      --tree-w: 220px;
      --shadow: 0 1px 2px rgba(16,18,22,.05), 0 8px 28px rgba(16,18,22,.07);
      --radius: 12px;
      --sans: ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
      --mono: ui-monospace, "SF Mono", Menlo, Consolas, monospace;
    }
    [data-theme="dark"] {
      --bg: #0f1115;
      --surface: #181b21;
      --ink: #eef1f5;
      --muted: #9aa3ad;
      --line: #2a2f38;
      --accent: #2dd4bf;
      --accent-ink: #042f2e;
      --warn: #fbbf24;
      --err: #fb7185;
      --ok: #34d399;
      --console-bg: #0b0d10;
      --console-ink: #d9dee6;
      --log: #7dd3fc;
      --code-bg: #10141a;
      --shadow: 0 1px 2px rgba(0,0,0,.3), 0 8px 28px rgba(0,0,0,.35);
    }
    * { box-sizing: border-box; }
    html, body { height: 100%; margin: 0; }
    body {
      font: 15px/1.45 var(--sans);
      color: var(--ink);
      background: var(--bg);
      display: flex;
      flex-direction: column;
      height: 100%;
      min-height: 100dvh;
      overflow: hidden;
    }
    button, textarea, .cm-editor { font: inherit; }
    button {
      appearance: none;
      border: 1px solid var(--line);
      background: var(--surface);
      color: var(--ink);
      border-radius: 9px;
      padding: .4rem .7rem;
      min-height: 36px;
      cursor: pointer;
    }
    button:hover { border-color: var(--accent); }
    button:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
    button.primary { background: var(--accent); color: var(--accent-ink); border-color: transparent; font-weight: 600; }
    button.active { border-color: var(--accent); box-shadow: inset 0 0 0 1px var(--accent); }
    button.ghost { background: transparent; }
    button.icon { min-width: 28px; min-height: 28px; padding: 0 .35rem; font-size: .9rem; }
    .top {
      display: flex;
      flex-wrap: wrap;
      gap: .55rem .8rem;
      align-items: center;
      padding: .55rem .8rem;
      background: var(--surface);
      border-bottom: 1px solid var(--line);
    }
    .brand { flex: 1 1 160px; min-width: 0; }
    .brand h1 { font-size: 1.05rem; margin: 0; letter-spacing: -.02em; }
    .brand p { margin: .1rem 0 0; color: var(--muted); font-size: .85rem; }
    .steps { display: flex; flex-wrap: wrap; gap: .35rem; }
    .actions { display: flex; flex-wrap: wrap; gap: .35rem; margin-left: auto; }
    .workspace {
      flex: 1;
      display: grid;
      grid-template-columns: var(--tree-w) minmax(0, 1.1fr) minmax(0, 1fr);
      grid-template-rows: 1fr minmax(110px, 24%);
      gap: .55rem;
      padding: .55rem;
      min-height: 0;
    }
    .panel {
      background: var(--surface);
      border: 1px solid var(--line);
      border-radius: var(--radius);
      box-shadow: var(--shadow);
      min-width: 0;
      min-height: 0;
      display: flex;
      flex-direction: column;
      overflow: hidden;
    }
    .col-files { grid-column: 1; grid-row: 1 / span 2; }
    .editors { grid-column: 2; grid-row: 1 / span 2; }
    .preview { grid-column: 3; grid-row: 1; }
    .console { grid-column: 3; grid-row: 2; }
    .panel-hd {
      display: flex;
      align-items: center;
      gap: .35rem;
      padding: .35rem .5rem;
      border-bottom: 1px solid var(--line);
      font-size: .75rem;
      font-weight: 650;
      letter-spacing: .04em;
      text-transform: uppercase;
      color: var(--muted);
    }
    .panel-hd .grow { flex: 1; }
    .tree {
      flex: 1 1 auto;
      overflow: auto;
      padding: .35rem .25rem .6rem;
      font: 13px/1.4 var(--mono);
      min-height: 0;
    }
    .tree button {
      display: flex;
      width: 100%;
      text-align: left;
      border: 0;
      background: transparent;
      border-radius: 6px;
      min-height: 28px;
      padding: .2rem .4rem .2rem calc(.4rem + var(--d, 0) * 12px);
      font: inherit;
      color: var(--ink);
    }
    .tree button:hover { background: var(--code-bg); }
    .tree button.active { background: var(--code-bg); color: var(--accent); }
    .tree .dir { color: var(--muted); font-weight: 650; padding: .25rem .4rem .1rem calc(.4rem + var(--d, 0) * 12px); }
    .tree .entry-mark { color: var(--muted); font-size: .75em; margin-left: .3rem; }
    .tabs {
      display: flex;
      flex-wrap: nowrap;
      gap: 0;
      overflow-x: auto;
      min-height: 34px;
    }
    .tab {
      display: flex;
      align-items: center;
      gap: .25rem;
      border: 0;
      border-right: 1px solid var(--line);
      border-radius: 0;
      min-height: 34px;
      padding: .2rem .35rem .2rem .6rem;
      background: transparent;
      text-transform: none;
      letter-spacing: 0;
      font: 12.5px/1.2 var(--mono);
      white-space: nowrap;
    }
    .tab.active { background: var(--code-bg); color: var(--ink); }
    .tab .x { border: 0; background: transparent; min-height: 22px; min-width: 22px; padding: 0; color: var(--muted); }
    .body { flex: 1; min-height: 0; position: relative; }
    .ed { position: absolute; inset: 0; display: none; }
    .ed.on { display: block; }
    .ed-md.on { display: flex; flex-direction: column; }
    .md-bar {
      display: flex;
      align-items: center;
      justify-content: flex-end;
      gap: .3rem;
      padding: .25rem .45rem;
      border-bottom: 1px solid var(--line);
      flex: 0 0 auto;
    }
    .md-bar button { min-height: 28px; padding: .15rem .55rem; font-size: .75rem; font-weight: 650; }
    .md-preview {
      flex: 1;
      min-height: 0;
      overflow: auto;
      padding: 1.15rem 1.4rem 2rem;
      font-size: 1.02rem;
      line-height: 1.65;
    }
    .md-source { flex: 1; min-height: 0; display: none; height: auto; }
    .ed-md.source .md-preview { display: none; }
    .ed-md.source .md-source { display: block; height: auto; }
    .ed textarea, .cm-wrap { width: 100%; height: 100%; }
    .ed textarea {
      border: 0;
      resize: none;
      padding: .7rem .8rem;
      background: transparent;
      color: var(--ink);
      font: 13px/1.5 var(--mono);
      tab-size: 2;
    }
    .cm-wrap { overflow: hidden; height: 100%; }
    .cm-wrap .cm-editor { height: 100%; background: transparent; }
    .cm-wrap .cm-scroller { font: 13px/1.5 var(--mono); }
    iframe { width: 100%; height: 100%; border: 0; background: #fff; }
    [data-theme="dark"] iframe { background: #0b0d10; }
    .log {
      flex: 1;
      margin: 0;
      padding: .5rem .7rem;
      overflow: auto;
      background: var(--console-bg);
      color: var(--console-ink);
      font: 12px/1.45 var(--mono);
      white-space: pre-wrap;
      word-break: break-word;
    }
    .log .log { color: var(--log); }
    .log .warn { color: var(--warn); }
    .log .error { color: var(--err); }
    .log .info { color: var(--ok); }
    .note {
      margin: 0 0 .7rem;
      padding: .55rem .65rem;
      border-left: 3px solid var(--accent);
      background: var(--code-bg);
      border-radius: 0 8px 8px 0;
      font-size: .9rem;
    }
    .prose h1, .prose h2, .prose h3 { line-height: 1.25; margin: 1.15em 0 .45em; letter-spacing: -.02em; }
    .prose h1 { font-size: 1.55rem; margin-top: 0; }
    .prose h2 { font-size: 1.22rem; }
    .prose h3 { font-size: 1.05rem; }
    .prose p, .prose ul, .prose ol { margin: 0 0 .8em; }
    .prose ul, .prose ol { padding-left: 1.25em; }
    .prose code { font: 85%/1.4 var(--mono); background: var(--code-bg); padding: .1em .35em; border-radius: 4px; }
    .prose pre { background: var(--console-bg); color: var(--console-ink); padding: .75rem .85rem; border-radius: 8px; overflow: auto; }
    .prose pre code { background: none; color: inherit; padding: 0; }
    .prose a { color: var(--accent); }
    .step-banner {
      display: flex;
      align-items: baseline;
      gap: .45rem 1rem;
      padding: .4rem .8rem;
      background: var(--surface);
      border-bottom: 1px solid var(--line);
      flex: 0 0 auto;
    }
    .step-banner[hidden] { display: none; }
    .step-banner-kicker {
      flex: 0 0 auto;
      font-size: .72rem;
      font-weight: 700;
      letter-spacing: .04em;
      text-transform: uppercase;
      color: var(--accent);
    }
    .step-banner p { margin: 0; font-size: .9rem; line-height: 1.4; }
    .footer {
      padding: .3rem .8rem .4rem;
      font-size: .78rem;
      color: var(--muted);
      flex: 0 0 auto;
    }
    .toast {
      position: fixed; right: 1rem; bottom: 1rem;
      background: var(--ink); color: var(--bg);
      padding: .5rem .75rem; border-radius: 8px;
      font-size: .85rem; opacity: 0; pointer-events: none;
      transition: opacity .2s;
    }
    .toast.on { opacity: 1; }
    .auto { display: flex; align-items: center; gap: .35rem; font-weight: 600; text-transform: none; letter-spacing: 0; color: var(--ink); cursor: pointer; }
    .auto input { accent-color: var(--accent); }
    .dirty { color: var(--warn); }
    @media (max-width: 1024px) {
      .top { gap: .35rem .55rem; padding: .4rem .65rem; }
      .brand h1 { font-size: 1rem; }
      .steps button { min-height: 32px; padding: .25rem .5rem; font-size: .85rem; }
    }
    /* iPad landscape (1024) stays 3-column so the markdown tab keeps full editor height. */
    @media (max-width: 900px) {
      .workspace {
        grid-template-columns: 200px minmax(0, 1fr);
        grid-template-rows: minmax(200px, 1fr) minmax(200px, 1fr) minmax(100px, 22%);
      }
      .col-files { grid-column: 1; grid-row: 1 / span 3; }
      .editors { grid-column: 2; grid-row: 1; }
      .preview { grid-column: 2; grid-row: 2; }
      .console { grid-column: 2; grid-row: 3; }
    }
    @media (max-width: 720px) {
      .workspace { display: flex; flex-direction: column; overflow: auto; }
      .col-files { min-height: 160px; max-height: 36vh; }
      .editors, .preview { min-height: 240px; }
      .console { min-height: 130px; }
      body { overflow: auto; }
    }
    @media (max-height: 800px) {
      .workspace { padding: .4rem; gap: .4rem; }
      .footer { padding: .2rem .7rem .3rem; font-size: .72rem; }
    }
    @media (max-height: 800px) and (min-width: 901px) {
      .workspace { grid-template-rows: 1fr minmax(90px, 20%); }
    }
  </style>
</head>
<body>
  <header class="top">
    <div class="brand">
      <h1 id="title">Static pen</h1>
      <p id="desc"></p>
    </div>
    <nav class="steps" id="steps" hidden></nav>
    <div class="actions">
      <label class="auto"><input type="checkbox" id="autorun" checked> Auto</label>
      <button type="button" class="primary" id="run">Run</button>
      <button type="button" id="reset">Reset</button>
      <button type="button" class="ghost" id="share">Share</button>
      <button type="button" class="ghost" id="theme" aria-label="Toggle theme">Theme</button>
    </div>
  </header>
  <div class="step-banner" id="step-banner" hidden>
    <span class="step-banner-kicker" id="step-banner-kicker"></span>
    <p id="step-banner-note"></p>
  </div>
  <main class="workspace">
    <section class="panel col-files">
      <div class="panel-hd"><span class="grow">Files</span><span id="dirty" hidden class="dirty">edited</span></div>
      <nav class="tree" id="tree" aria-label="Project files"></nav>
    </section>
    <section class="panel editors">
      <div class="panel-hd">
        <div class="tabs" id="tabs" role="tablist"></div>
        <span class="grow"></span>
        <span id="editor-status"></span>
      </div>
      <div class="body" id="ed-host"></div>
    </section>
    <section class="panel preview">
      <div class="panel-hd"><span class="grow">Preview</span><span id="preview-status">idle</span></div>
      <div class="body">
        <iframe id="preview" sandbox="allow-scripts allow-forms allow-modals allow-pointer-lock" title="Live preview"></iframe>
      </div>
    </section>
    <section class="panel console">
      <div class="panel-hd"><span class="grow">Console</span><button type="button" class="ghost" id="clear-console">Clear</button></div>
      <pre class="log" id="log"></pre>
    </section>
  </main>
  <p class="footer" id="footer">Preview tooling: local files are resolved in the browser (blob URLs). JSX/TS is transpiled with Babel standalone. Your files are not modified.</p>
  <div class="toast" id="toast" role="status"></div>

  <script type="application/json" id="pen-data">
  {
    "title": "Untitled pen",
    "description": "",
    "entry": "index.html",
    "files": {
      "LESSON.md": "Add files with `new-pen.py --dir` or edit this `pen-data` block.\n",
      "index.html": "<!DOCTYPE html>\n<html>\n<head>\n  <meta charset=\"utf-8\">\n  <link rel=\"stylesheet\" href=\"styles.css\">\n</head>\n<body>\n  <h1>Hello</h1>\n  <script type=\"module\" src=\"main.js\">\u003c/script>\n</body>\n</html>\n",
      "styles.css": "body { font-family: system-ui, sans-serif; padding: 1.2rem; }\n",
      "main.js": "console.log('ready');\n"
    }
  }
  </script>

  <script>
  (function () {
    const PRELUDE = "(function(){function s(t,a){try{parent.postMessage({source:'static-pen',type:t,args:a},'*')}catch(e){}}function f(x){try{return typeof x==='string'?x:JSON.stringify(x)}catch(e){return String(x)}}function w(l){return function(){s(l,[].map.call(arguments,f))}};console.log=w('log');console.info=w('info');console.warn=w('warn');console.error=w('error');window.addEventListener('error',function(e){s('error',[e.message+' ('+(e.filename||'')+':'+e.lineno+')'])});window.addEventListener('unhandledrejection',function(e){s('error',['Unhandled: '+e.reason])});})();";
    const BABEL_SRC = "https://cdn.jsdelivr.net/npm/@babel/standalone@7.28.5/babel.min.js";
    const JS_EXT = /\.(js|mjs|cjs|jsx|ts|tsx)$/i;
    const CODE_EXT = /\.(jsx|tsx|ts)$/i;

    const raw = document.getElementById("pen-data").textContent;
    let data;
    try { data = JSON.parse(raw); }
    catch (e) {
      document.body.innerHTML = "<p style='padding:2rem'>Could not parse <code>pen-data</code>: " + e.message + "</p>";
      return;
    }

    const $ = (id) => document.getElementById(id);
    const originalFiles = Object.assign({}, data.files || {});
    if (data.lesson_md && String(data.lesson_md) && originalFiles["LESSON.md"] == null) {
      originalFiles["LESSON.md"] = data.lesson_md;
    }
    const entry = data.entry || "index.html";
    const steps = Array.isArray(data.steps) ? data.steps : [];
    const title = data.title || "Static pen";
    const description = data.description || "";

    let currentStep = steps.length ? 0 : -1;
    let files = {};
    let openFile = entry;
    let openTabs = [entry];
    let editors = {};
    let cmApi = null;
    let applying = false;
    let dirty = false;
    let runTimer = 0;
    let toastTimer = 0;
    let pageErrors = [];
    let babelReady = null;

    function originals(stepIdx) {
      const base = Object.assign({}, originalFiles);
      if (stepIdx >= 0 && steps[stepIdx] && steps[stepIdx].files) {
        Object.assign(base, steps[stepIdx].files);
      }
      return base;
    }

    function toast(msg) {
      $("toast").textContent = msg;
      $("toast").classList.add("on");
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => $("toast").classList.remove("on"), 1800);
    }

    function esc(s) {
      return String(s).replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
    }

    function inlineMd(s) {
      return esc(s)
        .replace(/`([^`]+)`/g, "<code>$1</code>")
        .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
        .replace(/\*([^*]+)\*/g, "<em>$1</em>")
        .replace(/\[([^\]]+)\]\((https?:[^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
    }

    function renderMd(src) {
      const lines = String(src || "").replace(/\r\n/g, "\n").split("\n");
      let out = "", i = 0, para = [];
      const flush = () => { if (para.length) { out += "<p>" + inlineMd(para.join(" ")) + "</p>"; para = []; } };
      while (i < lines.length) {
        const line = lines[i];
        if (line.startsWith("```")) {
          flush();
          const buf = [];
          i++;
          while (i < lines.length && !lines[i].startsWith("```")) buf.push(lines[i++]);
          i++;
          out += "<pre><code>" + esc(buf.join("\n")) + "</code></pre>";
          continue;
        }
        const h = line.match(/^(#{1,3})\s+(.*)$/);
        if (h) { flush(); const n = h[1].length; out += "<h" + n + ">" + inlineMd(h[2]) + "</h" + n + ">"; i++; continue; }
        if (/^[-*]\s+/.test(line)) {
          flush(); out += "<ul>";
          while (i < lines.length && /^[-*]\s+/.test(lines[i])) { out += "<li>" + inlineMd(lines[i].replace(/^[-*]\s+/, "")) + "</li>"; i++; }
          out += "</ul>"; continue;
        }
        if (/^\d+\.\s+/.test(line)) {
          flush(); out += "<ol>";
          while (i < lines.length && /^\d+\.\s+/.test(lines[i])) { out += "<li>" + inlineMd(lines[i].replace(/^\d+\.\s+/, "")) + "</li>"; i++; }
          out += "</ol>"; continue;
        }
        if (!line.trim()) { flush(); i++; continue; }
        para.push(line.trim()); i++;
      }
      flush();
      return out;
    }

    function appendLog(level, args) {
      const line = document.createElement("div");
      line.className = level;
      line.textContent = args.join(" ");
      $("log").appendChild(line);
      $("log").scrollTop = $("log").scrollHeight;
      if (level === "error") {
        pageErrors.push(args.join(" "));
        document.documentElement.dataset.penErrors = pageErrors.join(" | ");
      }
    }
    function clearLog() { $("log").textContent = ""; }

    function b64urlEncode(bytes) {
      let bin = "";
      const u8 = new Uint8Array(bytes);
      for (let i = 0; i < u8.length; i++) bin += String.fromCharCode(u8[i]);
      return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
    }
    function b64urlDecode(s) {
      s = s.replace(/-/g, "+").replace(/_/g, "/");
      while (s.length % 4) s += "=";
      const bin = atob(s);
      const out = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
      return out;
    }
    async function encodeShare(obj) {
      const rawBytes = new TextEncoder().encode(JSON.stringify(obj));
      try {
        const gz = await new Response(new Blob([rawBytes]).stream().pipeThrough(new CompressionStream("gzip"))).arrayBuffer();
        return "g" + b64urlEncode(gz);
      } catch (e) {
        return "r" + b64urlEncode(rawBytes);
      }
    }
    async function decodeShare(token) {
      const kind = token[0];
      const bytes = b64urlDecode(token.slice(1));
      let rawBytes = bytes;
      if (kind === "g") {
        rawBytes = new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer());
      }
      return JSON.parse(new TextDecoder().decode(rawBytes));
    }

    function posixJoin(fromFile, spec) {
      const base = fromFile.includes("/") ? fromFile.slice(0, fromFile.lastIndexOf("/") + 1) : "";
      const parts = (base + spec).split("/");
      const out = [];
      for (const p of parts) {
        if (p === "" || p === ".") continue;
        if (p === "..") { if (out.length) out.pop(); }
        else out.push(p);
      }
      return out.join("/");
    }

    function isExternal(url) {
      return /^(https?:|data:|blob:|mailto:|javascript:|\/\/|#)/i.test(url);
    }

    function penKey(path) {
      return "pen/" + path.replace(/^\.\//, "");
    }

    function mimeFor(path) {
      const ext = (path.split(".").pop() || "").toLowerCase();
      return ({
        html: "text/html;charset=utf-8", htm: "text/html;charset=utf-8",
        css: "text/css;charset=utf-8",
        js: "text/javascript;charset=utf-8", mjs: "text/javascript;charset=utf-8", cjs: "text/javascript;charset=utf-8",
        jsx: "text/javascript;charset=utf-8", ts: "text/javascript;charset=utf-8", tsx: "text/javascript;charset=utf-8",
        json: "application/json;charset=utf-8",
        svg: "image/svg+xml",
        md: "text/plain;charset=utf-8", txt: "text/plain;charset=utf-8",
        map: "application/json;charset=utf-8"
      })[ext] || "text/plain;charset=utf-8";
    }

    function safeJson(obj) {
      return JSON.stringify(obj).replace(/</g, "\\u003c").replace(/>/g, "\\u003e").replace(/&/g, "\\u0026");
    }

    const BOOTSTRAP = "(function () {\n  var bundle = JSON.parse(document.getElementById(\"__pen-bundle\").textContent);\n  var files = bundle.files;\n  var entry = bundle.entry;\n  var prelude = bundle.prelude;\n  var blobs = {};\n\n  function isExternal(url) {\n    return /^(https?:|data:|blob:|mailto:|javascript:|\\/\\/|#)/i.test(url);\n  }\n  function join(from, spec) {\n    var base = from.indexOf(\"/\") >= 0 ? from.slice(0, from.lastIndexOf(\"/\") + 1) : \"\";\n    var parts = (base + spec).split(\"/\");\n    out = [];\n    for (var i = 0; i < parts.length; i++) {\n      var x = parts[i];\n      if (!x || x === \".\") continue;\n      if (x === \"..\") { if (out.length) out.pop(); }\n      else out.push(x);\n    }\n    return out.join(\"/\");\n  }\n  function blobOf(text, mime) {\n    return URL.createObjectURL(new Blob([text], { type: mime }));\n  }\n  Object.keys(files).forEach(function (p) {\n    if (/\\.css$/i.test(p)) return;\n    blobs[p] = blobOf(files[p].text, files[p].mime);\n  });\n  Object.keys(files).forEach(function (p) {\n    if (!/\\.css$/i.test(p)) return;\n    var css = files[p].text.replace(/url\\(\\s*(['\"]?)([^'\")]+)\\1\\s*\\)/g, function (m, q, spec) {\n      if (isExternal(spec) || !spec.startsWith(\".\")) return m;\n      var r = join(p, spec);\n      return blobs[r] ? \"url(\" + q + blobs[r] + q + \")\" : m;\n    });\n    blobs[p] = blobOf(css, files[p].mime);\n  });\n  function replaceUrl(url) {\n    if (!url || isExternal(url)) return url;\n    var r = join(entry, url);\n    return blobs[r] || url;\n  }\n  var html = files[entry] ? files[entry].text : \"<!DOCTYPE html><html><body>Missing entry</body></html>\";\n  var userMap = { imports: {} };\n  var mm = html.match(/<script[^>]*type=[\"']importmap[\"'][^>]*>([\\s\\S]*?)<\\/script>/i);\n  if (mm) {\n    try { userMap = JSON.parse(mm[1]) || { imports: {} }; } catch (e) {}\n  }\n  html = html.replace(/<script[^>]*type=[\"']importmap[\"'][^>]*>[\\s\\S]*?<\\/script>/gi, \"\");\n  if (files[\"importmap.json\"]) {\n    try {\n      var extra = JSON.parse(files[\"importmap.json\"].text);\n      userMap = { imports: Object.assign({}, (extra && extra.imports) || extra, userMap.imports || {}) };\n    } catch (e) {}\n  }\n  var penImports = {};\n  Object.keys(blobs).forEach(function (p) {\n    if (/\\.(js|mjs|cjs|jsx|ts|tsx|json)$/i.test(p)) penImports[\"pen/\" + p] = blobs[p];\n  });\n  var merged = { imports: Object.assign({}, penImports, (userMap && userMap.imports) || {}) };\n  html = html.replace(/(\\s(?:href|src)=[\"'])([^\"']+)([\"'])/gi, function (m, pre, url, post) {\n    return pre + replaceUrl(url) + post;\n  });\n  html = html.replace(/<script(\\s[^>]*?)src=([\"'])([^\"']+)\\2([^>]*)>/gi, function (m, pre, q, url, post) {\n    var resolved = replaceUrl(url);\n    var attrs = pre + \" src=\" + q + resolved + q + post;\n    if (/\\.(js|mjs|cjs|jsx|ts|tsx)$/i.test(url) && !/\\btype\\s*=/i.test(attrs)) {\n      attrs = \" type=\\\"module\\\"\" + attrs;\n    }\n    return \"<script\" + attrs + \">\";\n  });\n  if (!/<html/i.test(html)) {\n    html = \"<!DOCTYPE html><html><head><meta charset='utf-8'></head><body>\" + html + \"</body></html>\";\n  }\n  var preludeTag = \"<script>\" + prelude + \"<\\/script>\";\n  var mapTag = \"<script type=\\\"importmap\\\">\" + JSON.stringify(merged) + \"<\\/script>\";\n  if (/<head[^>]*>/i.test(html)) html = html.replace(/<head[^>]*>/i, function (h) { return h + preludeTag + mapTag; });\n  else html = preludeTag + mapTag + html;\n  document.open();\n  document.write(html);\n  document.close();\n})();";

    function loadScript(src) {
      return new Promise((resolve, reject) => {
        const s = document.createElement("script");
        s.src = src;
        s.onload = resolve;
        s.onerror = () => reject(new Error("Failed to load " + src));
        document.head.appendChild(s);
      });
    }

    function ensureBabel() {
      if (window.Babel) return Promise.resolve(window.Babel);
      if (!babelReady) {
        babelReady = loadScript(BABEL_SRC).then(() => {
          if (!window.Babel) throw new Error("Babel standalone did not load");
          return window.Babel;
        });
      }
      return babelReady;
    }

    function transpile(path, source) {
      if (!CODE_EXT.test(path)) return source;
      if (!window.Babel) throw new Error("Babel is required to transpile " + path);
      const ext = path.split(".").pop().toLowerCase();
      const presets = [];
      if (ext === "ts" || ext === "tsx") presets.push(["typescript", { isTSX: ext === "tsx", allExtensions: true }]);
      if (ext === "jsx" || ext === "tsx") presets.push(["react", { runtime: "automatic" }]);
      return window.Babel.transform(source, {
        filename: path,
        presets,
        sourceType: "module",
        retainLines: true
      }).code;
    }

    function rewriteJsImports(code, fromPath, fileSet) {
      function rewriteSpec(spec) {
        if (!spec || isExternal(spec) || !spec.startsWith(".")) return spec;
        let resolved = posixJoin(fromPath, spec);
        if (!fileSet[resolved]) {
          const guesses = [resolved + ".js", resolved + ".jsx", resolved + ".ts", resolved + ".tsx", resolved + "/index.js"];
          const hit = guesses.find((g) => fileSet[g]);
          if (hit) resolved = hit;
        }
        if (!fileSet[resolved]) return spec;
        return penKey(resolved);
      }
      code = code.replace(
        /\b(import|export)(\s+(?:type\s+)?[^'"\n]*?\sfrom\s+|\s+)(['"])(\.\.?\/[^'"]+)\3/g,
        (m, kw, mid, q, spec) => kw + mid + q + rewriteSpec(spec) + q
      );
      code = code.replace(
        /\bimport\s*\(\s*(['"])(\.\.?\/[^'"]+)\1/g,
        (m, q, spec) => "import(" + q + rewriteSpec(spec) + q
      );
      return code;
    }

    function flattenCss(path, fileSet, seen) {
      seen = seen || new Set();
      if (seen.has(path)) return "";
      seen.add(path);
      let css = fileSet[path] || "";
      css = css.replace(/@import\s+(?:url\(\s*)?['"](\.\.?\/[^'"]+)['"]\s*\)?\s*;?/g, (m, spec) => {
        const r = posixJoin(path, spec);
        if (fileSet[r]) return flattenCss(r, fileSet, seen);
        return m;
      });
      return css;
    }

    function rewriteCssUrls(css, fromPath, blobs) {
      return css.replace(/url\(\s*(['"]?)([^'")]+)\1\s*\)/g, (m, q, spec) => {
        if (isExternal(spec)) return m;
        if (!spec.startsWith(".")) return m;
        const r = posixJoin(fromPath, spec);
        if (blobs[r]) return "url(" + q + blobs[r] + q + ")";
        return m;
      });
    }

    function parseImportMap(html) {
      const m = String(html).match(/<script[^>]*type=["']importmap["'][^>]*>([\s\S]*?)<\/script>/i);
      if (!m) return { imports: {} };
      try { return JSON.parse(m[1]) || { imports: {} }; }
      catch (e) { throw new Error("Invalid import map JSON in the entry HTML"); }
    }

    function stripImportMaps(html) {
      return String(html).replace(/<script[^>]*type=["']importmap["'][^>]*>[\s\S]*?<\/script>/gi, "");
    }

    function rewriteHtml(html, blobs, fromPath) {
      function replaceUrl(url) {
        if (!url || isExternal(url)) return url;
        const r = posixJoin(fromPath, url);
        return blobs[r] || url;
      }
      html = html.replace(/(\s(?:href|src)=["'])([^"']+)(["'])/gi, (m, pre, url, post) => pre + replaceUrl(url) + post);
      html = html.replace(/<script(\s[^>]*?)src=(["'])([^"']+)\2([^>]*)>/gi, (m, pre, q, url, post) => {
        const resolved = replaceUrl(url);
        let attrs = pre + " src=" + q + resolved + q + post;
        if (JS_EXT.test(url) && !/\btype\s*=/i.test(attrs)) {
          attrs = " type=\"module\"" + attrs;
        }
        return "<script" + attrs + ">";
      });
      return html;
    }

    async function buildPreview(fileMap) {
      const needsBabel = Object.keys(fileMap).some((p) => CODE_EXT.test(p));
      if (needsBabel) await ensureBabel();

      const processed = {};
      Object.keys(fileMap).forEach((p) => { processed[p] = fileMap[p]; });
      Object.keys(fileMap).forEach((p) => {
        if (CODE_EXT.test(p) || JS_EXT.test(p)) {
          let code = fileMap[p];
          if (CODE_EXT.test(p)) code = transpile(p, code);
          processed[p] = rewriteJsImports(code, p, fileMap);
        }
      });
      const outFiles = {};
      Object.keys(processed).forEach((p) => {
        if (/\.css$/i.test(p)) {
          outFiles[p] = { mime: mimeFor(p), text: flattenCss(p, fileMap) };
        } else {
          outFiles[p] = { mime: mimeFor(p), text: processed[p] };
        }
      });
            const bundle = { entry: entry, files: outFiles, prelude: PRELUDE };
      return '<!DOCTYPE html><html><head><meta charset="utf-8">'
        + '<script type="application/json" id="__pen-bundle">' + safeJson(bundle) + '<\/script>'
        + '<script>' + BOOTSTRAP + '<\/script>'
        + '</head><body></body></html>';
    }

    function updateDirty() {
      const orig = originals(currentStep);
      dirty = Object.keys(Object.assign({}, orig, files)).some((p) => (orig[p] || "") !== (files[p] || ""));
      $("dirty").hidden = !dirty;
    }

    function renderTree() {
      const paths = Object.keys(files).sort();
      const tree = $("tree");
      tree.innerHTML = "";
      function addDir(label, depth) {
        const d = document.createElement("div");
        d.className = "dir";
        d.style.setProperty("--d", depth);
        d.textContent = label + "/";
        tree.appendChild(d);
      }
      function addFile(path, depth) {
        const b = document.createElement("button");
        b.type = "button";
        b.style.setProperty("--d", depth);
        b.textContent = path.split("/").pop();
        if (path === entry) {
          const mark = document.createElement("span");
          mark.className = "entry-mark";
          mark.textContent = " entry";
          b.appendChild(mark);
        }
        if (path === openFile) b.classList.add("active");
        b.addEventListener("click", () => openPath(path));
        tree.appendChild(b);
      }
      const seenDirs = new Set();
      paths.forEach((p) => {
        const parts = p.split("/");
        for (let i = 0; i < parts.length - 1; i++) {
          const dir = parts.slice(0, i + 1).join("/");
          if (!seenDirs.has(dir)) {
            seenDirs.add(dir);
            addDir(parts[i], i);
          }
        }
        addFile(p, parts.length - 1);
      });
    }

    function extLang(path) {
      const ext = (path.split(".").pop() || "").toLowerCase();
      if (ext === "html" || ext === "htm") return "html";
      if (ext === "css") return "css";
      if (ext === "json") return "json";
      return "js";
    }

    function isMd(path) {
      return /\.md$/i.test(path || "");
    }

    function langExt(path) {
      if (!cmApi || isMd(path)) return [];
      const k = extLang(path);
      if (k === "html") return [cmApi.langHtml.html()];
      if (k === "css") return [cmApi.langCss.css()];
      return [cmApi.langJs.javascript({ jsx: true, typescript: /\.tsx?$/i.test(path) })];
    }

    function makeTextarea(host, path) {
      const ta = document.createElement("textarea");
      ta.setAttribute("spellcheck", "false");
      ta.setAttribute("aria-label", path);
      ta.value = files[path] || "";
      ta.addEventListener("input", () => onEdit(path, ta.value));
      ta.addEventListener("keydown", (e) => {
        if (e.key === "Tab") {
          e.preventDefault();
          const s = ta.selectionStart, end = ta.selectionEnd;
          ta.value = ta.value.slice(0, s) + "  " + ta.value.slice(end);
          ta.selectionStart = ta.selectionEnd = s + 2;
          onEdit(path, ta.value);
        }
        if ((e.metaKey || e.ctrlKey) && e.key === "Enter") { e.preventDefault(); run(); }
      });
      host.innerHTML = "";
      host.appendChild(ta);
      return {
        set(v) { if (ta.value !== v) ta.value = v; },
        get() { return ta.value; },
        destroy() { host.innerHTML = ""; }
      };
    }

    function makeCm(host, path) {
      const { EditorView, basicSetup, Compartment } = cmApi;
      const themeComp = new Compartment();
      const themeOf = (t) => t === "dark" ? cmApi.oneDark : [];
      const view = new EditorView({
        parent: host,
        doc: files[path] || "",
        extensions: [
          basicSetup,
          ...langExt(path),
          themeComp.of(themeOf(document.documentElement.dataset.theme)),
          EditorView.lineWrapping,
          EditorView.updateListener.of((u) => {
            if (u.docChanged && !applying) onEdit(path, u.state.doc.toString());
          })
        ]
      });
      return {
        set(v) {
          if (view.state.doc.toString() === v) return;
          applying = true;
          try { view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: v } }); }
          finally { applying = false; }
        },
        get() { return view.state.doc.toString(); },
        setTheme(t) { view.dispatch({ effects: themeComp.reconfigure(themeOf(t)) }); },
        destroy() { view.destroy(); host.innerHTML = ""; }
      };
    }

    function mdModeOf(wrap) {
      return wrap.classList.contains("source") ? "source" : "preview";
    }

    function setMdMode(wrap, mode) {
      wrap.classList.toggle("source", mode === "source");
      wrap.querySelectorAll(".md-bar button").forEach((b) => {
        b.classList.toggle("active", b.dataset.mdMode === mode);
      });
      if (wrap.dataset.path === openFile) {
        document.documentElement.dataset.penMdMode = mode;
      }
    }

    function refreshMdPreview(wrap, value) {
      const preview = wrap.querySelector(".md-preview");
      if (preview) preview.innerHTML = renderMd(value);
    }

    function ensureEditor(path) {
      if (editors[path]) return editors[path];
      const wrap = document.createElement("div");
      wrap.className = "ed" + (isMd(path) ? " ed-md" : "");
      wrap.dataset.path = path;
      const inner = document.createElement("div");
      inner.className = "cm-wrap" + (isMd(path) ? " md-source" : "");
      if (isMd(path)) {
        const bar = document.createElement("div");
        bar.className = "md-bar";
        bar.setAttribute("role", "toolbar");
        bar.setAttribute("aria-label", "Markdown view");
        [["preview", "Rendered"], ["source", "Source"]].forEach(([mode, label]) => {
          const b = document.createElement("button");
          b.type = "button";
          b.dataset.mdMode = mode;
          b.textContent = label;
          if (mode === "preview") b.classList.add("active");
          b.addEventListener("click", () => {
            if (mode === "preview") refreshMdPreview(wrap, editors[path].get());
            setMdMode(wrap, mode);
          });
          bar.appendChild(b);
        });
        const preview = document.createElement("div");
        preview.className = "md-preview prose";
        wrap.appendChild(bar);
        wrap.appendChild(preview);
        wrap.appendChild(inner);
      } else {
        wrap.appendChild(inner);
      }
      $("ed-host").appendChild(wrap);
      const raw = cmApi ? makeCm(inner, path) : makeTextarea(inner, path);
      if (isMd(path)) {
        refreshMdPreview(wrap, files[path] || "");
        editors[path] = {
          set(v) { raw.set(v); refreshMdPreview(wrap, v); },
          get() { return raw.get(); },
          setTheme: raw.setTheme ? (th) => raw.setTheme(th) : undefined,
          destroy() { raw.destroy(); wrap.remove(); }
        };
      } else {
        editors[path] = raw;
      }
      return editors[path];
    }

    function renderTabs() {
      const tabs = $("tabs");
      tabs.innerHTML = "";
      openTabs = openTabs.filter((p) => files[p] != null);
      if (!openTabs.length) openTabs = [entry];
      if (!openTabs.includes(openFile) || files[openFile] == null) openFile = openTabs[0];
      openTabs.forEach((p) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "tab" + (p === openFile ? " active" : "");
        b.setAttribute("role", "tab");
        const label = document.createElement("span");
        label.textContent = p;
        b.appendChild(label);
        const x = document.createElement("button");
        x.type = "button";
        x.className = "x";
        x.setAttribute("aria-label", "Close " + p);
        x.textContent = "×";
        x.addEventListener("click", (e) => { e.stopPropagation(); closeTab(p); });
        b.appendChild(x);
        b.addEventListener("click", () => openPath(p));
        tabs.appendChild(b);
      });
      [...$("ed-host").children].forEach((el) => {
        el.classList.toggle("on", el.dataset.path === openFile);
      });
      document.documentElement.dataset.penOpen = openFile || "";
      const activeEd = [...$("ed-host").children].find((el) => el.dataset.path === openFile);
      if (activeEd && activeEd.classList.contains("ed-md")) {
        document.documentElement.dataset.penMdMode = mdModeOf(activeEd);
      } else {
        delete document.documentElement.dataset.penMdMode;
      }
      renderTree();
    }

    function openPath(path) {
      if (files[path] == null) return;
      if (!openTabs.includes(path)) openTabs.push(path);
      openFile = path;
      ensureEditor(path);
      renderTabs();
    }

    function closeTab(path) {
      if (openTabs.length <= 1) return;
      openTabs = openTabs.filter((p) => p !== path);
      if (openFile === path) openFile = openTabs[openTabs.length - 1];
      if (editors[path]) { editors[path].destroy(); delete editors[path]; }
      const node = [...$("ed-host").children].find((el) => el.dataset.path === path);
      if (node) node.remove();
      renderTabs();
    }

    function setFiles(next, opts) {
      files = Object.assign({}, next);
      Object.keys(editors).forEach((p) => {
        if (files[p] == null) {
          editors[p].destroy();
          delete editors[p];
          const node = [...$("ed-host").children].find((el) => el.dataset.path === p);
          if (node) node.remove();
        } else {
          editors[p].set(files[p]);
        }
      });
      if (files[openFile] == null) openFile = files[entry] != null ? entry : Object.keys(files)[0];
      if (!openTabs.includes(openFile)) openTabs.push(openFile);
      ensureEditor(openFile);
      updateDirty();
      renderTabs();
      if (!opts || !opts.silent) scheduleOrRun();
    }

    function onEdit(path, value) {
      files[path] = value;
      dirty = true;
      $("dirty").hidden = false;
      $("editor-status").textContent = "edited";
      const wrap = [...$("ed-host").children].find((el) => el.dataset.path === path);
      if (wrap && wrap.classList.contains("ed-md")) refreshMdPreview(wrap, value);
      if (!isMd(path)) scheduleOrRun();
    }

    function scheduleOrRun() {
      if (!$("autorun").checked) return;
      clearTimeout(runTimer);
      $("preview-status").textContent = "waiting";
      runTimer = setTimeout(run, 450);
    }

    async function run() {
      $("preview-status").textContent = "running";
      clearLog();
      pageErrors = [];
      delete document.documentElement.dataset.penErrors;
      try {
        const srcdoc = await buildPreview(files);
        const iframe = $("preview");
        iframe.onload = () => {
          $("preview-status").textContent = "live";
          document.documentElement.dataset.penPreview = "ok";
        };
        iframe.srcdoc = srcdoc;
        if (dirty) writeHash();
      } catch (e) {
        $("preview-status").textContent = "error";
        appendLog("error", [String(e && e.message ? e.message : e)]);
        document.documentElement.dataset.penErrors = String(e && e.message ? e.message : e);
      }
    }

    async function writeHash() {
      const token = await encodeShare({ files, step: currentStep });
      const url = new URL(location.href);
      url.hash = "sp=" + token;
      history.replaceState(null, "", url);
    }

    async function copyShare() {
      await writeHash();
      try {
        await navigator.clipboard.writeText(location.href);
        toast("Share link copied");
      } catch (e) {
        prompt("Copy this share link:", location.href);
      }
    }

    function reset() {
      dirty = false;
      setFiles(originals(currentStep), { silent: true });
      $("editor-status").textContent = "";
      const url = new URL(location.href);
      url.hash = "";
      history.replaceState(null, "", url);
      run();
    }

    function selectStep(i, opts) {
      currentStep = i;
      [...$("steps").children].forEach((b, n) => b.classList.toggle("active", n === i));
      const note = steps[i] && steps[i].note;
      const stepTitle = steps[i] && steps[i].title;
      $("step-banner").hidden = !note;
      $("step-banner-kicker").textContent = stepTitle
        ? ("Step " + (i + 1) + " · " + stepTitle)
        : ("Step " + (i + 1));
      $("step-banner-note").textContent = note || "";
      if (!opts || !opts.keepEdits) {
        dirty = false;
        setFiles(originals(i), { silent: true });
      }
      if (!opts || !opts.silent) run();
    }

    function applyTheme(theme) {
      document.documentElement.dataset.theme = theme;
      try { localStorage.setItem("static-pen-theme", theme); } catch (e) {}
      Object.keys(editors).forEach((p) => {
        if (editors[p].setTheme) editors[p].setTheme(theme);
      });
    }

    function initTheme() {
      const q = new URLSearchParams(location.search).get("theme");
      let theme = q || null;
      try { theme = theme || localStorage.getItem("static-pen-theme"); } catch (e) {}
      if (!theme) theme = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
      applyTheme(theme);
    }

    async function tryCodeMirror() {
      const timeout = new Promise((_, rej) => setTimeout(() => rej(new Error("cdn timeout")), 5000));
      const load = Promise.all([
        import("https://esm.sh/codemirror@6"),
        import("https://esm.sh/@codemirror/lang-html@6"),
        import("https://esm.sh/@codemirror/lang-css@6"),
        import("https://esm.sh/@codemirror/lang-javascript@6"),
        import("https://esm.sh/@codemirror/theme-one-dark@6"),
        import("https://esm.sh/@codemirror/state@6")
      ]).then(([cm, langHtml, langCss, langJs, oneDarkMod, cmState]) => ({
        EditorView: cm.EditorView,
        basicSetup: cm.basicSetup,
        langHtml, langCss, langJs,
        oneDark: oneDarkMod.oneDark,
        Compartment: cmState.Compartment
      }));
      return Promise.race([load, timeout]);
    }

    $("run").addEventListener("click", () => run());
    $("reset").addEventListener("click", reset);
    $("share").addEventListener("click", () => { copyShare(); });
    $("clear-console").addEventListener("click", clearLog);
    $("theme").addEventListener("click", () => {
      applyTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
    });
    document.addEventListener("keydown", (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key === "Enter") { e.preventDefault(); run(); }
    });
    window.addEventListener("message", (e) => {
      const m = e.data;
      if (!m || m.source !== "static-pen") return;
      appendLog(m.type || "log", m.args || []);
    });

    window.StaticPen = {
      getData() { return data; },
      getState() { return { step: currentStep, files: Object.assign({}, files), openFile }; },
      getErrors() { return pageErrors.slice(); },
      openPath, run, reset,
      ready: false
    };

    async function boot() {
      initTheme();
      $("title").textContent = title;
      $("desc").textContent = description;
      document.title = title;
      if (steps.length) {
        $("steps").hidden = false;
        steps.forEach((step, i) => {
          const b = document.createElement("button");
          b.type = "button";
          b.textContent = step.title ? (i + 1) + ". " + step.title : "Step " + (i + 1);
          b.addEventListener("click", () => selectStep(i));
          $("steps").appendChild(b);
        });
      }
      try {
        cmApi = await tryCodeMirror();
        $("editor-status").textContent = "CodeMirror";
      } catch (e) {
        cmApi = null;
        $("editor-status").textContent = "textarea";
      }

      let fromHash = null;
      const hash = location.hash.replace(/^#/, "");
      if (hash.startsWith("sp=")) {
        try { fromHash = await decodeShare(hash.slice(3)); }
        catch (e) { appendLog("warn", ["Could not restore share link"]); }
      }
      if (fromHash && typeof fromHash.step === "number") currentStep = fromHash.step;
      files = originals(currentStep);
      if (fromHash && fromHash.files) {
        files = Object.assign({}, files, fromHash.files);
        dirty = true;
      }
      openTabs = [];
      if (files["LESSON.md"] != null) openTabs.push("LESSON.md");
      if (files[entry] != null && !openTabs.includes(entry)) openTabs.push(entry);
      if (!openTabs.length) {
        const first = Object.keys(files)[0];
        if (first) openTabs.push(first);
      }
      openFile = openTabs[0];
      openTabs.forEach((p) => ensureEditor(p));
      updateDirty();
      renderTabs();
      if (steps.length && currentStep >= 0) selectStep(currentStep, { keepEdits: !!fromHash, silent: true });
      await run();
      window.StaticPen.ready = true;
      document.documentElement.dataset.pen = "ready";
    }

    boot().catch((e) => {
      pageErrors.push(String(e));
      document.documentElement.dataset.pen = "error";
      document.documentElement.dataset.penErrors = String(e);
      appendLog("error", [String(e)]);
    });
  })();
  </script>
</body>
</html>
"""


if __name__ == "__main__":
    main()
