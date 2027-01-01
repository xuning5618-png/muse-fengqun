#!/bin/sh
# MUSE蜂群互联复刻版启动脚本
cd "$(dirname "$0")"
export PRISM_ORIGIN="${PRISM_ORIGIN:-http://localhost:8787}"
exec python3 server.py --port "${PORT:-8787}" --host "${HOST:-0.0.0.0}"
