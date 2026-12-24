"""Single-client localhost gateway for a dedicated rootless Olo session."""
from pathlib import Path
import os
import secrets
import socket
import sys
import threading
from websockets.sync.server import serve
from websockets.exceptions import ConnectionClosed
from input_probe import adapter

state = Path(os.environ["XDG_RUNTIME_DIR"]) / "chimera-olo-vnc"
exchange = state / "exchange"
assets = Path(sys.argv[1]).resolve()
address = "127.0.0.1:6080"
key = secrets.token_urlsafe(32)
busy = threading.Lock()


def session(peer):
    with peer:
        if not busy.acquire(False):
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


os.umask(0o077)
with serve(bridge, "127.0.0.1", 6080, process_request=request, compression=None,
           subprotocols=["olo-" + key], close_timeout=2) as web:
    with socket.socket(socket.AF_UNIX) as listener:
        listener.bind(str(state / "client.sock"))
        listener.listen(2)
        threading.Thread(target=local, args=(listener,), daemon=True).start()
        (state / "url").write_text("http://" + address + "/#" + key + "\n")
        web.serve_forever()
