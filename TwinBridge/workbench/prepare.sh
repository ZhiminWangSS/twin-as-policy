#!/bin/sh
set -eu
cd "$(dirname "$0")"
repo=$(cd ../.. && pwd)
mkdir -p site/TwinBridge TwinBridge harbor360/previous
for root in site/TwinBridge TwinBridge; do
    mkdir -p "$root/web"
    cp -R "$repo/TwinBridge/web/." "$root/web/"
done
echo '{"type":"commonjs"}' > site/TwinBridge/web/vendor/package.json
cp "$repo/index.html" "$repo/interactive.html" site/
cp -R "$repo/assets" "$repo/blender_tsinghua_harbor" site/
cp "$repo/TwinBridge/web/interactive.html" harbor360/previous/web-interactive.html
sh harbor360/build.sh "$repo" "${1:-python3}"
