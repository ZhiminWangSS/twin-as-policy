#!/bin/bash
set -eu
cd "$(dirname "$0")/../.."

PYTHON_BIN=${PYTHON_BIN:-python3}
export CONSOLE_PORT=${CONSOLE_PORT:-8000}
RELOC=mock
START=Go2
GO2_HOST=go2
GO2_PORT=8780
PROXY_PORT=7890
tunnel=true
console=true
share_proxy=false

die() { echo "$*" >&2; exit 1; }
while (( $# )); do
    case "$1" in
        --reloc) RELOC=${2:?missing relocalizer}; shift ;;
        --port) TAP_PORT=${2:?missing TAP port}; shift ;;
        --go2-host) GO2_HOST=${2:?missing SSH host}; shift ;;
        --go2-port) GO2_PORT=${2:?missing Go2 port}; shift ;;
        --start) START=${2:?missing waypoint}; shift ;;
        --share-proxy) share_proxy=true ;;
        --proxy-port) PROXY_PORT=${2:?missing proxy port}; share_proxy=true; shift ;;
        --no-tunnel) tunnel=false ;;
        --no-console) console=false ;;
        *) die "Unknown option: $1" ;;
    esac
    shift
done
case "$RELOC" in mock|codex|gpt) ;; *) die "Expected --reloc mock|codex|gpt" ;; esac
for port in "${TAP_PORT:-8780}" "$CONSOLE_PORT" "$GO2_PORT" "$PROXY_PORT"; do
    [[ $port =~ ^[1-9][0-9]{0,4}$ && $port -le 65535 ]] || die "Invalid port: $port"
done

port_free() {
    "$PYTHON_BIN" - "$1" <<'PY'
import socket, sys
with socket.socket() as sock:
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind(("127.0.0.1", int(sys.argv[1])))
        sock.listen()
    except OSError:
        sys.exit(1)
PY
}
if [[ -z ${TAP_PORT:-} ]]; then
    if port_free 8780; then TAP_PORT=8780
    elif port_free 8781; then TAP_PORT=8781
    else die "Neither TAP port 8780 nor 8781 is free"
    fi
else
    port_free "$TAP_PORT" || die "TAP port $TAP_PORT unavailable"
fi
if $console && [[ $CONSOLE_PORT == "$TAP_PORT" ]]; then
    die "Console and TAP ports must differ"
fi

ssh_pid=
pids=()
cleanup() {
    trap - INT TERM EXIT
    if [[ -n $ssh_pid ]]; then kill "$ssh_pid" 2>/dev/null || true; fi
    for pid in "${pids[@]}"; do kill "$pid" 2>/dev/null || true; done
    wait || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

"$PYTHON_BIN" -m server.run --host 127.0.0.1 --port "$TAP_PORT" --pages --reloc "$RELOC" --start "$START" &
pids+=("$!")
echo "TAP Health: http://127.0.0.1:$TAP_PORT/health"
if $console; then
    if port_free "$CONSOLE_PORT"; then
        "$PYTHON_BIN" -m http.server "$CONSOLE_PORT" --bind 127.0.0.1 &
        pids+=("$!")
    else
        echo "Console port $CONSOLE_PORT busy, skipping HTTP server" >&2
    fi
    echo "Console: http://127.0.0.1:$CONSOLE_PORT/interactive.html?ws=ws://127.0.0.1:$TAP_PORT/go2_odom"
fi
if $tunnel; then
    ssh_args=(-N -o ServerAliveInterval=15 -o ServerAliveCountMax=3 -o ExitOnForwardFailure=yes
        -R "${GO2_PORT}:127.0.0.1:${TAP_PORT}")
    if $share_proxy; then
        ssh_args+=(-R "${PROXY_PORT}:127.0.0.1:${PROXY_PORT}")
    fi
    echo "Go2 tunnel: $GO2_HOST:$GO2_PORT -> localhost:$TAP_PORT"
    if $share_proxy; then
        echo "Go2 Proxy: export https_proxy=http://127.0.0.1:$PROXY_PORT http_proxy=http://127.0.0.1:$PROXY_PORT"
    fi
fi
echo "On $GO2_HOST: deploy/go2/run_thin_client.sh --server http://127.0.0.1:$GO2_PORT"

# Keep SSH a direct child so cleanup can stop it even during reconnects.
retry_at=0
while true; do
    for pid in "${pids[@]}"; do
        if ! kill -0 "$pid" 2>/dev/null; then
            wait "$pid"
            die "Service $pid exited"
        fi
    done
    if $tunnel; then
        if [[ -n $ssh_pid ]] && ! kill -0 "$ssh_pid" 2>/dev/null; then
            wait "$ssh_pid" || true
            ssh_pid=
            retry_at=$((SECONDS + 3))
            echo "SSH disconnected. Retrying in 3s." >&2
        fi
        if [[ -z $ssh_pid ]] && (( SECONDS >= retry_at )); then
            ssh "${ssh_args[@]}" "$GO2_HOST" &
            ssh_pid=$!
        fi
    fi
    sleep 1
done
