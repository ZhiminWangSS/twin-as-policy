#!/bin/sh
set -eu
cd "$(dirname "$0")"
repo="$1"
py="$2"
"$py" -B floor.py "$repo" > grid-check.log
"$py" -B modules.py
"$py" -B unified.py "$repo"
"$py" -B finish.py
"$py" -B upstream.py "$repo"
"$py" -B shadow.py
"$py" -B install.py site shadow
node verify.mjs
