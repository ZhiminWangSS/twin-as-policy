#!/bin/bash
set -eu
cd "$(dirname "$0")/../.."
export GIT_TERMINAL_PROMPT=0
fetch_main() {
    timeout 90 git fetch "$@" origin main ||
        timeout 90 git -c http.proxy=http://127.0.0.1:17890 fetch "$@" origin main
}
fetch_main --depth=1
# A depth-one tip hides its parents. Restore history before checking ancestry.
if ! git merge-base --is-ancestor HEAD origin/main; then
    fetch_main --unshallow
fi
git merge --ff-only origin/main
python3 deploy/a100-2/services.py "$@"
curl -fsS --retry 10 --retry-connrefused --retry-delay 1 --max-time 5 http://127.0.0.1:8780/health
