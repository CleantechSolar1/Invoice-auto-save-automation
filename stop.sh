#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$SCRIPT_DIR/invoicing.pid"
STATUS_PID_FILE="$SCRIPT_DIR/status-ui.pid"

stop_process() {
    local pid_file="$1"
    local process_name="$2"
    if [ ! -f "$pid_file" ]; then
        return
    fi
    local pid
    pid="$(cat "$pid_file")"
    if kill -0 "$pid" 2>/dev/null; then
        echo "[*] Stopping $process_name (PID: $pid)..."
        kill -15 "$pid" 2>/dev/null || true
        for _ in {1..10}; do
            if ! kill -0 "$pid" 2>/dev/null; then break; fi
            sleep 1
        done
        if kill -0 "$pid" 2>/dev/null; then kill -9 "$pid" 2>/dev/null || true; fi
    fi
    rm -f "$pid_file"
}

stop_process "$PID_FILE" "invoice worker"
stop_process "$STATUS_PID_FILE" "status page"
echo "[✓] Invoice worker and status page stopped."
