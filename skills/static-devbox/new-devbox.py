#!/usr/bin/env python3
"""Instantiate a self-contained static-devbox HTML page: a mini project, an editor
and a real Linux terminal (unkernel in wasm) in one static file."""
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
        .replace(" ", "\\u2028")
        .replace(" ", "\\u2029")
    )


def esc_html(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def inject(template: str, data: dict) -> str:
    block = '<script type="application/json" id="pen-data">\n' + json_for_script(data) + "\n  </script>"
    if not PLACEHOLDER_RE.search(template):
        sys.exit("error: template is missing the #pen-data JSON script block")
    html = PLACEHOLDER_RE.sub(lambda _m: block, template, count=1)
    title = data.get("title") or "Static devbox"
    return re.sub(r"<title>[^<]*</title>", f"<title>{esc_html(title)}</title>", html, count=1, flags=re.IGNORECASE)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def iter_files(root: Path):
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root)
        if any(part.startswith(".") for part in rel.parts) or p.name in SKIP_NAMES:
            continue
        yield p, rel.as_posix()


def load_dir(root: Path) -> dict[str, str]:
    if not root.is_dir():
        sys.exit(f"error: not a directory: {root}")
    files = {}
    for p, rel in iter_files(root):
        try:
            files[rel] = read_text(p)
        except UnicodeDecodeError:
            sys.exit(f"error: {p} is not UTF-8 text; a devbox ships text files only (build binaries in the terminal)")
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


def build_data(args) -> dict:
    data = {}
    if args.data:
        data = json.loads(read_text(Path(args.data)))
        if not isinstance(data, dict):
            sys.exit("error: --data must be a JSON object")
    if args.dir:
        data["files"] = load_dir(Path(args.dir))
    if args.steps_dir:
        data["steps"] = load_steps_dir(Path(args.steps_dir))
    if args.lesson:
        data["lesson_md"] = read_text(Path(args.lesson))
    for key in ("title", "description", "run", "open", "image", "runtime", "net"):
        if getattr(args, key) is not None:
            data[key] = getattr(args, key)
    data.setdefault("title", "Untitled devbox")
    data.setdefault("description", "")
    data.setdefault("files", {})
    if not data["files"]:
        sys.exit("error: no files; pass --dir or --data")
    if not data.get("run"):
        sys.exit("error: no run command; pass --run (e.g. 'python3 main.py')")
    if data.get("lesson_md"):
        data["files"]["LESSON.md"] = data.pop("lesson_md")
    return data


def main() -> None:
    p = argparse.ArgumentParser(description="Create a self-contained static-devbox HTML page (editor + Linux terminal).")
    p.add_argument("--title", help="Devbox title")
    p.add_argument("--description", help="One-line subtitle")
    p.add_argument("--dir", help="Directory of project files (paths relative to this dir)")
    p.add_argument("--steps-dir", dest="steps_dir", help="Directory of step subfolders (files override the base set)")
    p.add_argument("--lesson", help="Path to a markdown lesson (becomes LESSON.md)")
    p.add_argument("--run", help="Command the Run button types into the terminal, e.g. 'python3 main.py'")
    p.add_argument("--open", help="File to open next to LESSON.md (default: the first file named in --run)")
    p.add_argument("--image", help="Disk image (manifest .json or .erofs), relative to --runtime or absolute")
    p.add_argument("--runtime", help="Base URL of run-in-linux (default: jsDelivr, pinned version)")
    p.add_argument("--net", action="store_true", default=None, help="Let pip and npm install packages (registries only; default: no network)")
    p.add_argument("--data", help="Complete devbox.json; other flags override fields")
    p.add_argument("-o", "--output", required=True, help="Output HTML path")
    p.add_argument("--template", help="Use this template file instead of the embedded one")
    args = p.parse_args()
    if not args.data and not args.dir:
        p.error("provide --dir or --data")
    data = build_data(args)
    template = read_text(Path(args.template)) if args.template else TEMPLATE
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(inject(template, data), encoding="utf-8")
    print(out.resolve())


