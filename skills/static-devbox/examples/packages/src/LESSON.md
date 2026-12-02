# Packages in a tab

This Linux runs in your browser, and it can install packages: `npm install` and `pip install` reach **registry.npmjs.org** and **pypi.org** through this page's own `fetch()`. No other host answers.

## Run it

Press **Run**. It runs `sh run.sh`, which:

1. installs `kleur` from `package.json` (npm),
2. installs `tabulate` from `requirements.txt` (pip),
3. runs `hello.js` and `table.py`.

The first Run takes about half a minute: the CPU is emulated, so installs are slow. Later Runs skip the installs.

## Edit it

- In `hello.js`, add a language to `langs` and Run again.
- In `table.py`, change `tablefmt="github"` to `"grid"` and Run again.

## In the terminal

Type these:

```
npm install ms
node -e "console.log(require('ms')('2 days'))"
pip install humanize
python3 -c "import humanize; print(humanize.naturalsize(5_000_000))"
```

Then try a host that is not a package registry:

```
curl -sS http://example.com
```

It is refused. **Notice:** `node_modules/` is real (`ls node_modules`) but stays out of the file tree, and everything installed disappears when you close the tab.
