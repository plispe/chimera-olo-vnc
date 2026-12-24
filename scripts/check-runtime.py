#!/usr/bin/env python3
"""Check package versions and the Olo executable set of an exported image."""
import json
from pathlib import Path, PurePosixPath
import runpy
import sys
import tarfile

HERE = Path(__file__).resolve().parent
blob = runpy.run_path(str(HERE / "check-layers.py"))["blob"]


def packages(data):
    result = set()
    for entry in data.strip().split(b"\n\n"):
        fields = {}
        for line in entry.splitlines():
            if line.startswith((b"P:", b"V:")):
                fields[line[:1]] = line[2:].decode()
        result.add(fields[b"P"] + "-" + fields[b"V"])
    return result


def compare(label, expected, actual):
    if actual != expected:
        raise ValueError(f"{label} missing {sorted(expected - actual)}, unexpected {sorted(actual - expected)}")


def inspect(root):
    descriptor, = json.loads((root / "index.json").read_bytes())["manifests"]
    manifest = json.loads(blob(root, descriptor).read_bytes())
    config = json.loads(blob(root, manifest["config"]).read_bytes())
    if (config["os"], config["architecture"], config["config"]["User"]) != ("linux", "amd64", "1000:1000"):
        raise ValueError("Unexpected platform or runtime user")
    files = {}
    installed = set()
    for layer in manifest["layers"]:
        with tarfile.open(blob(root, layer), "r|*") as archive:
            for item in archive:
                path = PurePosixPath(item.name)
                if path.is_absolute() or ".." in path.parts:
                    raise ValueError(path)
                if path.name.startswith(".wh."):
                    opaque = path.name == ".wh..wh..opq"
                    target = path.parent if opaque else path.with_name(path.name[4:])
                    if PurePosixPath("usr/lib/apk/db/installed").is_relative_to(target):
                        installed.clear()
                    files = {p: n for p, n in files.items() if not p.is_relative_to(target)}
                    continue
                if str(path) == "usr/lib/apk/db/installed":
                    if not item.isfile() or item.size > 32 << 20:
                        raise ValueError("Invalid APK database")
                    installed = packages(archive.extractfile(item).read())
                if path.parent == PurePosixPath("opt/olo/bin"):
                    if not item.isfile() or not item.mode & 0o111:
                        raise ValueError(path)
                if item.isfile():
                    files[path] = item.size
    packaging = HERE.parent / "packaging"
    expected = set((packaging / "runtime.snapshot").read_text().splitlines())
    if any(p.is_relative_to("opt/olo/web") for p in files):
        expected |= set((packaging / "web.snapshot").read_text().splitlines())
    compare("APK", expected, installed)
    programs = {p.name for p in files if p.parent == PurePosixPath("opt/olo/bin")}
    expected = set((packaging / "bin.txt").read_text().splitlines())
    apps = set((packaging / "apps.txt").read_text().splitlines())
    # The full image has all of the apps, the others none.
    compare("Olo", expected | apps if programs & apps else expected, programs)
    print(f"{len(installed)} APKs, {sum(files.values())} regular file bytes")
    for path in sorted(files, key=files.get, reverse=True)[:12]:
        print(files[path], path)


if __name__ == "__main__":
    inspect(Path(sys.argv[1]))
