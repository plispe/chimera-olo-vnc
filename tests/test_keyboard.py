import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from keyboard import US, Keyboard

SHIFT, CONTROL, CARON = 0xffe1, 0xffe3, 0xfe5a


def flat(events):
    return [(e.get("key", e.get("keysym")), e["pressed"]) for e in events]


class KeyboardTests(unittest.TestCase):
    def test_us_layout_is_complete(self):
        self.assertEqual({c for c in map(chr, range(33, 127))}, set(US))
        self.assertEqual([US[c] for c in 'a;"\\/Z'],
                         [(30, False), (39, False), (40, True), (43, False), (53, False), (44, True)])

    def test_character_beats_shift(self):
        keys = Keyboard()
        self.assertEqual(flat(keys.event(ord("A"), True)), [(42, True), (30, True), (30, False), (42, False)])
        self.assertEqual(keys.event(ord("A"), False), [])
        keys.event(SHIFT, True)
        self.assertEqual(flat(keys.event(ord("2"), True)), [(42, False), (3, True), (3, False), (42, True)])
        self.assertEqual(keys.event(ord("2"), False), [])
        self.assertEqual(flat(keys.event(ord("A"), True)), [(30, True)])
        self.assertEqual(flat(keys.event(SHIFT, False)), [(42, False)])
        # Released after Shift, some clients name the lower-case letter.
        self.assertEqual(flat(keys.event(ord("a"), False)), [(30, False)])
        self.assertEqual(keys.held, set())

    def test_shortcut_ignores_caps_lock(self):
        keys = Keyboard()
        keys.event(CONTROL, True)
        self.assertEqual(flat(keys.event(ord("C"), True)), [(46, True)])

    def test_other_characters(self):
        keys = Keyboard()
        self.assertEqual(flat(keys.event(0x1ec, True)), [(0x1ec, True), (0x1ec, False)])
        self.assertEqual(keys.event(0x1ec, False), [])
        keys.event(CARON, True)
        self.assertEqual(flat(keys.event(ord("c"), True)), [(0x100010d, True), (0x100010d, False)])
        for ignored in (0xffe5, 0xfe03, 0, 0xffffffff):
            self.assertEqual(keys.event(ignored, True), [])


if __name__ == "__main__":
    unittest.main()
