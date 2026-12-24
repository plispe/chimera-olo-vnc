#!/bin/sh
set -eu
umask 077
test "$(id -u)" != 0
test ! -e /dev/dri
for tool in cc clang cargo rustc git make; do
    if command -v "$tool"; then exit 1; fi
done
# Only the web image has a gateway. It must not start without a password.
web=/opt/olo/web/gateway.py
if test -f "$web"; then
    secret=/run/secrets/olo-password
    if test -n "${OLO_PASSWORD-}"; then
        secret=/exchange/password
        printf %s "$OLO_PASSWORD" > "$secret"
    elif test ! -f "$secret"; then
        echo "Set a password with -e OLO_PASSWORD or --secret olo-password" >&2
        exit 2
    fi
    python3 -B "$web" check "$secret" || exit 2
fi
unset OLO_PASSWORD
export HOME=/tmp/home XDG_RUNTIME_DIR=/exchange/run
export OLO_HEADLESS_RENDERER=software LIBGL_ALWAYS_SOFTWARE=1 GALLIUM_DRIVER=llvmpipe
export VK_LOADER_DRIVERS_SELECT='lvp*' LP_NUM_THREADS=2
export __EGL_VENDOR_LIBRARY_FILENAMES=/usr/share/glvnd/egl_vendor.d/50_mesa.json
export DBUS_SESSION_BUS_ADDRESS=unix:path=/exchange/run/bus
# `podman restart` keeps the exchange directory. Its old sockets are dead.
rm -rf /exchange/run /exchange/ready /exchange/view.sock
mkdir -p "$HOME" "$XDG_RUNTIME_DIR"
export XDG_CONFIG_HOME=$HOME/.config
mkdir -p "$XDG_CONFIG_HOME/olo"
# The account has no password, so a lock could never be opened. The image has
# no screen saver and there is no display to switch off.
cat > "$XDG_CONFIG_HOME/olo/app_server.json" <<'JSON'
{"display":{"scale":1.0},
 "screen_saver":{"enabled":false},
 "power":{"display_off_minutes":0,"sleep_minutes":0,"lock_on_display_off":false},
 "security":{"never_lock_by_itself":true}}
JSON
cd "$XDG_RUNTIME_DIR"
wait_for() {
    count=0
    until test -S "$1"; do
        kill -0 "$2" || exit 1
        count=$((count+1))
        if test "$count" -gt 100; then echo "Missing $1" >&2; exit 1; fi
        sleep 0.1
    done
}
bus= session= vnc= gateway=
finish() {
    trap '' TERM INT
    rm -f /exchange/ready
    for pid in $gateway $vnc $session $bus; do kill "$pid" 2>/dev/null || true; done
    # Let Olo close its programs. The init process ends whatever is left.
    count=0
    while kill -0 "$session" 2>/dev/null && test "$count" -lt 50; do
        count=$((count+1)); sleep 0.1
    done
    exit "$1"
}
trap 'echo "Session stopping"; finish 0' TERM INT
start_vnc() {
    rm -f /exchange/view.sock
    WAYLAND_DISPLAY=olo-wayland-1-direct wayvnc -C /dev/null -u -d -R /exchange/view.sock &
    vnc=$!
}
start_gateway() {
    python3 -B "$web" container "$secret" &
    gateway=$!
}
olo-bus "$DBUS_SESSION_BUS_ADDRESS" &
bus=$!
wait_for bus "$bus"
olo-session --headless 1280x800 &
session=$!
wait_for olo-wayland-1-direct "$session"
start_vnc
wait_for /exchange/view.sock "$vnc"
sleep 2
kill -0 "$session"
kill -0 "$vnc"
for program in olo-deskbar olo-tracker; do
    found=false
    for exe in /proc/[0-9]*/exe; do
        if test "$(readlink "$exe" || true)" = "/opt/olo/bin/$program"; then found=true; fi
    done
    "$found" || { echo "Missing $program" >&2; exit 1; }
done
export WAYLAND_DISPLAY=wayland-1 OLO_SOCKET=$XDG_RUNTIME_DIR/olo-wayland-1.sock
olo-terminal -e /bin/sh -i &
touch /exchange/ready
if test -f "$web"; then start_gateway; fi
# olo-session restarts a crashed compositor itself, and the programs live on.
# WayVNC loses its connection then and has to follow.
retries=0 quiet=0
while :; do
    sleep 1 &
    wait "$!" || true
    kill -0 "$session" 2>/dev/null || { echo "olo-session ended" >&2; finish 1; }
    kill -0 "$bus" 2>/dev/null || { echo "olo-bus ended" >&2; finish 1; }
    failed=
    kill -0 "$vnc" 2>/dev/null || failed=WayVNC
    if test -n "$gateway" && ! kill -0 "$gateway" 2>/dev/null; then failed="$failed gateway"; fi
    if test -z "$failed"; then
        quiet=$((quiet+1))
        if test "$quiet" -gt 60; then retries=0; fi
        continue
    fi
    quiet=0 retries=$((retries+1))
    if test "$retries" -gt 10; then echo "Giving up on $failed" >&2; finish 1; fi
    echo "Ended: $failed. Starting again ($retries)" >&2
    case $failed in *WayVNC*) start_vnc ;; esac
    case $failed in *gateway*) start_gateway ;; esac
done
