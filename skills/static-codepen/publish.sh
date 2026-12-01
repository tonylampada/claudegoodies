#!/usr/bin/env bash
# Publish a static-pen page and print the live URL.
# Primary target is here.now (https://here.now/docs). Also supports
# GitHub Pages via gh, and a local file:// fallback.
set -euo pipefail

DRY_RUN=0
TARGET="herenow"
SLUG=""
TITLE=""
DESCRIPTION=""
REPO=""
BRANCH="gh-pages"
CLIENT="static-pen"
BASE_URL="https://here.now"
OVERWRITE=0

usage() {
  cat <<'USAGE'
Usage: publish.sh <file-or-dir> [options]

Publish a static-pen folder (or a single HTML file) and print the URL.

Targets:
  --target herenow     here.now (default). Three-step API:
                       POST /api/v1/publish, PUT each file, POST finalize.
                       Docs: https://here.now/docs
                             https://here.now/skill.md
                             https://here.now/openapi.json
  --target gh-pages    Push to the gh-pages branch of --repo and print
                       https://<owner>.github.io/<repo>/<slug>/
  --target local       Do not upload; print a file:// path

Options:
  --dry-run            Print the plan only; do not upload or git push
  --slug SLUG          here.now: update this site. gh-pages: subfolder
  --title TEXT         here.now viewer title
  --description TEXT   here.now viewer description
  --repo OWNER/REPO    Required for --target gh-pages
  --branch BRANCH      GitHub Pages branch (default: gh-pages)
  --client NAME        X-HereNow-Client platform name (default: static-pen)
  --base-url URL       API base (default https://here.now; use
                       https://api.here.now if that host times out)
  --overwrite          here.now: skip the stale-base check on update

here.now auth (first match wins): $HERENOW_API_KEY, then
~/.herenow/credentials (a single line with the API key). Without a key
the site is anonymous and expires after 24 hours.
USAGE
  exit 1
}

die() { echo "error: $1" >&2; exit 1; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    --target) TARGET="${2:-}"; shift 2 ;;
    --slug) SLUG="${2:-}"; shift 2 ;;
    --title) TITLE="${2:-}"; shift 2 ;;
    --description) DESCRIPTION="${2:-}"; shift 2 ;;
    --repo) REPO="${2:-}"; shift 2 ;;
    --branch) BRANCH="${2:-}"; shift 2 ;;
    --client) CLIENT="${2:-}"; shift 2 ;;
    --base-url) BASE_URL="${2:-}"; shift 2 ;;
    --overwrite) OVERWRITE=1; shift ;;
    -h|--help) usage ;;
    --) shift; break ;;
    -*) die "unknown option: $1" ;;
    *) break ;;
  esac
done

