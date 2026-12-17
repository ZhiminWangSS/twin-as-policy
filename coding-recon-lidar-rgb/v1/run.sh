#!/usr/bin/env bash
# coding-recon-lidar-rgb v1 — Minimal freeform GPT-6.3 Astra (360° RGB + LiDAR) -> Blender launcher
# Usage: ./run.sh <workdir_containing_walkthrough_360.mp4_and_lidar/map.ply> [scene_scope]
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "Usage: $0 <workdir> [scene_scope]" >&2
  exit 2
fi

WORKDIR="$(cd "$1" && pwd)"
SCENE_SCOPE="${2:-目标真实场景}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
CODEX_BIN="${CODEX_BIN:-$(command -v codex || echo "$HOME/.local/bin/codex")}"

if [ ! -x "$CODEX_BIN" ]; then
  echo "ERROR: codex executable not found. Set CODEX_BIN explicitly." >&2
  exit 1
fi

PROMPT_TEXT="$(WORKDIR="$WORKDIR" SCENE_SCOPE="$SCENE_SCOPE" python3 - "${SCRIPT_DIR}/prompt.md" <<'PY'
import os, sys
from pathlib import Path
text = Path(sys.argv[1]).read_text(encoding="utf-8")
text = text.replace("<workdir>", os.environ["WORKDIR"])
text = text.replace("<scene_scope>", os.environ["SCENE_SCOPE"])
print(text, end="")
PY
)"

cd "${WORKDIR}"
printf '%s\n' "${PROMPT_TEXT}" | "${CODEX_BIN}" exec \
  -m gpt-6.3-astra \
  -c model_reasoning_effort="high" \
  --sandbox workspace-write \
  --skip-git-repo-check \
  -
