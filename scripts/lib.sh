# Shared by start, stop, restart and web-start. Source from the repository root.
# OLO_NAME and OLO_PORT allow a second, independent instance.
name=${OLO_NAME:-chimera-olo-vnc}
port=${OLO_PORT:-6080}
[[ $name =~ ^[a-z0-9][a-z0-9-]*$ && $port =~ ^[0-9]+$ ]] || { echo "Invalid OLO_NAME or OLO_PORT" >&2; exit 1; }
state=${XDG_RUNTIME_DIR:?}/$name
image=${OLO_IMAGE:-localhost/chimera-olo-vnc:probe}

# Hold one lock per instance so two commands cannot interleave.
take_lock() {
    exec 9> "$XDG_RUNTIME_DIR/$name.lock"
    flock -w 60 9 || { echo "Another start or stop is running" >&2; exit 1; }
}

gateway_pid() {
    local pid
    [[ -s $state/pid ]] || return 1
    pid=$(< "$state/pid")
    [[ $pid =~ ^[0-9]+$ && -r /proc/$pid/cmdline ]] || return 1
    # The recorded number may belong to an unrelated process by now.
    # Chimera's grep finds nothing when given a /proc file directly.
    [[ $(tr '\0' ' ' < "/proc/$pid/cmdline") == *scripts/gateway.py* ]] || return 1
    [[ $(sed -n 's/^State:\t\(.\).*/\1/p' "/proc/$pid/status") != Z ]] || return 1
    echo "$pid"
}

stop_gateway() {
    local pid i
    if pid=$(gateway_pid); then
        kill "$pid" 2>/dev/null || true
        for i in {1..50}; do
            gateway_pid >/dev/null || break
            sleep 0.1
        done
        if gateway_pid >/dev/null; then kill -KILL "$pid" 2>/dev/null || true; fi
    fi
    rm -f -- "$state/pid" "$state/url" "$state/client.sock"
}

container_exists() { podman container exists "$name" 2>/dev/null; }

container_running() {
    [[ $(podman container inspect -f '{{.State.Running}}' "$name" 2>/dev/null) == true ]]
}

# Only remove a container created by this project from the expected session.
remove_container() {
    container_exists || return 0
    local mount
    mount=$(podman container inspect -f '{{range .Mounts}}{{if eq .Destination "/exchange"}}{{.Source}}{{end}}{{end}}' "$name" 2>/dev/null)
    if [[ $mount != "$state/exchange" ]]; then
        echo "Container $name does not belong to $state. Leaving it alone." >&2
        return 1
    fi
    podman stop --ignore -t 10 "$name" >/dev/null 2>&1 || true
    podman rm --ignore -f "$name" >/dev/null 2>&1
}
