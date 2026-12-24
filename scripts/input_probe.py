"""Local RFB 3.8 adapter for a 1280x800 session."""
import contextlib
import json
from pathlib import Path
import socket
import struct
import sys
import threading
import re
import time

import cursor
from keyboard import Keyboard
from vncauth import exactly, greet


def pointer(old, mask, x, y):
    if x >= 1280 or y >= 800 or mask & 128:
        raise ValueError("Invalid pointer")
    events = [dict(type="move", x=x, y=y)]
    for bit, code in [(1, 272), (2, 274), (4, 273)]:
        if (old ^ mask) & bit:
            events.append(dict(type="button", button=code, pressed=bool(mask & bit)))
    for bit, dx, dy in [(8, 0, -40), (16, 0, 40), (32, -40, 0), (64, 40, 0)]:
        if mask & ~old & bit:
            events.extend([dict(type="scroll", dx=dx, dy=dy), dict(type="scroll", dx=0, dy=0)])
    return events


@contextlib.contextmanager
def closing_event(event):
    try:
        yield
    finally:
        event.set()


def first_picture(server):
    """Wait until WayVNC has captured the desktop. Return its ServerInit.

    Its first client gets a plain grey frame, then only what changes.
    """
    start = exactly(server, 24)
    width, height, bits, length = struct.unpack(">HHB15xI", start)
    if (width, height, bits) != (1280, 800, 32) or length > 4096:
        raise ValueError("Unexpected WayVNC display")
    start += exactly(server, length)
    server.sendall(struct.pack(">BxHi", 2, 1, 0))
    for _ in range(20):
        server.sendall(struct.pack(">BBHHHH", 3, 0, 0, 0, width, height))
        plain = True
        for _ in range(struct.unpack(">xxH", exactly(server, 4))[0]):
            w, h, encoding = struct.unpack(">4xHHi", exactly(server, 12))
            if encoding or w > width or h > height:
                raise ValueError("Unexpected WayVNC frame")
            pixels = exactly(server, w * h * 4)
            plain = plain and pixels == pixels[:4] * (w * h)
        if not plain:
            break
        time.sleep(0.05)
    return start


def adapter(peer, server, ipc):
    """Serve a client that has passed greet()."""
    sending = threading.Lock()
    closed = threading.Event()

    def send(data):
        with sending:
            server.sendall(data)

    def refresh():
        """Ask for whole frames soon after connecting.

        WayVNC may still hold a picture from before nobody was watching.
        """
        for delay in (0.3, 0.7, 2):
            if closed.wait(delay):
                return
            try:
                send(struct.pack(">BBHHHH", 3, 0, 0, 0, 1280, 800))
            except OSError:
                return

    def forward():
        try:
            while data := server.recv(65536):
                peer.sendall(data)
        except OSError:
            pass
        finally:
            try:
                peer.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    with closing_event(closed), peer, ipc, ipc.makefile("rb") as replies, peer.makefile("rb") as incoming:
        def request(**msg):
            ipc.sendall(json.dumps(msg).encode() + b"\n")
            if json.loads(replies.readline(4096)) != {"type": "ok"}:
                raise RuntimeError("Olo rejected input")

        def read(n):
            data = incoming.read(n)
            if len(data) != n:
                raise EOFError("Short RFB message")
            return data

        request(type="own_input")
        # WayVNC listens on a private socket and asks for no password.
        server.settimeout(5)
        send(exactly(server, 12))
        if 1 not in exactly(server, exactly(server, 1)[0]):
            raise ValueError("Unexpected WayVNC security")
        send(b"\x01")
        if exactly(server, 4) != bytes(4):
            raise ValueError("WayVNC refused the connection")
        # Whether the client wants to share is not its choice: one at a time.
        read(1)
        send(b"\x01")
        picture = first_picture(server)
        pixel_format = picture[4:20]
        peer.sendall(picture)
        server.settimeout(None)
        threading.Thread(target=forward, daemon=True).start()
        mask = 0
        keys = Keyboard()
        wants_cursor = started = False
        while kind := incoming.read(1):
            if kind == b"\x00":
                message = read(19)
                pixel_format = message[3:]
                send(kind + message)
            elif kind == b"\x02":
                count = struct.unpack(">xH", read(3))[0]
                if count > 256:
                    raise ValueError("Too many encodings")
                wants_cursor = cursor.ENCODING in struct.unpack(f">{count}i", read(4 * count))
                # Avoid extensions with additional client message types.
                send(struct.pack(">BxHi", 2, 1, 0))
            elif kind == b"\x06":
                size = struct.unpack(">3xI", read(7))[0]
                if size > 65536:
                    raise ValueError("Clipboard too large")
                read(size)
            elif kind == b"\x03":
                message = read(9)
                if not started:
                    # WayVNC has nothing to say before the first request, so
                    # this cannot land in the middle of one of its messages.
                    started = True
                    if wants_cursor:
                        peer.sendall(cursor.shape(pixel_format))
                    threading.Thread(target=refresh, daemon=True).start()
                send(kind + message)
            elif kind == b"\x04":
                down, symbol = struct.unpack(">B2xI", read(7))
                if down > 1:
                    raise ValueError("Unsupported key")
                if events := keys.event(symbol, bool(down)):
                    request(type="synthetic", events=events)
            elif kind == b"\x05":
                buttons, x, y = struct.unpack(">BHH", read(5))
                # Some clients report the back button or a point past the edge.
                buttons, x, y = buttons & 127, min(x, 1279), min(y, 799)
                request(type="synthetic", events=pointer(mask, buttons, x, y))
                mask = buttons
            else:
                raise ValueError("Unsupported client message")


