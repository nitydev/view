#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

HOST="${HOST:-0.0.0.0}"
PORT="${PORT:-8000}"

if [ -x ".venv/bin/python" ]; then
  PYTHON_BIN=".venv/bin/python"
elif [ -x ".venv/Scripts/python.exe" ]; then
  PYTHON_BIN=".venv/Scripts/python.exe"
else
  echo "[Error] Python 仮想環境 (.venv) が見つかりません。"
  echo "以下のコマンドでセットアップしてください:"
  echo "  python3 -m venv .venv"
  echo "  source .venv/bin/activate"
  echo "  pip install -r requirements.txt"
  exit 1
fi

# shellcheck source=scripts/common.sh
source "${SCRIPT_DIR}/scripts/common.sh"

echo "============================================================"
echo "  PictureView ローカルWeb画像ビューアー 起動"
echo "============================================================"
print_access_urls "$PYTHON_BIN" "$PORT" "このPCからアクセス   "
echo "  停止方法             : Ctrl + C"
echo "============================================================"
echo ""

exec "$PYTHON_BIN" -m uvicorn app.main:app --host "$HOST" --port "$PORT"
