#!/bin/sh
# Install once; later runs reuse what is already installed.
set -e
[ -d node_modules/kleur ] || npm install
python3 -c "import tabulate" 2>/dev/null || pip install -q -r requirements.txt

node hello.js
python3 table.py
