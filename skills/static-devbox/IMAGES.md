# Baking a devbox image

Bake one when the lesson needs packages beyond the default `pen-v1` image. In a clone of [run-in-linux](https://github.com/tonylampada/run-in-linux) (Node 24):

    npm run build:image -- python3 lua5.4 tcc make ruby   # any Alpine packages; ~1 min, needs network
    node scripts/split-image.mjs images/pen.erofs images/my-image   # chunks + manifest

Host the image folder on a static host that answers Range requests with CORS (jsDelivr from a tagged GitHub repo, GitHub Pages, here.now), then pass `--image https://…/my-image/my-image.json`. Use the chunked manifest: it keeps files under jsDelivr's 20 MB limit and needs no exposed `Content-Range`.

A bad image silently boots unkernel's base shell instead. Check the terminal header: it names the distro that booted.

`--runtime` (or `?cdn=<base>` on the page URL, for local testing) points at another copy of run-in-linux; a relative `--image` resolves against it.
