"""Turn RFB keysyms into Olo input, whatever keyboard layout the client has.

A client sends the character its own layout produced, plus the modifiers it
took. Olo runs a US layout. On a Czech keyboard Shift is held for the digit 2,
which would come out as @. So the character decides, not the modifiers.
"""
import unicodedata

SHIFTS = {0xffe1: 42, 0xffe2: 54}
COMMANDS = {0xffe3: 29, 0xffe4: 97, 0xffe9: 56, 0xffea: 100, 0xffeb: 125, 0xffec: 126}
# Keys that type nothing. Shift, Ctrl and the rest apply to them as held.
PLAIN = {0xff0d: 28, 0xff08: 14, 0xff09: 15, 0xfe20: 15, 0xff1b: 1, 0xffff: 111,
         0xff50: 102, 0xff51: 105, 0xff52: 103, 0xff53: 106, 0xff54: 108,
         0xff55: 104, 0xff56: 109, 0xff57: 107, 0xff63: 110, 0xff8d: 28,
         **{0xffbe + i: code for i, code in enumerate([*range(59, 69), 87, 88])}}
# Character -> (evdev code, needs Shift) on the US layout.
US = {}
for lower, upper, codes in [
    ("1234567890-=", "!@#$%^&*()_+", range(2, 14)),
    ("qwertyuiop[]", "QWERTYUIOP{}", range(16, 28)),
    ("asdfghjkl;'`", 'ASDFGHJKL:"~', range(30, 42)),
    ("\\zxcvbnm,./", "|ZXCVBNM<>?", range(43, 54)),
]:
    for a, b, code in zip(lower, upper, codes, strict=True):
        US[a], US[b] = (code, False), (code, True)
KEYPAD = {0xffaa: "*", 0xffab: "+", 0xffac: ",", 0xffad: "-", 0xffae: ".", 0xffaf: "/",
          **{0xffb0 + i: str(i) for i in range(10)}}
DEAD = {0xfe50: "\u0300", 0xfe51: "\u0301", 0xfe52: "\u0302", 0xfe53: "\u0303", 0xfe54: "\u0304",
        0xfe55: "\u0306", 0xfe56: "\u0307", 0xfe57: "\u0308", 0xfe58: "\u030a", 0xfe59: "\u030b",
        0xfe5a: "\u030c", 0xfe5b: "\u0327", 0xfe5c: "\u0328"}


def key(code, pressed):
    return dict(type="key", key=code, pressed=pressed)


def tap(code):
    return [key(code, True), key(code, False)]


class Keyboard:
    def __init__(self):
        self.held = set()
        self.accent = ""

    def event(self, symbol, down):
        """Return the synthetic events for one RFB key message."""
        code = SHIFTS.get(symbol) or COMMANDS.get(symbol) or PLAIN.get(symbol)
        if code:
            if symbol in PLAIN and down:
                self.accent = ""
            return self.press(code, down)
        if symbol in DEAD:
            if down:
                self.accent = DEAD[symbol]
            return []
        if symbol in KEYPAD:
            symbol = ord(KEYPAD[symbol])
        printable = 0x20 <= symbol <= 0x7e or 0xa0 <= symbol <= 0x20ff or 0x1000100 <= symbol <= 0x110ffff
        if not printable:
            return []
        char = chr(symbol) if symbol <= 0xff else None
        if self.accent and down:
            accent, self.accent = self.accent, ""
            joined = unicodedata.normalize("NFC", (char or "") + accent)
            if char and len(joined) == 1:
                char = joined
                symbol = ord(joined) if ord(joined) <= 0xff else 0x1000000 + ord(joined)
        if char == " ":
            return self.press(57, down)
        shifts = self.held & set(SHIFTS.values())
        if char not in US:
            if not down:
                return []
            # No key types this. Olo does, on a keymap of its own.
            typed = [dict(type="keysym", keysym=symbol, pressed=p) for p in (True, False)]
            return self.without(shifts, typed)
        code, shift = US[char]
        command = self.held & set(COMMANDS.values())
        if not down or shift == bool(shifts) or command and char.isalpha():
            return self.press(code, down)
        if not shift:
            return self.without(shifts, tap(code))
        return [key(42, True), *tap(code), key(42, False)]

    def press(self, code, down):
        if down:
            self.held.add(code)
        elif code in self.held:
            self.held.remove(code)
        else:
            # Typed in full when it went down, or never seen.
            return []
        return [key(code, down)]

    @staticmethod
    def without(shifts, events):
        return [*(key(c, False) for c in sorted(shifts)), *events, *(key(c, True) for c in sorted(shifts))]
