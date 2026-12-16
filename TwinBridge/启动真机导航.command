#!/bin/zsh
set -eu
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
read_status(){
  curl --silent --fail --noproxy '*' --max-time 2 "http://127.0.0.1:$1/$2"
}
if ! read_status 8765 api/status | grep -q '"offline":false'; then
  if read_status 8765 api/status >/dev/null; then
    echo '当前是离线工作台，请先退出离线服务。';exit 1
  fi
  node server.mjs &
  shadow=$!
  trap 'kill -TERM "$shadow" 2>/dev/null || true' EXIT
  for attempt in {1..30};do
    if read_status 8765 api/status | grep -q '"offline":false';then break;fi
    sleep .2
  done
fi
read_status 8765 api/status | grep -q '"shadow":true' || exit 1
if ! read_status 8766 health | grep -q '"service":"TwinBridge Pilot","inspect":false'; then
  if read_status 8766 health > /dev/null;then
    echo '本机已有预检实例，请先退出预检。';exit 1
  fi
  node pilot.mjs --operator &
  pilot=$!
  if [[ -n "${shadow:-}" ]];then
    trap 'kill -TERM "$pilot" "$shadow" 2>/dev/null || true' EXIT
  else
    trap 'kill -TERM "$pilot" 2>/dev/null || true' EXIT
  fi
  for attempt in {1..30};do
    if read_status 8766 health | grep -q '"inspect":false';then break;fi
    sleep .2
  done
fi
read_status 8766 health | grep -q '"service":"TwinBridge Pilot","inspect":false' || exit 1
echo '三楼导航已就绪。首页仅规划和演练，不下发运动指令。'
open 'http://127.0.0.1:8766/'
if [[ -n "${pilot:-}" ]];then wait "$pilot";elif [[ -n "${shadow:-}" ]];then wait "$shadow";fi
