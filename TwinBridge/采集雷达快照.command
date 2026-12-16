#!/bin/zsh
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! curl -fsS --max-time 2 --noproxy '*' http://127.0.0.1:8765/api/status | grep -q '"shadow":true'; then
  echo '请先双击「启动 TwinBridge.command」，待真机定位接通后再采样。'
  exit 1
fi
node survey.mjs 12 || exit 1
echo '完成。点击真机页左上角「雷达快照」查看本次结果。'
