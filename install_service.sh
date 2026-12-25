#!/usr/bin/env bash
set -euo pipefail

if [ "$(uname -s)" != "Darwin" ]; then
  echo "[Error] このスクリプトは macOS (launchd) 専用です。"
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PYTHON_BIN="${SCRIPT_DIR}/.venv/bin/python"
LOG_DIR="${SCRIPT_DIR}/logs"
LABEL="com.pictureview.server"
LAUNCH_AGENTS_DIR="${HOME}/Library/LaunchAgents"
PLIST_PATH="${LAUNCH_AGENTS_DIR}/${LABEL}.plist"
UID_NUM="$(id -u)"

HOST="${HOST:-0.0.0.0}"
PORT="${PORT:-8000}"
AUTO_RELOAD="${AUTO_RELOAD:-1}"

if [ ! -x "$PYTHON_BIN" ]; then
  echo "[Error] Python 仮想環境 (${PYTHON_BIN}) が見つかりません。"
  echo "先に以下を実行してセットアップしてください:"
  echo "  cd \"${SCRIPT_DIR}\""
  echo "  python3 -m venv .venv"
  echo "  source .venv/bin/activate"
  echo "  pip install -r requirements.txt"
  exit 1
fi

# shellcheck source=scripts/common.sh
source "${SCRIPT_DIR}/scripts/common.sh"

mkdir -p "$LAUNCH_AGENTS_DIR" "$LOG_DIR"

# 既存サービスが動いている場合は先にアンロード
launchctl bootout "gui/${UID_NUM}/${LABEL}" 2>/dev/null \
  || launchctl unload "$PLIST_PATH" 2>/dev/null \
  || true

# Python 標準の plistlib で安全に LaunchAgent plist を生成
"$PYTHON_BIN" - "$PLIST_PATH" "$LABEL" "$PYTHON_BIN" "$SCRIPT_DIR" "$LOG_DIR" "$HOST" "$PORT" "$AUTO_RELOAD" <<'PYEOF'
import os
import plistlib
import sys
from pathlib import Path

plist_path, label, python_bin, work_dir, log_dir, host, port, auto_reload = sys.argv[1:9]

env_vars = {"PYTHONUNBUFFERED": "1"}
for key in (
    "ALLOWED_IPS",
    "EXTRA_ALLOWED_IPS",
    "PICTUREVIEW_WORKS_DIR",
    "PICTUREVIEW_CONFIG",
    "MAX_UPLOAD_SIZE_MB",
):
    val = os.environ.get(key, "").strip()
    if val:
        env_vars[key] = val

program_args = [
    "/usr/bin/caffeinate",
    "-i",
    python_bin,
    "-m",
    "uvicorn",
    "app.main:app",
    "--host",
    host,
    "--port",
    port,
]
if auto_reload not in ("0", "false", "False", "no", "NO"):
    program_args.extend(["--reload", "--reload-dir", "app"])

plist_data = {
    "Label": label,
    "ProgramArguments": program_args,
    "WorkingDirectory": work_dir,
    "EnvironmentVariables": env_vars,
    "RunAtLoad": True,
    "KeepAlive": True,
    "StandardOutPath": str(Path(log_dir) / "server.out.log"),
    "StandardErrorPath": str(Path(log_dir) / "server.err.log"),
}

with open(plist_path, "wb") as fp:
    plistlib.dump(plist_data, fp, fmt=plistlib.FMT_XML, sort_keys=False)
PYEOF

# LaunchAgent へ登録して即時起動
if launchctl bootstrap "gui/${UID_NUM}" "$PLIST_PATH" 2>/dev/null; then
  launchctl enable "gui/${UID_NUM}/${LABEL}" 2>/dev/null || true
  launchctl kickstart -k "gui/${UID_NUM}/${LABEL}" 2>/dev/null || true
else
  launchctl load -w "$PLIST_PATH"
fi

echo "============================================================"
echo "  PictureView 常時起動サービスを登録・起動しました"
echo "============================================================"
echo "  サービス名           : ${LABEL}"
echo "  設定ファイル         : ${PLIST_PATH}"
echo "  ログ出力先           : ${LOG_DIR}/"
print_access_urls "$PYTHON_BIN" "$PORT" "このMacからアクセス  "
echo ""
echo "  解除コマンド         : ./uninstall_service.sh"
echo "============================================================"