[[ $# -eq 1 ]] || usage
SRC=$1
[[ -e "$SRC" ]] || die "not found: $SRC"

if [[ -d "$SRC" ]]; then
  SRC_ABS="$(cd "$SRC" && pwd)"
else
  SRC_ABS="$(cd "$(dirname "$SRC")" && pwd)/$(basename "$SRC")"
fi

guess_index() {
  if [[ -f "$SRC_ABS" ]]; then
    echo "$SRC_ABS"
  elif [[ -f "$SRC_ABS/index.html" ]]; then
    echo "$SRC_ABS/index.html"
  else
    die "no index.html in $SRC_ABS"
  fi
}

# --- local --------------------------------------------------------------
publish_local() {
  local index
  index=$(guess_index)
  echo "file://$index"
}

# --- GitHub Pages -------------------------------------------------------
publish_gh_pages() {
  [[ -n "$REPO" ]] || die "--repo OWNER/REPO is required for --target gh-pages"
  command -v gh >/dev/null 2>&1 || [[ $DRY_RUN -eq 1 ]] || die "gh is not installed"
  local dest owner name url
  dest="${SLUG:-$(basename "$SRC_ABS")}"
  dest="${dest%.html}"
  owner="${REPO%%/*}"
  name="${REPO#*/}"
  url="https://${owner}.github.io/${name}/${dest}/"

  cat <<PLAN
GitHub Pages plan
  repo:    $REPO
  branch:  $BRANCH
  dest:    ${dest}/
  url:     $url
  commands:
    tmp=\$(mktemp -d)
    if git ls-remote --exit-code --heads "https://github.com/${REPO}.git" "$BRANCH" >/dev/null 2>&1; then
      gh repo clone "$REPO" "\$tmp/repo" -- --branch "$BRANCH" --single-branch --depth 1
    else
      gh repo clone "$REPO" "\$tmp/repo" -- --depth 1
      git -C "\$tmp/repo" checkout --orphan "$BRANCH"
      git -C "\$tmp/repo" rm -rf --ignore-unmatch .
    fi
    mkdir -p "\$tmp/repo/${dest}"
PLAN
  if [[ -f "$SRC_ABS" ]]; then
    echo "    cp \"$SRC_ABS\" \"\$tmp/repo/${dest}/index.html\""
  else
    echo "    cp -R \"$SRC_ABS\"/. \"\$tmp/repo/${dest}/\""
  fi
  cat <<PLAN
    git -C "\$tmp/repo" add "$dest"
    git -C "\$tmp/repo" -c user.email="static-pen@local" commit -m "Publish static pen: $dest" || true
    git -C "\$tmp/repo" push origin "$BRANCH"
PLAN

  if [[ $DRY_RUN -eq 1 ]]; then
    echo "[dry-run] no git push performed"
    echo "$url"
    return
  fi

  local tmp
  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' RETURN
  if git ls-remote --exit-code --heads "https://github.com/${REPO}.git" "$BRANCH" >/dev/null 2>&1; then
    gh repo clone "$REPO" "$tmp/repo" -- --branch "$BRANCH" --single-branch --depth 1
  else
    gh repo clone "$REPO" "$tmp/repo" -- --depth 1
    git -C "$tmp/repo" checkout --orphan "$BRANCH"
    git -C "$tmp/repo" rm -rf --ignore-unmatch . >/dev/null 2>&1 || true
  fi
  mkdir -p "$tmp/repo/$dest"
  if [[ -f "$SRC_ABS" ]]; then
    cp "$SRC_ABS" "$tmp/repo/$dest/index.html"
  else
    cp -R "$SRC_ABS"/. "$tmp/repo/$dest/"
  fi
  rm -rf "$tmp/repo/$dest/.herenow"
  git -C "$tmp/repo" add "$dest"
  if git -C "$tmp/repo" diff --cached --quiet; then
    echo "nothing new to commit" >&2
  else
    git -C "$tmp/repo" commit -m "Publish static pen: $dest"
    git -C "$tmp/repo" push origin "$BRANCH"
  fi
  echo "$url"
}

# --- here.now -----------------------------------------------------------
# File manifest + request body are built with python3 (stdlib only).
herenow_auth_source() {
  if [[ -n "${HERENOW_API_KEY:-}" ]]; then
    echo "env:HERENOW_API_KEY"
  elif [[ -f "${HOME}/.herenow/credentials" ]]; then
    echo "file:~/.herenow/credentials"
  else
    echo "anonymous (expires in 24h)"
  fi
}

load_api_key() {
  if [[ -n "${HERENOW_API_KEY:-}" ]]; then
    printf '%s' "$HERENOW_API_KEY"
  elif [[ -f "${HOME}/.herenow/credentials" ]]; then
    tr -d ' \t\r\n' < "${HOME}/.herenow/credentials"
  fi
}

herenow_plan() {
  python3 - "$SRC_ABS" <<'PY'
import os, sys, json, hashlib, mimetypes
from pathlib import Path

src = Path(sys.argv[1])
skip = {".DS_Store", ".herenow/state.json", ".herenow/fork-meta.json"}

def ctype(p: Path) -> str:
    ext = p.suffix.lower()
    return {
        ".html": "text/html; charset=utf-8",
        ".htm": "text/html; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".js": "text/javascript; charset=utf-8",
        ".mjs": "text/javascript; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".md": "text/plain; charset=utf-8",
        ".txt": "text/plain; charset=utf-8",
        ".svg": "image/svg+xml",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".gif": "image/gif",
        ".webp": "image/webp",
        ".ico": "image/x-icon",
        ".woff2": "font/woff2",
        ".woff": "font/woff",
        ".ttf": "font/ttf",
    }.get(ext) or (mimetypes.guess_type(p.name)[0] or "application/octet-stream")

files = []
if src.is_file():
    data = src.read_bytes()
    files.append({"path": src.name, "size": len(data), "contentType": ctype(src),
                  "hash": hashlib.sha256(data).hexdigest(), "abs": str(src)})
else:
    for p in sorted(src.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(src).as_posix()
        if rel in skip or p.name == ".DS_Store":
            continue
        data = p.read_bytes()
        files.append({"path": rel, "size": len(data), "contentType": ctype(p),
                      "hash": hashlib.sha256(data).hexdigest(), "abs": str(p)})

if not files:
    sys.exit("error: no files to publish")
print(json.dumps({"files": files}, indent=2))
PY
}

publish_herenow() {
  local manifest auth
  manifest=$(herenow_plan) || die "could not build file list"
  auth=$(herenow_auth_source)
  local file_count
  file_count=$(python3 -c 'import json,sys; print(len(json.load(sys.stdin)["files"]))' <<<"$manifest")

  echo "here.now plan"
  echo "  api:     $BASE_URL"
  echo "  auth:    $auth"
  echo "  slug:    ${SLUG:-<new random slug>}"
  echo "  files:   $file_count"
  python3 -c 'import json,sys
m=json.load(sys.stdin)
for f in m["files"]:
    print("    %s  (%s bytes, %s)" % (f["path"], f["size"], f["contentType"]))' <<<"$manifest"
  echo "  flow:"
  if [[ -n "$SLUG" ]]; then
    echo "    PUT  $BASE_URL/api/v1/publish/$SLUG"
  else
    echo "    POST $BASE_URL/api/v1/publish"
  fi
  echo "    PUT  <presigned upload URL for each file>"
  echo "    POST <finalizeUrl>  {\"versionId\": \"...\"}"
  echo "  docs:    https://here.now/docs#create"
  echo "  url:     https://{slug}.here.now/"

  if [[ $DRY_RUN -eq 1 ]]; then
    echo "[dry-run] no upload or finalize performed"
    if [[ -n "$SLUG" ]]; then
      echo "https://${SLUG}.here.now/"
    else
      echo "https://{slug}.here.now/"
    fi
    return
  fi

  command -v curl >/dev/null 2>&1 || die "curl is required to publish to here.now"

  local key
  key=$(load_api_key || true)
  local client
  client=$(printf '%s' "$CLIENT" | tr '[:upper:]' '[:lower:]' | tr -cs 'a-z0-9._-' '-' )
  client="${client#-}"
  client="${client%-}"
  [[ -n "$client" ]] || client="static-pen"
  client="${client}/static-pen"

  local state_dir state_file
  if [[ -d "$SRC_ABS" ]]; then
    state_dir="$SRC_ABS/.herenow"
  else
    state_dir="$(dirname "$SRC_ABS")/.herenow"
  fi
  state_file="$state_dir/state.json"

  # Run the live three-step publish in Python so we never print the API key.
  HERENOW_API_KEY="$key" python3 - "$BASE_URL" "$SLUG" "$TITLE" "$DESCRIPTION" "$client" "$OVERWRITE" "$state_file" "$SRC_ABS" "$manifest" <<'PY'
import json, os, sys, urllib.request, urllib.error
from pathlib import Path

base, slug, title, description, client, overwrite, state_file, src_abs, manifest_raw = sys.argv[1:10]
overwrite = overwrite == "1"
manifest = json.loads(manifest_raw)
key = os.environ.get("HERENOW_API_KEY") or ""

files = manifest["files"]
abs_map = {f["path"]: f["abs"] for f in files}
body_files = [{"path": f["path"], "size": f["size"], "contentType": f["contentType"], "hash": f["hash"]} for f in files]
body = {"files": body_files}
if title:
    body.setdefault("viewer", {})["title"] = title
if description:
    body.setdefault("viewer", {})["description"] = description

state = {"publishes": {}}
sp = Path(state_file)
if sp.exists():
    try:
        state = json.loads(sp.read_text())
    except json.JSONDecodeError:
        pass

# Reuse claim token / base version when updating the same source path.
if slug and state.get("publishes", {}).get(slug):
    entry = state["publishes"][slug]
    if entry.get("claimToken") and "claimToken" not in body:
        body["claimToken"] = entry["claimToken"]
    if not overwrite and entry.get("path") == src_abs and entry.get("versionId"):
        body["baseVersionId"] = entry["versionId"]

if slug:
    url = base.rstrip("/") + "/api/v1/publish/" + slug
    method = "PUT"
else:
    url = base.rstrip("/") + "/api/v1/publish"
    method = "POST"

def request(url, method="GET", data=None, headers=None, raw=False):
    hdrs = {"X-HereNow-Client": client}
    if headers:
        hdrs.update(headers)
    if key:
        hdrs["Authorization"] = "Bearer " + key
    body_bytes = None
    if data is not None and not raw:
        body_bytes = json.dumps(data).encode()
        hdrs.setdefault("Content-Type", "application/json")
    elif data is not None and raw:
        body_bytes = data
    req = urllib.request.Request(url, data=body_bytes, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req) as resp:
            raw_body = resp.read()
            code = resp.status
    except urllib.error.HTTPError as e:
        raw_body = e.read()
        raise SystemExit(f"error: HTTP {e.code} {url.split('?')[0]}: {raw_body.decode('utf-8', 'replace')}")
    if not raw_body:
        return {}
    try:
        return json.loads(raw_body)
    except json.JSONDecodeError:
        raise SystemExit(f"error: non-JSON response from {url}: {raw_body[:400]!r}")

print(f"creating publish ({len(body_files)} files)...", file=sys.stderr)
resp = request(url, method=method, data=body)
if resp.get("error") or resp.get("code") == "version_conflict":
    msg = resp.get("message") or resp.get("error") or json.dumps(resp)
    if resp.get("code") == "version_conflict":
        raise SystemExit(f"error: {msg}\nre-run with --overwrite to replace the live version")
    raise SystemExit(f"error: {msg}")

out_slug = resp.get("slug")
upload = resp.get("upload") or {}
version_id = upload.get("versionId")
finalize_url = upload.get("finalizeUrl")
uploads = upload.get("uploads") or []
if not out_slug or not finalize_url or not version_id:
    raise SystemExit("error: unexpected create response: " + json.dumps(resp)[:800])

print(f"uploading {len(uploads)} files...", file=sys.stderr)
for item in uploads:
    path = item.get("path")
    put_url = item.get("url")
    local = abs_map.get(path)
    if not local or not Path(local).is_file():
        raise SystemExit(f"error: missing local file for {path}")
    headers = {}
    ct = (item.get("headers") or {}).get("Content-Type")
    if ct:
        headers["Content-Type"] = ct
    # Presigned PUT: do not attach the here.now API key.
    data = Path(local).read_bytes()
    req = urllib.request.Request(put_url, data=data, headers=headers, method="PUT")
    try:
        with urllib.request.urlopen(req) as r:
            r.read()
    except urllib.error.HTTPError as e:
        raise SystemExit(f"error: upload failed for {path}: HTTP {e.code}")

print("finalizing...", file=sys.stderr)
fin = request(finalize_url, method="POST", data={"versionId": version_id})
if not fin.get("success") and not fin.get("siteUrl"):
    raise SystemExit("error: finalize failed: " + json.dumps(fin)[:800])

site_url = fin.get("primaryUrl") or fin.get("siteUrl") or resp.get("siteUrl")
if not site_url:
    site_url = f"https://{out_slug}.here.now/"

# Persist local state (never printed).
entry = {
    "versionId": fin.get("currentVersionId") or version_id,
    "path": src_abs,
    "siteUrl": site_url,
    "slug": out_slug,
}
# Keep claim token for anonymous updates; do not print it.
claim = resp.get("claimToken") or (state.get("publishes", {}).get(out_slug) or {}).get("claimToken")
if claim:
    entry["claimToken"] = claim
state.setdefault("publishes", {})[out_slug] = entry
sp.parent.mkdir(parents=True, exist_ok=True)
sp.write_text(json.dumps(state, indent=2) + "\n")
sp.chmod(0o600)

if fin.get("publishStatus", {}).get("persistence") == "expiring":
    print("note: anonymous site expires in 24 hours (save an API key in ~/.herenow/credentials for a permanent site)", file=sys.stderr)
print(site_url)
PY
}

case "$TARGET" in
  herenow|here.now|here-now) publish_herenow ;;
  gh-pages|gh|github)        publish_gh_pages ;;
  local|file)                publish_local ;;
  *) die "unknown --target: $TARGET (use herenow, gh-pages, or local)" ;;
esac
