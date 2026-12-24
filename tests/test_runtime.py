from pathlib import Path
import runpy
import unittest

runtime = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/check-runtime.py"))


class RuntimeTests(unittest.TestCase):
    def test_installed(self):
        data = b"P:musl\nV:1-r1\nF:usr/lib\nR:libc.so\n\nP:wayvnc\nV:0.10.2-r0\n"
        self.assertEqual(runtime["packages"](data), {"musl-1-r1", "wayvnc-0.10.2-r0"})

    def test_drift(self):
        for actual in [set(), {"a-2"}, {"a-1", "git-1"}]:
            with self.assertRaises(ValueError):
                runtime["compare"]("APK", {"a-1"}, actual)
