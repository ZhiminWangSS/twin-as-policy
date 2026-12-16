#!/bin/zsh
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if curl --silent --max-time 2 --noproxy '*' http://127.0.0.1:8795/ | grep -q 'Lab Twin · Go2'; then
  open http://127.0.0.1:8795/
else
  exec python3 -B server.py --open
fi
