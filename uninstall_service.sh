#!/usr/bin/env bash
set -euo pipefail

if [ "$(uname -s)" != "Darwin" ]; then
  echo "[Error] このスクリプトは macOS (launchd) 専用です。"
  exit 1
fi

LABEL="com.pictureview.server"
PLIST_PATH="${HOME}/Library/LaunchAgents/${LABEL}.plist"
UID_NUM="$(id -u)"

if [ ! -f "$PLIST_PATH" ]; then
  launchctl bootout "gui/${UID_NUM}/${LABEL}" 2>/dev/null || true
  echo "PictureView の常時起動設定はすでに解除されています (${PLIST_PATH} が見つかりません)。"
  exit 0
fi

launchctl bootout "gui/${UID_NUM}/${LABEL}" 2>/dev/null \
  || launchctl unload -w "$PLIST_PATH" 2>/dev/null \
  || true

rm -f "$PLIST_PATH"

echo "============================================================"
echo "  PictureView 常時起動サービスを停止・解除しました"
echo "============================================================"
echo "  削除済みファイル : ${PLIST_PATH}"
echo "  ※ logs/ フォルダ内の過去ログはそのまま残っています。"
echo "============================================================"
