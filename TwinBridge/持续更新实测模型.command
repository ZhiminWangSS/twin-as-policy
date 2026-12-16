#!/bin/zsh
# Only explicit launches start a recording loop. Never start a motion publisher.
set -e
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
echo '本机 Shadow 持续更新。按 Ctrl+C 结束。每批保留时间配对点云和模型版本，不保存照片。'
trap 'exit 0' INT TERM
while true; do
  if (( $(df -Pk . | awk 'END {print $4}') < 2097152 )); then
    echo '本机剩余空间不足 2 GiB，已停止采集。'
    exit 1
  fi
  ./更新实测模型.command
done
