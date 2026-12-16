#!/bin/zsh
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if curl --silent --max-time 2 --noproxy '*' http://127.0.0.1:8765/api/status | grep -q '"service":"TwinBridge V1"'; then
  open 'http://127.0.0.1:8765/'
else
  if ! command -v node >/dev/null; then
    echo '请安装 Node.js 20 或以上版本。'
    exit 1
  fi
  exec node server.mjs --open
fi
