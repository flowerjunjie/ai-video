#!/bin/sh
# 王阳明·心外无物 build：events → 逐帧 video → mix.py(合成 foley) → mux(loudnorm −14)
# 用法: LIB=/tmp/lemo-opuscar sh build.sh        全片; 加 QUICK=1 跳渲染只混音(调试)
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
LIB=${LIB:-/tmp/lemo-opuscar}
cd "$LIB"
export LIB
PY="$LIB/.venv/bin/python"

# 人声已生成在 $HERE/vo/（Kokoro cmn），dur 回填到 film.js VO。不重跑 TTS。

# 导出 DUR + 事件 → events.json
node core/render/events.mjs "$HERE"
echo "events.json: $(python3 -c "import json;d=json.load(open('$HERE/events.json'));print('DUR',d['dur'],'ev',len(d['ev']))")"

if [ -z "$QUICK" ]; then
  # 逐帧渲染（一次一个，OOM 铁律）；24fps 9:16
  node core/render/video.mjs "$HERE" --fps 24 --workers 3 --size 1080x1920 --out "$HERE/out/video.mp4"
fi

# 混音：人声 + 合成 foley（mix.py，无 numba/采样库）
"$PY" "$HERE/mix.py"

# 合成 + loudnorm −14 + grain
if [ -f "$HERE/out/video.mp4" ]; then
  sh core/render/mux.sh "$HERE/out/video.mp4" "$HERE/out/mix.wav" "$HERE/wangyangming.mp4" 24
  echo "done: $HERE/wangyangming.mp4"
fi
