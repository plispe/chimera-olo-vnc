import socket
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from vncauth import SBOX, answer, des, exactly, greet


class VncAuthTests(unittest.TestCase):
    def test_des(self):
        for key, plain, cipher in [("133457799bbcdff1", "0123456789abcdef", "85e813540f0ab405"),
                                   ("0000000000000000", "0000000000000000", "8ca64de9c1b123a7"),
                                   ("ffffffffffffffff", "ffffffffffffffff", "7359b2163e4edc58"),
                                   ("0123456789abcdef", "4e6f772069732074", "3fa40e8a984d4815")]:
            self.assertEqual(des(bytes.fromhex(key), bytes.fromhex(plain)).hex(), cipher)

    def test_tables(self):
        for box in SBOX:
            for row in range(0, 64, 16):
                self.assertEqual(sorted(box[row:row + 16]), list(range(16)))

    def client(self, version, password, given):
        ours, theirs = socket.socketpair()
        errors = []

        def serve():
            with theirs:
                try:
                    greet(theirs, password)
                except Exception as error:
                    errors.append(type(error))

        worker = threading.Thread(target=serve)
        worker.start()
        with ours:
            ours.settimeout(2)
            exactly(ours, 12)
            ours.sendall(version)
            offered = exactly(ours, 4 if version < b"RFB 003.007" else 2)
            kind = offered[-1]
            if version >= b"RFB 003.007":
                ours.sendall(bytes([kind]))
            result = None
            if kind == 2:
                ours.sendall(answer(given, exactly(ours, 16)))
            if kind == 2 or version >= b"RFB 003.008":
                result = exactly(ours, 4)
            worker.join(3)
        return kind, result, errors

    def test_versions(self):
        for version in (b"RFB 003.003\n", b"RFB 003.007\n", b"RFB 003.008\n", b"RFB 003.889\n"):
            with self.subTest(version):
                self.assertEqual(self.client(version, b"password", b"password"), (2, bytes(4), []))
                self.assertEqual(self.client(version, b"password", b"passwore"),
                                 (2, b"\0\0\0\1", [PermissionError]))
        self.assertEqual(self.client(b"RFB 003.008\n", None, None), (1, bytes(4), []))

    def test_taken_place_is_explained(self):
        ours, theirs = socket.socketpair()
        with ours, theirs:
            theirs.settimeout(15)
            errors = []

            def serve():
                try:
                    greet(theirs, b"password", admit=lambda: False)
                except PermissionError as error:
                    errors.append(error)
            worker = threading.Thread(target=serve)
            worker.start()
            ours.settimeout(2)
            ours.sendall(b"RFB 003.008\n\x02")
            exactly(ours, 14)
            ours.sendall(answer(b"password", exactly(ours, 16)))
            self.assertEqual(exactly(ours, 4), b"\0\0\0\1")
            self.assertIn(b"Another client", exactly(ours, int.from_bytes(exactly(ours, 4))))
            worker.join(3)
            self.assertEqual(len(errors), 1)
            self.assertGreaterEqual(theirs.gettimeout(), 60, "too little time to type a password")

    def test_security_cannot_be_skipped(self):
        ours, theirs = socket.socketpair()
        with ours, theirs:
            ours.sendall(b"RFB 003.008\n\x01\x01")
            with self.assertRaises(ValueError):
                greet(theirs, b"password")


if __name__ == "__main__":
    unittest.main()