# Embedded copy of template.html so this file is enough on its own.
# Keep it identical to template.html (the PR check: diff it against the file).
TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>Static devbox</title>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@xterm/xterm@5.5.0/css/xterm.css">
  <!-- run-in-linux imports the bare name "unkernel"; this pins its version. -->
  <script type="importmap">
  { "imports": { "unkernel": "https://cdn.jsdelivr.net/npm/unkernel@0.3.0-261130-3ef745b/dist/web.mjs" } }
  </script>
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
      --term-bg: #16181d;
      --term-ink: #d9dee6;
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
      --term-bg: #0b0d10;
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
      min-height: 100dvh;
      overflow: hidden;
    }
    button, textarea { font: inherit; }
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
    button:disabled { opacity: .55; cursor: default; }
    button.primary { background: var(--accent); color: var(--accent-ink); border-color: transparent; font-weight: 600; }
    button.active { border-color: var(--accent); box-shadow: inset 0 0 0 1px var(--accent); }
    button.ghost { background: transparent; }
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
    .actions { display: flex; flex-wrap: wrap; gap: .35rem; margin-left: auto; align-items: center; }
    .run-cmd { font: 12.5px var(--mono); color: var(--muted); }
    .workspace {
      flex: 1;
      display: grid;
      grid-template-columns: var(--tree-w) minmax(0, 1fr);
      grid-template-rows: minmax(0, 1fr) minmax(160px, 40%);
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
    .editors { grid-column: 2; grid-row: 1; }
    .terminal { grid-column: 2; grid-row: 2; background: var(--term-bg); }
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
    .terminal .panel-hd { border-color: #2a2f38; color: #9aa3ad; }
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
    .tree button.bin { color: var(--muted); font-style: italic; }
    .tree .dir { color: var(--muted); font-weight: 650; padding: .25rem .4rem .1rem calc(.4rem + var(--d, 0) * 12px); }
    .tabs { display: flex; flex-wrap: nowrap; overflow-x: auto; min-height: 34px; }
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
      justify-content: flex-end;
      gap: .3rem;
      padding: .25rem .45rem;
      border-bottom: 1px solid var(--line);
      flex: 0 0 auto;
    }
    .md-bar button { min-height: 28px; padding: .15rem .55rem; font-size: .75rem; font-weight: 650; }
    .md-preview { flex: 1; min-height: 0; overflow: auto; padding: 1.15rem 1.4rem 2rem; font-size: 1.02rem; line-height: 1.65; }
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
      tab-size: 4;
    }
    .ed .binary { padding: 1rem; color: var(--muted); font: 13px var(--mono); }
    .cm-wrap { overflow: hidden; }
    .cm-wrap .cm-editor { height: 100%; background: transparent; }
    .cm-wrap .cm-scroller { font: 13px/1.5 var(--mono); }
    #term { flex: 1; min-height: 0; padding: .35rem .5rem; }
    #term .xterm { height: 100%; }
    .prose h1, .prose h2, .prose h3 { line-height: 1.25; margin: 1.15em 0 .45em; letter-spacing: -.02em; }
    .prose h1 { font-size: 1.55rem; margin-top: 0; }
    .prose h2 { font-size: 1.22rem; }
    .prose h3 { font-size: 1.05rem; }
    .prose p, .prose ul, .prose ol { margin: 0 0 .8em; }
    .prose ul, .prose ol { padding-left: 1.25em; }
    .prose code { font: 85%/1.4 var(--mono); background: var(--code-bg); padding: .1em .35em; border-radius: 4px; }
    .prose pre { background: var(--term-bg); color: var(--term-ink); padding: .75rem .85rem; border-radius: 8px; overflow: auto; }
    .prose pre code { background: none; color: inherit; padding: 0; }
    .prose a { color: var(--accent); }
    .step-banner {
      display: flex;
      align-items: baseline;
      gap: .45rem 1rem;
      padding: .4rem .8rem;
      background: var(--surface);
      border-bottom: 1px solid var(--line);
    }
    .step-banner[hidden] { display: none; }
    .step-banner-kicker { flex: 0 0 auto; font-size: .72rem; font-weight: 700; letter-spacing: .04em; text-transform: uppercase; color: var(--accent); }
    .step-banner p { margin: 0; font-size: .9rem; line-height: 1.4; }
    .footer { padding: .3rem .8rem .4rem; font-size: .78rem; color: var(--muted); }
    .footer a { color: inherit; }
    .toast {
      position: fixed; right: 1rem; bottom: 1rem;
      background: var(--ink); color: var(--bg);
      padding: .5rem .75rem; border-radius: 8px;
      font-size: .85rem; opacity: 0; pointer-events: none;
      transition: opacity .2s;
    }
    .toast.on { opacity: 1; }
    .dirty { color: var(--warn); }
    #vm-status.err { color: var(--err); text-transform: none; letter-spacing: 0; }
    @media (max-width: 720px) {
      .workspace { display: flex; flex-direction: column; overflow: auto; }
      .col-files { min-height: 140px; max-height: 30vh; }
      .editors { min-height: 280px; }
      .terminal { min-height: 260px; }
      body { overflow: auto; }
    }
    @media (max-height: 800px) {
      .workspace { padding: .4rem; gap: .4rem; }
      .footer { padding: .2rem .7rem .3rem; font-size: .72rem; }
    }
  </style>
