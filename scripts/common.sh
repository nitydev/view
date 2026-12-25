#!/usr/bin/env bash
# Shared helpers for start.sh and install_service.sh.

get_local_ip() {
  local python_bin="$1"
  local ip=""

  if command -v ipconfig >/dev/null 2>&1; then
    ip="$(ipconfig getifaddr en0 2>/dev/null || true)"
    if [ -z "$ip" ]; then
      ip="$(ipconfig getifaddr en1 2>/dev/null || true)"
    fi
  fi

  if [ -z "$ip" ]; then
    ip="$("$python_bin" -c '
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

print_access_urls() {
  local python_bin="$1"
  local port="$2"
  local pc_label="$3"
  local local_ip
  local_ip="$(get_local_ip "$python_bin")"

  echo "  ${pc_label}: http://127.0.0.1:${port}"
  if [ -n "$local_ip" ]; then
    echo "  スマホ・タブレット用 : http://${local_ip}:${port}"
  else
    echo "  スマホ・タブレット用 : http://<このMacのローカルIP>:${port}"
  fi
}
