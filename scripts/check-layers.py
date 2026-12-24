#!/usr/bin/env python3
"""Reject build artefacts in every layer of a single-platform OCI layout."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys
import tarfile

TOOL = re.compile(r"(?:.*-)?(?:cargo|rustc|rustup|rustdoc|gcc|g\+\+|clang(?:\+\+)?|cc|c\+\+|zig|make|cmake|ninja|pkg-config|git|git-lfs)(?:-?[0-9]{1,3}(?:\.[0-9]+)*)?$")
DIRS = {".cargo", ".rustup", ".git", "node_modules", "pkgconfig", "include", "incremental"}


def blob(root, descriptor):
    algo, digest = descriptor["digest"].split(":", 1)
    if algo != "sha256" or not re.fullmatch("[a-f0-9]{64}", digest):
        raise ValueError("Expected a SHA-256 descriptor")
    path = root / "blobs" / algo / digest
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, algo).hexdigest() != digest:
            raise ValueError(f"Bad digest: {digest}")
    if path.stat().st_size != descriptor["size"]:
        raise ValueError(f"Bad size: {digest}")
    return path


def forbidden(name):
    path = PurePosixPath(name)
    return (bool(DIRS.intersection(path.parts)) or
            path.suffix in {".rlib", ".rmeta", ".a", ".o", ".h", ".hpp", ".debug", ".apk"} or
            bool(TOOL.fullmatch(path.name)) or
            "target/debug" in str(path) or "target/release" in str(path))


def audit(root):
    entries = json.loads((root / "index.json").read_text())["manifests"]
    if len(entries) != 1:
        raise ValueError("Export one platform and one tag")
    manifest = json.loads(blob(root, entries[0]).read_bytes())
    if not manifest.get("layers"):
        raise ValueError("Missing image layers")
    failures = total = 0
    for i, layer in enumerate(manifest["layers"]):
        archive = blob(root, layer)
        total += layer["size"]
        print(f"Layer {i}: {layer['size']} stored bytes")
        with tarfile.open(archive, "r|*") as files:
            for item in files:
                if not item.isdir() and forbidden(item.name):
                    failures += 1
                    if failures <= 20:
                        print(f"Forbidden in layer {i}: {item.name!r}", file=sys.stderr)
    print(f"Stored layer bytes: {total}. Forbidden entries: {failures}")
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(audit(Path(sys.argv[1])))
