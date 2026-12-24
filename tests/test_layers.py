import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

CHECK = Path(__file__).resolve().parents[1] / "scripts/check-layers.py"


class Layers(unittest.TestCase):
    def run_check(self, names):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            blobs = root / "blobs/sha256"
            blobs.mkdir(parents=True)

            def save(data):
                digest = hashlib.sha256(data).hexdigest()
                (blobs / digest).write_bytes(data)
                return {"digest": "sha256:" + digest, "size": len(data)}

            layers = []
            for name in names:
                data = io.BytesIO()
                with tarfile.open(fileobj=data, mode="w:gz") as archive:
                    archive.addfile(tarfile.TarInfo(name))
                layers.append(save(data.getvalue()))
            manifest = save(json.dumps({"layers": layers}).encode())
            (root / "index.json").write_text(json.dumps({"manifests": [manifest]}))
            return subprocess.run([sys.executable, CHECK, root], capture_output=True, text=True)

    def test_runtime(self):
        result = self.run_check(["usr/bin/olo-session", "usr/lib/libLLVM.so.23", "usr/lib/libgcc_s.so.1", "etc/ssl/certs/cc450945.0"])
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_hidden_compiler(self):
        result = self.run_check(["usr/bin/clang-23", "usr/bin/.wh.clang-23"])
        self.assertEqual(result.returncode, 1)
        self.assertIn("Forbidden in layer 0", result.stderr)

    def test_headers_and_cache(self):
        result = self.run_check(["usr/include/example.h", "root/.cargo/config.toml", "var/cache/apk/test.apk"])
        self.assertEqual(result.returncode, 1)
        self.assertIn("Forbidden entries: 3", result.stdout)
