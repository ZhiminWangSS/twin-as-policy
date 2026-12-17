#!/bin/bash
set -eu
REPO=$(cd "$(dirname "$0")/../.." && pwd)
exec python3 -S "$REPO/tap_policy/go2_thin_client.py" \
    --server http://127.0.0.1:8780 --image-url http://127.0.0.1:8090/snapshot.jpg --dry-run "$@"
