from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cursor import ARROW, shape


class CursorTests(unittest.TestCase):
    def test_shape(self):
        self.assertEqual({len(row) for row in ARROW}, {12})
        for bits, colours, white in [(32, (255, 255, 255, 16, 8, 0), b"\xff\xff\xff\0"),
                                     (16, (31, 63, 31, 11, 5, 0), b"\xff\xff")]:
            data = shape(struct.pack(">BBBBHHHBBB3x", bits, 24, 0, 1, *colours))
            self.assertEqual(struct.unpack(">BxHHHHHi", data[:16]), (0, 1, 0, 0, 12, 19, -239))
            size = bits // 8
            self.assertEqual(len(data), 16 + 12 * 19 * size + 2 * 19)
            self.assertEqual(data[16 + 25 * size:][:size], white)
            self.assertEqual(data[-38:-34], b"\x80\0\xc0\0")

    def test_palette_is_left_alone(self):
        self.assertEqual(shape(struct.pack(">BBBBHHHBBB3x", 8, 8, 0, 0, 0, 0, 0, 0, 0, 0)), b"")


if __name__ == "__main__":
    unittest.main()
