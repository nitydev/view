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

get_local_ip() {
  local ip=""
  if command -v ipconfig >/dev/null 2>&1; then
    ip="$(ipconfig getifaddr en0 2>/dev/null || true)"
    if [ -z "$ip" ]; then
      ip="$(ipconfig getifaddr en1 2>/dev/null || true)"
    fi
  fi

  if [ -z "$ip" ]; then
    ip="$("$PYTHON_BIN" -c '
import socket
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
try:
    s.connect(("10.255.255.255", 1))
    print(s.getsockname()[0])
except Exception:
    print("")
finally:
    s.close()
' 2>/dev/null || true)"
  fi

  echo "$ip"
}

LOCAL_IP="$(get_local_ip)"

echo "============================================================"
echo "  PictureView ローカルWeb画像ビューアー 起動"
echo "============================================================"
echo "  このPCからアクセス   : http://127.0.0.1:${PORT}"
if [ -n "$LOCAL_IP" ]; then
  echo "  スマホ・タブレット用 : http://${LOCAL_IP}:${PORT}"
else
  echo "  スマホ・タブレット用 : http://<このMacのローカルIP>:${PORT}"
fi
echo "  停止方法             : Ctrl + C"
echo "============================================================"
echo ""

exec "$PYTHON_BIN" -m uvicorn app.main:app --host "$HOST" --port "$PORT"
