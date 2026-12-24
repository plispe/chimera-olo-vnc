"""Read one raw frame from our own private, view-only UNIX socket."""
import socket
import struct
import sys
import time

from PIL import Image, ImageChops, ImageStat


def capture(conn, expected):
    def read(size):
        data = bytearray()
        while len(data) < size:
            block = conn.recv(size - len(data))
            if not block:
                raise EOFError("RFB connection closed")
            data.extend(block)
        return bytes(data)

    version = read(12)
    if version != b"RFB 003.008\n":
        raise ValueError(version)
    conn.sendall(version)
    if 1 not in read(read(1)[0]):
        raise ValueError("Expected private RFB test socket")
    conn.sendall(b"\x01")
    if read(4) != bytes(4):
        raise ValueError("RFB handshake failed")
    conn.sendall(b"\x01")
    width, height, length = struct.unpack(">HH16xI", read(24))
    if (width, height) != (1280, 800) or length > 4096:
        raise ValueError((width, height, length))
    read(length)
    conn.sendall(struct.pack(">B3xBBBBHHHBBB3x", 0, 32, 24, 0, 1, 255, 255, 255, 16, 8, 0))
    conn.sendall(struct.pack(">BxHi", 2, 1, 0))
    for _ in range(20):
        conn.sendall(struct.pack(">BBHHHH", 3, 0, 0, 0, width, height))
        kind, count = struct.unpack(">BxH", read(4))
        if kind or not 1 <= count <= 4096:
            raise ValueError((kind, count))
        image = Image.new("RGB", (width, height))
        for _ in range(count):
            x, y, w, h, encoding = struct.unpack(">HHHHi", read(12))
            if encoding or not w or not h or x + w > width or y + h > height:
                raise ValueError((x, y, w, h, encoding))
            image.paste(Image.frombytes("RGB", (w, h), read(w * h * 4), "raw", "BGRX"), (x, y))
        error = ImageStat.Stat(ImageChops.difference(image, expected)).mean if expected is not None else [0]
        if max(error) < 1 and any(lo != hi for lo, hi in image.getextrema()):
            return image
        time.sleep(0.1)
    if expected is None:
        raise ValueError("No nonuniform RFB frame")
    raise ValueError(f"Frame differs from Olo screenshot, mean error {error}")


if __name__ == "__main__":
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(8)
        client.connect(sys.argv[1])
        reference = Image.open(sys.argv[3]).convert("RGB") if len(sys.argv) > 3 else None
        capture(client, reference).save(sys.argv[2])
        print("RFB frame:", sys.argv[2])
