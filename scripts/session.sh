#!/bin/sh
set -eu
umask 077
test "$(id -u)" != 0
test ! -e /dev/dri
for tool in cc clang cargo rustc git make; do
    if command -v "$tool"; then exit 1; fi
done
export HOME=/tmp/home XDG_RUNTIME_DIR=/exchange/run
export OLO_HEADLESS_RENDERER=software LIBGL_ALWAYS_SOFTWARE=1 GALLIUM_DRIVER=llvmpipe
export VK_LOADER_DRIVERS_SELECT='lvp*' LP_NUM_THREADS=2
export __EGL_VENDOR_LIBRARY_FILENAMES=/usr/share/glvnd/egl_vendor.d/50_mesa.json
export DBUS_SESSION_BUS_ADDRESS=unix:path=/exchange/run/bus
mkdir "$HOME" "$XDG_RUNTIME_DIR"
export XDG_CONFIG_HOME=$HOME/.config
mkdir -p "$XDG_CONFIG_HOME/olo"
echo '{"display":{"scale":1.0}}' > "$XDG_CONFIG_HOME/olo/app_server.json"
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
olo-bus "$DBUS_SESSION_BUS_ADDRESS" &
wait_for bus "$!"
olo-session --headless 1280x800 &
session=$!
wait_for olo-wayland-1-direct "$session"
export WAYLAND_DISPLAY=olo-wayland-1-direct
wayvnc -C /dev/null -u -d -R /exchange/view.sock &
vnc=$!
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
trap 'kill "$vnc" "$session" 2>/dev/null || true; exit 0' TERM INT
wait "$vnc"
exit 1
