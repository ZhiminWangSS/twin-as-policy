#!/bin/zsh
set -e
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
for py in .venv/bin/python python3; do
  if "$py" -B -c "import scipy,numpy" >/dev/null 2>&1; then
    exec "$py" -Bu mapping/refresh_fusion.py "$@"
  fi
done
echo '缺少点云处理依赖，请按 mapping/README.md 配置 Python。' >&2
exit 1
