"""The server side of the RFB handshake, with the classic VNC password check.

VNC authentication encrypts a random challenge with DES. Only the first eight
bytes of the password count and nothing after it is encrypted, so it suits
loopback and SSH tunnels. Python has no DES, hence the small one here.
"""
import re
import secrets
import struct

IP = [r + c for r in (58, 60, 62, 64, 57, 59, 61, 63) for c in range(0, -64, -8)]
FP = [IP.index(i) + 1 for i in range(1, 65)]
E = [(4 * r + c - 1) % 32 + 1 for r in range(8) for c in range(6)]
P = [16, 7, 20, 21, 29, 12, 28, 17, 1, 15, 23, 26, 5, 18, 31, 10,
     2, 8, 24, 14, 32, 27, 3, 9, 19, 13, 30, 6, 22, 11, 4, 25]
PC1 = [57, 49, 41, 33, 25, 17, 9, 1, 58, 50, 42, 34, 26, 18, 10, 2, 59, 51, 43, 35, 27, 19, 11, 3, 60, 52, 44, 36,
       63, 55, 47, 39, 31, 23, 15, 7, 62, 54, 46, 38, 30, 22, 14, 6, 61, 53, 45, 37, 29, 21, 13, 5, 28, 20, 12, 4]
PC2 = [14, 17, 11, 24, 1, 5, 3, 28, 15, 6, 21, 10, 23, 19, 12, 4, 26, 8, 16, 7, 27, 20, 13, 2,
       41, 52, 31, 37, 47, 55, 30, 40, 51, 45, 33, 48, 44, 49, 39, 56, 34, 53, 46, 42, 50, 36, 29, 32]
SBOX = [[int(c, 16) for c in row] for row in (
    "e4d12fb83a6c5907" "0f74e2d1a6cb9538" "41e8d62bfc973a50" "fc8249175b3ea06d",
    "f18e6b34972dc05a" "3d47f28ec01a69b5" "0e7ba4d158c6932f" "d8a13f42b67c05e9",
    "a09e63f51dc7b428" "d709346a285ecbf1" "d6498f30b12c5ae7" "1ad069874fe3b52c",
    "7de3069a1285bc4f" "d8b56f03472c1ae9" "a690cb7df13e5284" "3f06a1d8945bc72e",
    "2c417ab6853fd0e9" "eb2c47d150fa3986" "421bad78f9c5630e" "b8c71e2d6f09a453",
    "c1af92680d34e75b" "af427c9561de0b38" "9ef528c3704a1db6" "432c95fabe17608d",
    "4b2ef08d3c975a61" "d0b7491ae35c2f86" "14bdc37eaf680592" "6bd814a7950fe23c",
    "d2846fb1a93e50c7" "1fd8a374c56b0e92" "7b419ce206adf358" "21e74a8dfc90356b")]


def pick(value, width, table):
    result = 0
    for position in table:
        result = result << 1 | value >> (width - position) & 1
    return result


def des(key, block):
    halves = pick(int.from_bytes(key), 64, PC1)
    c, d = halves >> 28, halves & 0xfffffff
    data = pick(int.from_bytes(block), 64, IP)
    left, right = data >> 32, data & 0xffffffff
    for turn in range(16):
        n = 1 if turn in (0, 1, 8, 15) else 2
        c, d = ((x << n | x >> (28 - n)) & 0xfffffff for x in (c, d))
        mixed = pick(right, 32, E) ^ pick(c << 28 | d, 56, PC2)
        out = 0
        for box in range(8):
            six = mixed >> (42 - 6 * box) & 63
            out = out << 4 | SBOX[box][(six >> 4 & 2 | six & 1) * 16 + (six >> 1 & 15)]
        left, right = right, left ^ pick(out, 32, P)
    return pick(right << 32 | left, 64, FP).to_bytes(8)


def answer(password, challenge):
    # VNC reads the bits of each key byte backwards.
    key = bytes(int(f"{b:08b}"[::-1], 2) for b in password[:8].ljust(8, b"\0"))
    return b"".join(des(key, challenge[i:i + 8]) for i in range(0, 16, 8))


def exactly(conn, size):
    data = bytearray()
    while len(data) < size:
        block = conn.recv(size - len(data))
        if not block:
            raise EOFError("Connection closed during the handshake")
        data += block
    return bytes(data)


def greet(peer, password=None, throttle=lambda: None, admit=lambda: True):
    """Agree on a version and let the client in. None asks for no password.

    With a password, admit() says whether there is a place. If not, the client
    is told why. A bare close looks like a broken server.
    """
    def refuse(reason):
        peer.sendall(struct.pack(">I", 1) + (struct.pack(">I", len(reason)) + reason if minor >= 8 else b""))

    peer.sendall(b"RFB 003.008\n")
    version = re.fullmatch(rb"RFB 003\.([0-9]{3})\n", exactly(peer, 12))
    if not version:
        raise ValueError("Unexpected RFB version")
    minor = int(version[1])
    kind = 1 if password is None else 2
    if minor < 7:
        peer.sendall(struct.pack(">I", kind))
    else:
        peer.sendall(bytes([1, kind]))
        if exactly(peer, 1)[0] != kind:
            raise ValueError("Client asked for another security type")
    if password is None:
        if minor >= 8:
            peer.sendall(bytes(4))
        return
    challenge = secrets.token_bytes(16)
    peer.sendall(challenge)
    # Clients ask for the password only now, and people type slowly.
    if peer.gettimeout() is not None:
        peer.settimeout(180)
    if secrets.compare_digest(exactly(peer, 16), answer(password, challenge)):
        if not admit():
            refuse(b"Another client is connected. Close it first, also in the browser")
            raise PermissionError("another client is connected")
        peer.sendall(bytes(4))
        return
    throttle()
    refuse(b"Wrong password")
    raise PermissionError("wrong VNC password")