</head>
<body>
  <header class="top">
    <div class="brand">
      <h1 id="title">Static devbox</h1>
      <p id="desc"></p>
    </div>
    <nav class="steps" id="steps" hidden></nav>
    <div class="actions">
      <code class="run-cmd" id="run-cmd"></code>
      <button type="button" class="primary" id="run" disabled>Run</button>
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
    <section class="panel terminal">
      <div class="panel-hd"><span class="grow">Terminal</span><span id="vm-status">booting Linux…</span></div>
      <div id="term"></div>
    </section>
  </main>
  <p class="footer" id="footer">A real Linux (<a href="https://github.com/pithings/unkernel" target="_blank" rel="noopener">unkernel</a>, the kernel compiled to WebAssembly) runs in this tab. The project folder is <code>~/project</code>; editor and terminal see the same files. Nothing goes to a server.</p>
  <div class="toast" id="toast" role="status"></div>

  <script type="application/json" id="pen-data">
  {
    "title": "Untitled devbox",
    "description": "",
    "run": "sh main.sh",
    "files": {
      "LESSON.md": "Add files with `new-devbox.py --dir` or edit this `pen-data` block.\n",
      "main.sh": "echo \"hello from $(uname -sm)\"\n"
    }
  }
  </script>

  <script type="module">
    // Runtime: run-in-linux (a thin wrapper on unkernel) and its disk image, from a CDN.
    // ?cdn=<base> points both at another copy (a local server while developing).
    const RUNTIME = "https://cdn.jsdelivr.net/gh/tonylampada/run-in-linux@bb01569893e49bbc2adcceb02c34e260f79585b9";
    const DEFAULT_IMAGE = "images/pen-v2/pen-v2.json";
    const PROJECT = "/home/user/project";
    const MAX_TEXT = 512 * 1024;

    const $ = (id) => document.getElementById(id);
    let data;
    try { data = JSON.parse($("pen-data").textContent); }
    catch (e) { document.body.innerHTML = "<p style='padding:2rem'>Could not parse <code>pen-data</code>: " + e.message + "</p>"; throw e; }

    const params = new URLSearchParams(location.search);
    const runtime = (params.get("cdn") || data.runtime || RUNTIME).replace(/\/$/, "");
    const imageUrl = new URL(data.image || DEFAULT_IMAGE, runtime + "/").href;
    const originalFiles = Object.assign({}, data.files || {});
    if (data.lesson_md && originalFiles["LESSON.md"] == null) originalFiles["LESSON.md"] = data.lesson_md;
    const steps = Array.isArray(data.steps) ? data.steps : [];
    const runCmd = data.run || "";
    const title = data.title || "Static devbox";

    let currentStep = steps.length ? 0 : -1;
    let files = {};          // text files, path → content (what the editor shows and Share stores)
    let binaries = {};       // files the guest made that are not text (path → size)
    let openFile = null;
    let openTabs = [];
    let editors = {};
    let cmApi = null;
    let applying = false;
    let toastTimer = 0;
    let vm = null, mem = null, term = null, fit = null, pty = null;
    let writes = Promise.resolve();   // guest writes, in order
    const pendingWrite = {};          // path → timer

    // ---------- small helpers ----------
    function toast(msg) {
      $("toast").textContent = msg;
      $("toast").classList.add("on");
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => $("toast").classList.remove("on"), 1800);
    }
    const esc = (s) => String(s).replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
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
    function b64urlEncode(bytes) {
      let bin = "";
      for (const b of new Uint8Array(bytes)) bin += String.fromCharCode(b);
      return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
    }
    function b64urlDecode(s) {
      s = s.replace(/-/g, "+").replace(/_/g, "/");
      while (s.length % 4) s += "=";
      return Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
    }
    async function encodeShare(obj) {
      const raw = new TextEncoder().encode(JSON.stringify(obj));
      const gz = await new Response(new Blob([raw]).stream().pipeThrough(new CompressionStream("gzip"))).arrayBuffer();
      return "g" + b64urlEncode(gz);
    }
    async function decodeShare(token) {
      const bytes = b64urlDecode(token.slice(1));
      const raw = token[0] === "g"
        ? new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer())
        : bytes;
      return JSON.parse(new TextDecoder().decode(raw));
    }
    function originals(stepIdx) {
      const base = Object.assign({}, originalFiles);
      if (stepIdx >= 0 && steps[stepIdx] && steps[stepIdx].files) Object.assign(base, steps[stepIdx].files);
      return base;
    }
    function isDirty() {
      const orig = originals(currentStep);
      return Object.keys(Object.assign({}, orig, files)).some((p) => orig[p] !== files[p]);
    }
    function updateDirty() { $("dirty").hidden = !isDirty(); }

    // ---------- guest file sync ----------
    // Editor → guest: written by a guest process (cat > file), not by the host
    // side of the mount, so the guest sees the new bytes at once (a host-side
    // write takes up to a second to show through 9p's cache).
    function guestWrite(path, content) {
      writes = writes.then(() => vm.exec("sh", ["-c", 'mkdir -p "$(dirname "$1")" && cat > "$1"', "sh", path], { cwd: PROJECT, input: content }))
        .catch((e) => console.error("write", path, e));
      return writes;
    }
    function scheduleWrite(path) {
      if (!vm) { if (mem) mem.writeFile("/" + path, files[path]); return; }   // still booting: not mounted yet
      clearTimeout(pendingWrite[path]);
      pendingWrite[path] = setTimeout(() => { delete pendingWrite[path]; guestWrite(path, files[path]); }, 150);
    }
    async function flushWrites() {
      for (const p of Object.keys(pendingWrite)) { clearTimeout(pendingWrite[p]); delete pendingWrite[p]; guestWrite(p, files[p]); }
      await writes;
    }
    // Replace the whole project in the guest (reset, step change, shared link).
    async function guestReplaceAll(next) {
      if (!vm) return;
      for (const p of Object.keys(pendingWrite)) { clearTimeout(pendingWrite[p]); delete pendingWrite[p]; }
      writes = writes.then(() => vm.exec("sh", ["-c", "find . -mindepth 1 -maxdepth 1 -exec rm -rf {} +"], { cwd: PROJECT }));
      for (const [p, c] of Object.entries(next)) guestWrite(p, c);
      await writes;
    }
    // Guest → editor: the terminal created, changed or deleted files.
    function walk(dir, out) {
      for (const name of mem.list(dir)) {
        const p = (dir === "/" ? "" : dir) + "/" + name;
        const st = mem.stat(p);
        if (!st) continue;
        if (st.type === "dir") { if (name !== "node_modules") walk(p, out); }  // installed packages stay out of the tree
        else if (st.type === "file") out.push([p.slice(1), st.size || 0]);
      }
      return out;
    }
    let syncTimer = 0;
    function syncFromGuest() {
      clearTimeout(syncTimer);
      syncTimer = setTimeout(() => {
        const seen = new Set(), nextBin = {};
        let changedTree = false;
        for (const [p, size] of walk("/", [])) {
          seen.add(p);
          let text = null;
          if (size <= MAX_TEXT) {
            try { text = new TextDecoder("utf-8", { fatal: true }).decode(mem.readFile("/" + p)); } catch (e) { text = null; }
            if (text != null && text.includes("\0")) text = null;
          }
          if (text == null) { nextBin[p] = size; if (!(p in binaries)) changedTree = true; continue; }
          if (pendingWrite[p]) continue;          // the reader is typing in it
          if (files[p] !== text) {
            if (files[p] == null) changedTree = true;
            files[p] = text;
            if (editors[p] && editors[p].get() !== text) editors[p].set(text);
          }
        }
        for (const p of Object.keys(files)) {
          if (!seen.has(p) && !pendingWrite[p]) { delete files[p]; changedTree = true; dropEditor(p); }
        }
        if (Object.keys(binaries).some((p) => !(p in nextBin))) changedTree = true;
        binaries = nextBin;
        updateDirty();
        if (changedTree) renderTabs();
      }, 250);
    }

    // ---------- tree, tabs, editors ----------
    function renderTree() {
      const tree = $("tree");
      tree.innerHTML = "";
      const all = Object.keys(files).concat(Object.keys(binaries)).sort((a, b) => {
        if (a === "LESSON.md") return -1;
        if (b === "LESSON.md") return 1;
        return a.localeCompare(b);
      });
      const seenDirs = new Set();
      for (const p of all) {
        const parts = p.split("/");
        for (let i = 0; i < parts.length - 1; i++) {
          const dir = parts.slice(0, i + 1).join("/");
          if (seenDirs.has(dir)) continue;
          seenDirs.add(dir);
          const d = document.createElement("div");
          d.className = "dir";
          d.style.setProperty("--d", i);
          d.textContent = parts[i] + "/";
          tree.appendChild(d);
        }
        const b = document.createElement("button");
        b.type = "button";
        b.style.setProperty("--d", parts.length - 1);
        b.textContent = parts[parts.length - 1];
        if (p in binaries) { b.classList.add("bin"); b.title = "binary, " + binaries[p] + " bytes"; }
        if (p === openFile) b.classList.add("active");
        b.addEventListener("click", () => openPath(p));
        tree.appendChild(b);
      }
    }
    const isMd = (p) => /\.md$/i.test(p || "");
    function langExt(path) {
      if (!cmApi) return [];
      const name = path.split("/").pop().toLowerCase();
      const ext = name.includes(".") ? name.split(".").pop() : "";
      if (ext === "py") return [cmApi.python()];
      if (["c", "h", "cc", "cpp", "hpp"].includes(ext)) return [cmApi.cpp()];
      if (["js", "mjs", "ts"].includes(ext)) return [cmApi.javascript({ typescript: ext === "ts" })];
      if (ext === "lua") return [cmApi.StreamLanguage.define(cmApi.lua)];
      if (ext === "sh" || name === "makefile") return [cmApi.StreamLanguage.define(cmApi.shell)];
      if (ext === "md") return [cmApi.markdown()];
      return [];
    }
    function makeTextarea(host, path) {
      const ta = document.createElement("textarea");
      ta.spellcheck = false;
      ta.setAttribute("aria-label", path);
      ta.value = files[path] || "";
      ta.addEventListener("input", () => onEdit(path, ta.value));
      host.appendChild(ta);
      return { set(v) { if (ta.value !== v) ta.value = v; }, get() { return ta.value; }, destroy() { host.innerHTML = ""; } };
    }
    function makeCm(host, path) {
      const { EditorView, basicSetup, Compartment, keymap, indentWithTab } = cmApi;
      const themeComp = new Compartment();
      const themeOf = (t) => (t === "dark" ? cmApi.oneDark : []);
      const view = new EditorView({
        parent: host,
        doc: files[path] || "",
        extensions: [
          basicSetup,
          keymap.of([indentWithTab]),
          ...langExt(path),
          themeComp.of(themeOf(document.documentElement.dataset.theme)),
          EditorView.updateListener.of((u) => { if (u.docChanged && !applying) onEdit(path, u.state.doc.toString()); })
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
    function edNode(path) { return [...$("ed-host").children].find((el) => el.dataset.path === path); }
    function ensureEditor(path) {
      if (editors[path]) return editors[path];
      const wrap = document.createElement("div");
      wrap.className = "ed" + (isMd(path) ? " ed-md" : "");
      wrap.dataset.path = path;
      $("ed-host").appendChild(wrap);
      if (path in binaries) {
        wrap.innerHTML = '<div class="binary"></div>';
        wrap.firstChild.textContent = path + ": binary file, " + binaries[path] + " bytes. Run it from the terminal.";
        return (editors[path] = { set() {}, get() { return ""; }, destroy() { wrap.remove(); }, binary: true });
      }
      const inner = document.createElement("div");
      inner.className = "cm-wrap" + (isMd(path) ? " md-source" : "");
      let preview = null;
      if (isMd(path)) {
        const bar = document.createElement("div");
        bar.className = "md-bar";
        for (const [mode, label] of [["preview", "Rendered"], ["source", "Source"]]) {
          const b = document.createElement("button");
          b.type = "button";
          b.dataset.mdMode = mode;
          b.textContent = label;
          if (mode === "preview") b.classList.add("active");
          b.addEventListener("click", () => {
            wrap.classList.toggle("source", mode === "source");
            bar.querySelectorAll("button").forEach((x) => x.classList.toggle("active", x === b));
            if (preview) preview.innerHTML = renderMd(files[path]);
          });
          bar.appendChild(b);
        }
        preview = document.createElement("div");
        preview.className = "md-preview prose";
        preview.innerHTML = renderMd(files[path]);
        wrap.append(bar, preview);
      }
      wrap.appendChild(inner);
      const raw = cmApi ? makeCm(inner, path) : makeTextarea(inner, path);
      editors[path] = {
        set(v) { raw.set(v); if (preview) preview.innerHTML = renderMd(v); },
        get: raw.get,
        setTheme: raw.setTheme,
        destroy() { raw.destroy(); wrap.remove(); },
        preview
      };
      return editors[path];
    }
    function dropEditor(path) {
      if (editors[path]) { editors[path].destroy(); delete editors[path]; }
    }
    function exists(p) { return files[p] != null || p in binaries; }
    function renderTabs() {
      openTabs = openTabs.filter(exists);
      if (!openTabs.length) { const first = Object.keys(files)[0]; if (first) openTabs.push(first); }
      if (!openTabs.includes(openFile)) openFile = openTabs[0];
      if (openFile) ensureEditor(openFile);
      const tabs = $("tabs");
      tabs.innerHTML = "";
      for (const p of openTabs) {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "tab" + (p === openFile ? " active" : "");
        b.setAttribute("role", "tab");
        const label = document.createElement("span");
        label.textContent = p;
        const x = document.createElement("button");
        x.type = "button";
        x.className = "x";
        x.setAttribute("aria-label", "Close " + p);
        x.textContent = "×";
        x.addEventListener("click", (e) => { e.stopPropagation(); closeTab(p); });
        b.append(label, x);
        b.addEventListener("click", () => openPath(p));
        tabs.appendChild(b);
      }
      for (const el of $("ed-host").children) el.classList.toggle("on", el.dataset.path === openFile);
      document.documentElement.dataset.penOpen = openFile || "";
      renderTree();
    }
    function openPath(path) {
      if (!exists(path)) return;
      if (!openTabs.includes(path)) openTabs.push(path);
      openFile = path;
      renderTabs();
    }
    function closeTab(path) {
      if (openTabs.length <= 1) return;
      openTabs = openTabs.filter((p) => p !== path);
      dropEditor(path);
      renderTabs();
    }
    function onEdit(path, value) {
      files[path] = value;
      updateDirty();
      if (editors[path] && editors[path].preview) editors[path].preview.innerHTML = renderMd(value);
      scheduleWrite(path);
    }
    async function setFiles(next) {
      files = Object.assign({}, next);
      binaries = {};
      for (const p of Object.keys(editors)) {
        if (files[p] == null) dropEditor(p);
        else editors[p].set(files[p]);
      }
      updateDirty();
      renderTabs();
      await guestReplaceAll(files);
    }

    // ---------- actions ----------
    async function run() {
      if (!pty || !runCmd) return;
      await flushWrites();
      term.focus();
      // Ctrl-C stops a program still running (or drops a half-typed line), then the command.
      await pty.write("\x03");
      await new Promise((r) => setTimeout(r, 150));
      await pty.write(runCmd + "\n");
    }
    async function writeHash() {
      const url = new URL(location.href);
      url.hash = "sp=" + (await encodeShare({ files, step: currentStep }));
      history.replaceState(null, "", url);
    }
    async function copyShare() {
      await writeHash();
      try { await navigator.clipboard.writeText(location.href); toast("Share link copied"); }
      catch (e) { prompt("Copy this share link:", location.href); }
    }
    async function reset() {
      const url = new URL(location.href);
      url.hash = "";
      history.replaceState(null, "", url);
      await setFiles(originals(currentStep));
      toast("Files reset");
    }
    function showStep(i) {
      currentStep = i;
      [...$("steps").children].forEach((b, n) => b.classList.toggle("active", n === i));
      const s = steps[i] || {};
      $("step-banner").hidden = !s.note;
      $("step-banner-kicker").textContent = "Step " + (i + 1) + (s.title ? " · " + s.title : "");
      $("step-banner-note").textContent = s.note || "";
    }
    const XTERM_THEMES = {
      dark: { background: "#0b0d10", foreground: "#d9dee6", cursor: "#2dd4bf" },
      light: { background: "#16181d", foreground: "#d9dee6", cursor: "#2dd4bf" }
    };
    function applyTheme(theme) {
      document.documentElement.dataset.theme = theme;
      try { localStorage.setItem("static-pen-theme", theme); } catch (e) {}
      for (const p of Object.keys(editors)) if (editors[p].setTheme) editors[p].setTheme(theme);
      if (term) term.options.theme = XTERM_THEMES[theme];
    }
    function initTheme() {
      let theme = params.get("theme");
      try { theme = theme || localStorage.getItem("static-pen-theme"); } catch (e) {}
      applyTheme(theme || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));
    }
    async function loadCodeMirror() {
      const timeout = new Promise((_, rej) => setTimeout(() => rej(new Error("cdn timeout")), 6000));
      const load = Promise.all([
        import("https://esm.sh/codemirror@6"),
        import("https://esm.sh/@codemirror/state@6"),
        import("https://esm.sh/@codemirror/view@6"),
        import("https://esm.sh/@codemirror/commands@6"),
        import("https://esm.sh/@codemirror/language@6"),
        import("https://esm.sh/@codemirror/theme-one-dark@6"),
        import("https://esm.sh/@codemirror/lang-python@6"),
        import("https://esm.sh/@codemirror/lang-cpp@6"),
        import("https://esm.sh/@codemirror/lang-javascript@6"),
        import("https://esm.sh/@codemirror/lang-markdown@6"),
        import("https://esm.sh/@codemirror/legacy-modes@6/mode/shell"),
        import("https://esm.sh/@codemirror/legacy-modes@6/mode/lua")
      ]).then(([cm, state, view, commands, language, oneDark, py, cpp, js, md, shell, lua]) => ({
        EditorView: cm.EditorView, basicSetup: cm.basicSetup, Compartment: state.Compartment,
        keymap: view.keymap, indentWithTab: commands.indentWithTab, StreamLanguage: language.StreamLanguage,
        oneDark: oneDark.oneDark, python: py.python, cpp: cpp.cpp, javascript: js.javascript,
        markdown: md.markdown, shell: shell.shell, lua: lua.lua
      }));
      return Promise.race([load, timeout]);
    }

    // ---------- Linux ----------
    async function startShell() {
      pty = await vm.spawn("sh", ["-l"], {
        cwd: PROJECT, cols: term.cols, rows: term.rows,
        env: { PYTHONDONTWRITEBYTECODE: "1" }
      });
      const mine = pty;
      (async () => {
        for await (const chunk of mine.output) term.write(chunk);
      })().catch(() => {});
      mine.ended.then(() => {
        if (pty !== mine) return;
        pty = null;
        term.write("\r\n\x1b[2m[shell exited; press Enter for a new one]\x1b[0m\r\n");
      });
    }
    async function bootLinux() {
      if (typeof WebAssembly.Suspending !== "function") {
        throw new Error("This browser lacks WebAssembly JSPI, which the in-tab Linux needs. Use Chrome or Edge 137+, Firefox 153+ or Safari 27+.");
      }
      const [{ Terminal }, { FitAddon }] = await Promise.all([
        import("https://esm.sh/@xterm/xterm@5.5.0"),
        import("https://esm.sh/@xterm/addon-fit@0.10.0")
      ]);
      term = new Terminal({
        fontFamily: 'ui-monospace, "SF Mono", Menlo, Consolas, monospace',
        fontSize: 13, cursorBlink: true, convertEol: false,
        theme: XTERM_THEMES[document.documentElement.dataset.theme]
      });
      fit = new FitAddon();
      term.loadAddon(fit);
      term.open($("term"));
      fit.fit();
      new ResizeObserver(() => { fit.fit(); if (pty) pty.resize(term.cols, term.rows); }).observe($("term"));
      term.onData((d) => {
        if (pty) pty.write(d);
        else if (d === "\r" && vm) startShell();
      });
      term.write("\x1b[2mBooting Linux…\x1b[0m\r\n");

      const t0 = performance.now();
      const [{ createLinux }, { MemoryFs }] = await Promise.all([import(runtime + "/src/index.js"), import("unkernel")]);
      mem = new MemoryFs();
      for (const [p, c] of Object.entries(files)) mem.writeFile("/" + p, c);
      // A failed image read (a cold CDN) silently boots unkernel's busybox base: boot once more, then give up.
      let linux, distro = "";
      for (let attempt = 0; attempt < 2 && !distro; attempt++) {
        if (linux) await linux.close();
        // net: true lets pip and npm reach their registries through this page's fetch(); nothing else.
        linux = await createLinux({ image: imageUrl, net: data.net === true, mounts: { [PROJECT]: mem } });
        const who = await linux.vm.exec("sh", ["-c", "test -d /usr/bin && . /etc/os-release && echo $PRETTY_NAME"]);
        distro = who.stdout.trim();
      }
      if (!distro) { await linux.close(); throw new Error("image failed to load; reload the page"); }
      vm = linux.vm;
      mem.onChange(syncFromGuest);
      $("vm-status").textContent = distro + " · booted in " + ((performance.now() - t0) / 1000).toFixed(1) + " s" + (data.net === true ? " · net: pip/npm only" : "");
      term.reset();
      await startShell();
      $("run").disabled = !runCmd;
      document.documentElement.dataset.vm = "ready";
    }

    $("run").addEventListener("click", run);
    $("reset").addEventListener("click", reset);
    $("share").addEventListener("click", copyShare);
    $("theme").addEventListener("click", () => applyTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));
    document.addEventListener("keydown", (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key === "Enter") { e.preventDefault(); run(); }
    });

    window.StaticDevbox = {
      getData: () => data,
      getState: () => ({ step: currentStep, files: Object.assign({}, files), binaries: Object.assign({}, binaries), openFile }),
      openPath, run, reset,
      edit(path, value) { if (editors[path]) editors[path].set(value); onEdit(path, value); },
      async exec(cmd) { await flushWrites(); return vm.exec("sh", ["-c", cmd], { cwd: PROJECT }); },
      get vm() { return vm; }
    };

    async function boot() {
      initTheme();
      $("title").textContent = title;
      $("desc").textContent = data.description || "";
      document.title = title;
      $("run-cmd").textContent = runCmd ? "$ " + runCmd : "";
      if (steps.length) {
        $("steps").hidden = false;
        steps.forEach((s, i) => {
          const b = document.createElement("button");
          b.type = "button";
          b.textContent = s.title ? (i + 1) + ". " + s.title : "Step " + (i + 1);
          b.addEventListener("click", async () => { showStep(i); await setFiles(originals(i)); });
          $("steps").appendChild(b);
        });
      }
      let fromHash = null;
      const hash = location.hash.replace(/^#/, "");
      if (hash.startsWith("sp=")) {
        try { fromHash = await decodeShare(hash.slice(3)); } catch (e) { toast("Could not restore the share link"); }
      }
      if (fromHash && typeof fromHash.step === "number") currentStep = fromHash.step;
      if (currentStep >= 0) showStep(currentStep);
      files = fromHash && fromHash.files ? Object.assign({}, fromHash.files) : originals(currentStep);

      const linuxBoot = bootLinux().catch((e) => {
        $("vm-status").textContent = String(e.message || e);
        $("vm-status").classList.add("err");
        document.documentElement.dataset.vm = "error";
        if (term) term.write("\r\n\x1b[31m" + (e.message || e) + "\x1b[0m\r\n");
        throw e;
      });
      try { cmApi = await loadCodeMirror(); $("editor-status").textContent = "CodeMirror"; }
      catch (e) { cmApi = null; $("editor-status").textContent = "textarea"; }

      openTabs = [];
      if (files["LESSON.md"] != null) openTabs.push("LESSON.md");
      const main = data.open || (runCmd.match(/[\w./-]+\.\w+/) || [])[0];
      if (main && files[main] != null && !openTabs.includes(main)) openTabs.push(main);
      openFile = openTabs[0];
      updateDirty();
      renderTabs();
      document.documentElement.dataset.pen = "ready";
      await linuxBoot;
    }
    boot().catch((e) => console.error(e));
  </script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
