#!/bin/sh
# 王阳明·心外无物 水墨 build: events → 逐帧 video → mix.py → mux(loudnorm −14)
# 用法: LIB=/tmp/lemo-opuscar sh build.sh   (全片); QUICK=1 跳渲染只混音
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
LIB=${LIB:-/tmp/lemo-opuscar}
export LIB
PY="$LIB/.venv/bin/python"
cd "$LIB"

# events.json (DUR + ev)
node core/render/events.mjs "$HERE"
echo "events: $(python3 -c "import json;d=json.load(open('$HERE/events.json'));print('DUR',round(d['dur'],2),'ev',len(d['ev']))")"

# 混音 (先混, 避开渲染时 OOM 铁律)
if [ -z "$QUICK" ]; then "$PY" "$HERE/mix.py"; fi

# 逐帧渲染 (一次一个 ffmpeg, OOM 铁律); 9:16 24fps
if [ -z "$QUICK" ]; then
  node core/render/video.mjs "$HERE" --fps 24 --workers 3 --size 1080x1920 --out "$HERE/out/video24.mp4"
fi

# mux
if [ -f "$HERE/out/video24.mp4" ] && [ -f "$HERE/out/mix.wav" ]; then
  sh core/render/mux.sh "$HERE/out/video24.mp4" "$HERE/out/mix.wav" "$HERE/wym_wshui.mp4" 24 0
  echo "done: $HERE/wym_wshui.mp4"
fi
