import socket
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from input_probe import adapter, pointer, verify


class InputTests(unittest.TestCase):
    def test_bounds(self):
        for x, y in [(0, 0), (1279, 799)]:
            self.assertEqual(pointer(0, 0, x, y), [dict(type="move", x=x, y=y)])
        for mask, x, y in [(0, 1280, 0), (0, 0, 800), (128, 0, 0)]:
            with self.assertRaises(ValueError):
                pointer(0, mask, x, y)

    def test_no_ipc_passthrough(self):
        peer, client = socket.socketpair()
        server, backend = socket.socketpair()
        ipc, olo = socket.socketpair()
        with client, server, backend, olo:
            ipc.settimeout(1)
            peer.settimeout(1)
            olo.sendall(b'{"type":"ok"}\n')
            backend.sendall(b"RFB 003.008\n\x01\x01" + bytes(4)
                            + struct.pack(">HHB15xI", 1280, 800, 32, 0)
                            + struct.pack(">BxHHHHHi", 0, 1, 0, 0, 2, 1, 0) + b"\0\0\0\0\1\1\1\1")
            client.sendall(b'\x01{"type":"list_windows"}\n')
            with self.assertRaisesRegex(ValueError, "Unsupported client message"):
                adapter(peer, server, ipc)
            self.assertEqual(olo.recv(1024), b'{"type": "own_input"}\n')
            self.assertEqual(olo.recv(1), b"")

    def test_disconnect(self):
        stream = (b"\x1b[<0;2;3M\x1b[<32;8;3M\x1b[<0;8;3m"
                  b"\x1b[<0;2;3M\x1b[<0;2;3m\x1b[<64;2;3Mvnc42\n")
        verify(stream)
        for bad in [stream.replace(b"vnc", b"VNC"), stream.replace(b"\x1b[<0;8;3m", b"")]:
            with self.assertRaises(ValueError):
                verify(bad)
