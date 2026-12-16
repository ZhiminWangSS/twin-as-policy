#!/bin/zsh
set -e
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
echo 'Shadow 只读采集一次约 16 秒，不保存相机画面。'
node survey.mjs 16 --mapping
./mapping/python.sh update
echo '完成。控制台「实测模型」页面将在数秒内加载最新版本。'
