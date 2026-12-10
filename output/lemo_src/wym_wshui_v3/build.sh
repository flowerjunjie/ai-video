#!/bin/sh
# 王阳明·心外无物 v3 build: events → 逐帧 video → mix.py → mux(loudnorm −14)
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
LIB=${LIB:-/tmp/lemo-opuscar}
export LIB
PY="$LIB/.venv/bin/python"
cd "$LIB"

node core/render/events.mjs "$HERE"
echo "events: $(python3 -c "import json;d=json.load(open('$HERE/events.json'));print('DUR',round(d['dur'],2),'ev',len(d['ev']))")"

if [ -z "$QUICK" ]; then "$PY" "$HERE/mix.py"; fi

if [ -z "$QUICK" ]; then
  node core/render/video.mjs "$HERE" --fps 24 --workers 3 --size 1080x1920 --out "$HERE/out/video24.mp4"
fi

if [ -f "$HERE/out/video24.mp4" ] && [ -f "$HERE/out/mix.wav" ]; then
  sh core/render/mux.sh "$HERE/out/video24.mp4" "$HERE/out/mix.wav" "$HERE/wym_wshui_v3.mp4" 24 0
  echo "done: $HERE/wym_wshui_v3.mp4"
fi
