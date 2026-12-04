# Baking a devbox image

The default image `pen-v2` holds python3, pip, tcc, lua5.4, node, npm and curl; with `--net`, pip and npm packages install at run time, so a lesson that needs a Python or npm package uses `--net` instead of a new image. `pen-v1` (no node, npm or pip; half the size) is `--image images/pen-v1/pen-v1.json`.

Bake an image when the lesson needs Alpine packages beyond these (`make`, `gcc`, `ruby`), or packages installed before the page opens. In a clone of [run-in-linux](https://github.com/tonylampada/run-in-linux) (Node 24):

    npm run build:image -- python3 py3-pip lua5.4 tcc nodejs npm make ruby   # any Alpine packages; ~1 min, needs network
    node scripts/split-image.mjs images/pen.erofs images/my-image   # chunks + manifest

Host the image folder on a static host that answers Range requests with CORS (jsDelivr from a tagged GitHub repo, GitHub Pages, here.now), then pass `--image https://…/my-image/my-image.json`. Use the chunked manifest: it keeps files under jsDelivr's 20 MB limit and needs no exposed `Content-Range`.

A bad image boots unkernel's busybox base instead; the page boots once more, then shows "image failed to load" in the terminal header. On success the header names the distro that booted.

`--runtime` (or `?cdn=<base>` on the page URL, for local testing) points at another copy of run-in-linux; a relative `--image` resolves against it.
