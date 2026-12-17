#!/bin/bash
set -eu
echo "Console: http://127.0.0.1:8000/interactive.html"
exec ssh -N -o ServerAliveInterval=15 -o ExitOnForwardFailure=yes \
    -L 8000:127.0.0.1:18000 -L 8765:127.0.0.1:18765 \
    -L 8766:127.0.0.1:28766 -L 8780:127.0.0.1:8780 yxgn-a100-2