def run(root, disconnect):
    from PIL import Image
    from rfb import capture

    env = json.loads((root / "desks/probe/env.json").read_text())
    path = Path(env["OLO_SOCKET"]).resolve()
    if not path.is_relative_to(root) or not path.is_socket():
        raise ValueError(f"Unexpected test socket {path}")
    with socket.socket(socket.AF_UNIX) as server, socket.socket(socket.AF_UNIX) as ipc:
        server.settimeout(10)
        ipc.settimeout(3)
        server.connect(str(root / "view.sock"))
        ipc.connect(str(path))
        client, peer = socket.socketpair()
        errors = []

        def serve():
            try:
                greet(peer)
                adapter(peer, server, ipc)
            except Exception as exc:
                errors.append(exc)

        worker = threading.Thread(target=serve)
        worker.start()
        with client:
            client.settimeout(8)
            capture(client, Image.open(root / "terminal.png").convert("RGB"))
            if disconnect == "shift":
                client.sendall(struct.pack(">BB2xI", 4, 1, 0xffe1))
            elif disconnect == "drop":
                client.sendall(struct.pack(">BBHH", 5, 1, 640, 400))
                client.sendall(struct.pack(">BBHH", 5, 1, 680, 400))
            elif disconnect == "reconnect":
                for mask in (0, 1, 0, 8, 0):
                    client.sendall(struct.pack(">BBHH", 5, mask, 640, 400))
                for symbol in [*map(ord, "vnc42"), 0xff0d]:
                    for pressed in (1, 0):
                        client.sendall(struct.pack(">BB2xI", 4, pressed, symbol))
            else:
                raise ValueError(disconnect)
        worker.join(4)
        if errors:
            raise errors[0]
        if worker.is_alive():
            raise TimeoutError("Input connection did not close")


def verify(answer):
    # Terminal reports SGR mouse positions in cells, which depend on font metrics.
    records = re.findall(rb"\x1b\[<(\d+);(\d+);(\d+)([Mm])", answer)
    tail = re.sub(rb"\x1b\[<\d+;\d+;\d+[Mm]", b"", answer)
    events = [code + state for code, x, y, state in records]
    if events != [b"0M", b"32M", b"0m", b"0M", b"0m", b"64M"] or tail != b"vnc42\n":
        raise ValueError(f"Unexpected Terminal input {answer!r}")
    points = [(int(x), int(y)) for _, x, y, _ in records]
    start, end = points[:2]
    if end[0] <= start[0] or end[1] != start[1] or points[2:] != [end, start, start, start]:
        raise ValueError(f"Unexpected drag or release {points}")


if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    run(root, sys.argv[2])
    if sys.argv[2] == "reconnect":
        for _ in range(50):
            answer = root / "answer"
            if answer.exists() and answer.stat().st_size:
                break
            time.sleep(0.1)
        verify(answer.read_bytes())
        print("Terminal confirmed drag, disconnect release, click, scroll and vnc42")
