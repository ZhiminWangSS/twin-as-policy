#!/usr/bin/env bash
# coding-recon-rgb v2 — Minimal freeform GPT-6.3 Astra 360° RGB -> Blender launcher
# Usage: ./run.sh <workdir_containing_walkthrough_360.mp4> [blender_cmd]
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "Usage: $0 <workdir> [gpu_blender_cmd]" >&2
  exit 2
fi

WORKDIR="$(cd "$1" && pwd)"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

if [ $# -ge 2 ]; then
  BLENDER_CMD="$2"
elif command -v blender >/dev/null 2>&1; then
  BLENDER_CMD="$(command -v blender) --factory-startup -b"
elif [ -x "/opt/homebrew/bin/blender" ]; then
  BLENDER_CMD="/opt/homebrew/bin/blender --factory-startup -b"
else
  echo "ERROR: Blender binary not found. Pass [gpu_blender_cmd] explicitly." >&2
  exit 1
fi

PROMPT_TEXT="$(sed \
  -e "s|<workdir>|${WORKDIR}|g" \
  -e "s|<gpu_blender_cmd>|${BLENDER_CMD}|g" \
  "${SCRIPT_DIR}/prompt.md")"

cd "${WORKDIR}"
printf '%s\n' "${PROMPT_TEXT}" | codex exec \
  -m gpt-6.3-astra \
  -c model_reasoning_effort="high" \
  --sandbox workspace-write \
  --skip-git-repo-check \
  -
