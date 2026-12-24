"""Single-client gateway for a dedicated rootless Olo session.

gateway.py host ASSETS STATE PORT CONTAINER   on the host, for scripts/start
gateway.py container PASSWORD_FILE            inside the web image
gateway.py check PASSWORD_FILE                refuse a missing or weak password
gateway.py health                             does the desktop still answer?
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
from vncauth import exactly, greet

os.umask(0o077)
HERE = Path(__file__).resolve().parent
busy = threading.Lock()
failures = threading.Lock()
strangers = threading.BoundedSemaphore(8)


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


def session(peer, password=None):
    placed = False

    def place():
        # A reloaded page arrives before its old connection has closed.
        nonlocal placed
        placed = busy.acquire(timeout=3)
        return placed

    with peer:
        # Before taking the only place, so a silent stranger cannot hold it.
        if not strangers.acquire(timeout=3):
            return
        try:
            peer.settimeout(15)
            greet(peer, password, throttle, place)
            peer.settimeout(None)
        except (OSError, EOFError, ValueError) as error:
            if placed:
                busy.release()
            if not isinstance(error, EOFError):
                print("Client not admitted:", error, flush=True)
            return
        finally:
            strangers.release()
        if not placed and not place():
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


def local(listener, password=None):
    while True:
        peer, _ = listener.accept()
        if peer.family == socket.AF_INET:
            peer.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            # A client that vanished must not block the next one for hours.
            peer.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            for option, value in ((socket.TCP_KEEPIDLE, 20), (socket.TCP_KEEPINTVL, 10), (socket.TCP_KEEPCNT, 3)):
                peer.setsockopt(socket.IPPROTO_TCP, option, value)
        threading.Thread(target=session, args=(peer, password), daemon=True).start()


def health():
    """Ask each part for an answer. An open port alone proves nothing."""
    def ask(what, family, address, talk):
        try:
            with socket.socket(family) as conn:
                conn.settimeout(4)
                conn.connect(address)
                if talk(conn):
                    return True
                print(what, "gave a wrong answer")
        except (OSError, EOFError) as error:
            print(what, "does not answer:", error or type(error).__name__)
        return False

    def olo(conn):
        conn.sendall(b'{"type": "own_input"}\n')
        return b'"ok"' in conn.recv(4096)

    def page_answers(conn):
        conn.sendall(b"GET / HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n")
        return conn.recv(4096).startswith(b"HTTP/1.1 200")

    def greeting(conn):
        return exactly(conn, 12) == b"RFB 003.008\n"

    return all([
        ask("Olo", socket.AF_UNIX, "/exchange/run/olo-wayland-1.sock", olo),
        ask("WayVNC", socket.AF_UNIX, "/exchange/view.sock", greeting),
        ask("The web page", socket.AF_INET, ("127.0.0.1", 6080), page_answers),
        ask("The VNC port", socket.AF_INET, ("127.0.0.1", 5900), greeting)])


def allowed_host(value):
    """Loopback names only. This is plain HTTP, so remote use needs a tunnel."""
    if mode == "host":
        return value == f"127.0.0.1:{port}"
    return re.fullmatch(r"(127\.0\.0\.1|localhost)(:[0-9]{1,5})?", value) is not None


def throttle():
    """One wrong guess per second, however many connections make them."""
    with failures:
        time.sleep(1)


def authentic(value):
    if secrets.compare_digest(value.encode(), key.encode()):
        return True
    throttle()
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
    if mode == "health":
        sys.exit(0 if health() else 1)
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
        # The published host ports decide who can reach these.
        with listen("0.0.0.0") as web, socket.create_server(("0.0.0.0", 5900)) as vnc:
            threading.Thread(target=local, args=(vnc, bytes.fromhex(key)), daemon=True).start()
            print("Ready: web on container port 6080, VNC on 5900", flush=True)
            web.serve_forever()
