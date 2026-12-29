#!/usr/bin/env bash
set -euo pipefail
# Run from the Flutter checkout. Only the shared transport belongs on the web.
for asset in chat.css chat.js wechat/lib/hub.js telegram/index.html dingtalk/index.html; do
    install -Dm644 "channels/$asset" "build/web/channels/$asset"
done
