"""Single-client localhost gateway for a dedicated rootless Olo session."""
from pathlib import Path
import os
import secrets
import select
import signal
import socket
import subprocess
import sys
import threading
import time
from websockets.sync.server import serve
from websockets.exceptions import ConnectionClosed
from input_probe import adapter

os.umask(0o077)
assets = Path(sys.argv[1]).resolve()
state = Path(sys.argv[2])
port = int(sys.argv[3])
container = sys.argv[4]
exchange = state / "exchange"
address = f"127.0.0.1:{port}"
busy = threading.Lock()


def private_key():
    """Keep one key until scripts/stop, so an open tab survives a restart."""
    path = state / "key"
    if not path.exists():
        path.write_text(secrets.token_urlsafe(32))
    value = path.read_text()
    if len(value) != 43:
        raise ValueError(f"Damaged key file {path}")
    return value


def desktop_pid():
    result = subprocess.run(["podman", "container", "inspect", "-f", "{{.State.Pid}}", container],
                            capture_output=True, text=True)
    return int(result.stdout.strip() or 0)


def follow_container():
    """Do not outlive the desktop. Allow time for `podman restart`."""
    while True:
        deadline = time.monotonic() + 20
        while not (pid := desktop_pid()):
            if time.monotonic() > deadline:
                print("No desktop to serve. See podman logs", container, flush=True)
                os.kill(os.getpid(), signal.SIGTERM)
                return
            time.sleep(1)
        try:
            process = os.pidfd_open(pid)
        except ProcessLookupError:
            continue
        select.select([process], [], [])
        os.close(process)
        print("Desktop container ended", flush=True)


def leave(signum, frame):
    for item in ("url", "client.sock"):
        (state / item).unlink(missing_ok=True)
    os._exit(0)


key = private_key()


def session(peer):
    with peer:
        # A reloaded page arrives before its old connection has closed.
        if not busy.acquire(timeout=3):
            return
        try:
            with socket.socket(socket.AF_UNIX) as server, socket.socket(socket.AF_UNIX) as ipc:
                ipc.settimeout(4)
                ipc.connect(str(exchange / "run/olo-wayland-1.sock"))
                server.connect(str(exchange / "view.sock"))
                adapter(peer, server, ipc)
        except (OSError, EOFError, ValueError, RuntimeError) as error:
            print("Session ended:", error, flush=True)
        finally:
            busy.release()


def local(listener):
    while True:
        peer, _ = listener.accept()
        threading.Thread(target=session, args=(peer,), daemon=True).start()


def request(conn, req):
    if req.headers.get("Host") != address:
        return conn.respond(403, "Invalid host")
    if req.path == "/rfb":
        protocol = req.headers.get("Sec-WebSocket-Protocol", "")
        if req.headers.get("Origin") != "http://" + address or not secrets.compare_digest(
                protocol.encode(), ("olo-" + key).encode()):
            return conn.respond(403, "Private link required")
        return None
    if req.path == "/":
        file = Path(__file__).resolve().parents[1] / "web/index.html"
        mime = "text/html"
    elif req.path.startswith(("/core/", "/vendor/")) and req.path.endswith(".js"):
        file = (assets / req.path[1:]).resolve()
        if not file.is_relative_to(assets) or not file.is_file():
            return conn.respond(404, "Missing asset")
        mime = "text/javascript"
    else:
        return conn.respond(404, "Not found")
    response = conn.respond(200, file.read_text())
    del response.headers["Content-Type"]
    response.headers["Content-Type"] = mime + "; charset=utf-8"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    return response


def bridge(ws):
    peer, relay = socket.socketpair()
    threading.Thread(target=session, args=(peer,), daemon=True).start()

    def send():
        try:
            while data := relay.recv(65536):
                ws.send(data)
        except (ConnectionClosed, OSError):
            pass
        finally:
            ws.close()

    with relay:
        threading.Thread(target=send, daemon=True).start()
        try:
            for data in ws:
                if not isinstance(data, bytes):
                    break
                relay.sendall(data)
        except (ConnectionClosed, OSError):
            pass
        finally:
            relay.shutdown(socket.SHUT_RDWR)


with serve(bridge, "127.0.0.1", port, process_request=request, compression=None,
           subprotocols=["olo-" + key], close_timeout=2) as web:
    with socket.socket(socket.AF_UNIX) as listener:
        # The port is ours now, so a socket left here belongs to a dead gateway.
        (state / "client.sock").unlink(missing_ok=True)
        listener.bind(str(state / "client.sock"))
        listener.listen(2)
        signal.signal(signal.SIGTERM, leave)
        threading.Thread(target=local, args=(listener,), daemon=True).start()
        threading.Thread(target=follow_container, daemon=True).start()
        (state / "url").write_text("http://" + address + "/#" + key + "\n")
        web.serve_forever()
