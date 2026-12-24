"""Single-client gateway for a dedicated rootless Olo session.

gateway.py host ASSETS STATE PORT CONTAINER   on the host, for scripts/start
gateway.py container PASSWORD_FILE            inside the web image
gateway.py check PASSWORD_FILE                refuse a missing or weak password
"""
from pathlib import Path
import os
import re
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
HERE = Path(__file__).resolve().parent
busy = threading.Lock()
failures = threading.Lock()


def read_password(path):
    """The password of the web image. Without a usable one nothing may listen."""
    raw = Path(path).read_bytes().rstrip(b"\r\n")
    if len(raw.decode()) < 8:
        raise ValueError(f"it has {len(raw.decode())} characters and needs at least 8. "
                         "Remove this container and run it again with a longer one")
    if len(raw) > 256:
        raise ValueError("it is longer than 256 bytes")
    return raw.hex()


def private_key(state):
    """Keep one key until scripts/stop, so an open tab survives a restart."""
    path = state / "key"
    if not path.exists():
        path.write_text(secrets.token_urlsafe(32))
    value = path.read_text()
    if len(value) != 43:
        raise ValueError(f"Damaged key file {path}")
    return value


def desktop_pid(container):
    result = subprocess.run(["podman", "container", "inspect", "-f", "{{.State.Pid}}", container],
                            capture_output=True, text=True)
    return int(result.stdout.strip() or 0)


def follow_container(container):
    """Do not outlive the desktop. Allow time for `podman restart`."""
    while True:
        deadline = time.monotonic() + 20
        while not (pid := desktop_pid(container)):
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


def allowed_host(value):
    """Loopback names only. This is plain HTTP, so remote use needs a tunnel."""
    if mode == "host":
        return value == f"127.0.0.1:{port}"
    return re.fullmatch(r"(127\.0\.0\.1|localhost)(:[0-9]{1,5})?", value) is not None


def authentic(value):
    if secrets.compare_digest(value.encode(), key.encode()):
        return True
    # One wrong guess per second, however many connections make them.
    with failures:
        time.sleep(1)
    return False


def request(conn, req):
    host = req.headers.get("Host", "")
    if not allowed_host(host):
        return conn.respond(403, "Open this page through 127.0.0.1 or an SSH tunnel to it")
    if req.path == "/rfb":
        protocol = req.headers.get("Sec-WebSocket-Protocol", "")
        if req.headers.get("Origin") != "http://" + host or not authentic(protocol.removeprefix("olo-")):
            return conn.respond(403, "Access denied")
        return None
    if req.path == "/login":
        good = authentic(req.headers.get("Authorization", "").removeprefix("Bearer "))
        return conn.respond(200 if good else 403, "")
    if req.path == "/":
        text = page.read_text().replace("LOGIN_MODE", mode)
        mime = "text/html"
    elif req.path.startswith(("/core/", "/vendor/")) and req.path.endswith(".js"):
        file = (assets / req.path[1:]).resolve()
        if not file.is_relative_to(assets) or not file.is_file():
            return conn.respond(404, "Missing asset")
        text = file.read_text()
        mime = "text/javascript"
    else:
        return conn.respond(404, "Not found")
    response = conn.respond(200, text)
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


def listen(address):
    return serve(bridge, address, port, process_request=request, compression=None,
                 subprotocols=["olo-" + key], close_timeout=2)


def run_host(state, container):
    def leave(signum, frame):
        for item in ("url", "client.sock"):
            (state / item).unlink(missing_ok=True)
        os._exit(0)

    with listen("127.0.0.1") as web, socket.socket(socket.AF_UNIX) as listener:
        # The port is ours now, so a socket left here belongs to a dead gateway.
        (state / "client.sock").unlink(missing_ok=True)
        listener.bind(str(state / "client.sock"))
        listener.listen(2)
        signal.signal(signal.SIGTERM, leave)
        threading.Thread(target=local, args=(listener,), daemon=True).start()
        threading.Thread(target=follow_container, args=(container,), daemon=True).start()
        (state / "url").write_text(f"http://127.0.0.1:{port}/#{key}\n")
        web.serve_forever()


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "host":
        assets = Path(sys.argv[2]).resolve()
        state = Path(sys.argv[3])
        port = int(sys.argv[4])
        page = HERE.parent / "web/index.html"
        exchange = state / "exchange"
        key = private_key(state)
        run_host(state, sys.argv[5])
    try:
        key = read_password(sys.argv[2])
    except (OSError, ValueError) as error:
        # Never print the value itself.
        sys.exit(f"Password not accepted: {error if type(error) is ValueError else type(error).__name__}")
    if mode == "container":
        assets = HERE / "noVNC"
        page = HERE / "index.html"
        exchange = Path("/exchange")
        port = 6080
        # The published host port decides who can reach this.
        with listen("0.0.0.0") as web:
            print("Web gateway ready on container port 6080", flush=True)
            web.serve_forever()
