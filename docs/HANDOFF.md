# Implementation handoff

The target is one headless Olo session per user on Chimera Linux amd64. Keep every shipped layer free of build dependencies. The container test verifies capture. The separate host adapter verifies input. A standard client still needs an authenticated input path.

## Repositories

- Clone [chimera-olo-vnc](https://github.com/plispe/chimera-olo-vnc) into ~/Projects/chimera-olo-vnc. Keep packaging, startup, tests and documentation here.
- The optional sibling checkout at ~/Projects/olo uses [chimera-linux](https://github.com/plispe/olo/tree/chimera-linux). Compare its HEAD with [versions.env](../versions.env) before a host test. Check for local edits. Use a separate worktree for compositor changes.
- Host binaries live in target/chimera-local/build/debug. Local libraries are in target/chimera-local/sys/usr/lib and assets in target/chimera-local/data. Never copy a host target directory, credentials or personal configuration into a build context.
- Use small commits with issue references. Record both revisions, commands and remaining limitations in the relevant issue. Check the remote before pushing.

## Build and inspect

The [Containerfile](../Containerfile) uses independent stages for APK runtime dependencies and compilation. [scripts/build-olo](../scripts/build-olo) checks out the pinned Git commit with a real HEAD, verifies Cargo.lock and the nightly, and links against dynamic musl and libc++. The libgcc linker script uses the builtins path reported by Clang. BuildKit-style cache mounts keep Cargo and Rust downloads outside the runtime.

The seven packages produce [eight programs](../packaging/bin.txt). Terminal runs shells through olo-termd. The selected graph excludes Preferences, the voice models and the Rex Ghostty archive. No wallpaper pack is downloaded. The smoke test uses a solid desktop background. [scripts/stage](../scripts/stage) checks the ELF interpreter, copies the Olo license, fonts, icons, BeOS theme and English catalog, and rejects symlinks and LFS placeholders in the data. Keep unstripped binaries in the builder cache.

Run from the container repository. Use a fresh OCI output directory. The host needs rootless Podman, Bash, Python 3.11 or newer and Pillow. No host Rust installation is required.

```bash
scripts/image -t localhost/chimera-olo-vnc:probe
scripts/smoke localhost/chimera-olo-vnc:probe desktop.png
python3 -B -m unittest discover -s tests -v
audit=$(mktemp -d)
podman save --format oci-dir -o "$audit/image" localhost/chimera-olo-vnc:probe
python3 scripts/check-layers.py "$audit/image"
python3 scripts/check-runtime.py "$audit/image"
```

The smoke test uses a read-only rootfs, no network, no host devices and UID 1000. A temporary directory carries the private WayVNC Unix socket and readiness markers. The shell asks Terminal to write a marker, then the host reads a nonuniform RFB frame. Inspect the screenshot for actual desktop content. The test stops the container. It does not authenticate a network user.

The first audit verifies SHA-256 digests, sizes and forbidden paths in every layer, even for later deletions. The second compares the resolved APK database with packaging/runtime.snapshot and checks the executable list. Its size figure counts regular file bytes, excluding metadata and filesystem overhead. Review the dependency graph before accepting snapshot changes. Check for secrets and untracked files separately. Do not publish until #22 and #15 pass on the same digest.

## Host diagnostics

The host probes require a prepared Chimera x86_64 checkout. They run in a private tsession. Leave the live desktop and its services alone.

```bash
cd ~/Projects/olo
git status -sb
git rev-parse HEAD
bash tools/dev/chimera prepare
bash tools/dev/chimera build
bash tools/dev/chimera test
cd ~/Projects/chimera-olo-vnc
export OLO_SRC="$HOME/Projects/olo"
scripts/with-wayvnc
scripts/with-wayvnc --rfb
scripts/with-wayvnc --interactive
scripts/with-wayvnc --input-check
```

Run prepare on the first build or when inputs change. The wrapper temporarily extracts missing APKs and refuses host library replacements. The last command deliberately reproduces the stock WayVNC failure. Expect exit 1 and “Virtual Pointer protocol not supported by compositor.” A timeout alone cannot prove input works.

| Interface | Public socket | Direct socket |
| --- | --- | --- |
| wl_output / wl_shm / wl_seat | 4 / 2 / 10 | 4 / 2 / 10 |
| zwp_virtual_keyboard_manager_v1 | 1 | 1 |
| ext_output_image_capture_source_manager_v1 | absent | 1 |
| ext_image_copy_capture_manager_v1 | absent | 1 |
| zwlr_virtual_pointer_manager_v1 | absent | absent |

Tested with WayVNC 0.10.2, neatvnc 1.0.1 and aml 1.0.0. The host capture test compares full frames with reference screenshots before opening DeskCalc and after reconnecting. The first frame may be black or stale. Test continuous updates separately.

## Input and next tasks

For [#5](https://github.com/plispe/chimera-olo-vnc/issues/5), keep WayVNC in view-only mode. The test adapter accepts a fixed RFB 3.8 client over a socket pair and translates key and pointer events into Synthetic messages. Each connection owns its input through OwnInput. The first client drags and disconnects without releasing the button. The second disconnects with Shift held. The third clicks, scrolls and types vnc42 followed by Enter. Terminal reports SGR positions and the exact text. Never expose the test adapter or generic Olo IPC over the network.

The adapter covers a small US keyboard subset at 1280 × 800 and 1×. For production, use a native RFB implementation with authentication and format negotiation. Verify ordinary clients, long idle periods, dropped connections, scaling, modifiers and Czech keyboard layouts. Test client isolation separately.

Follow the [roadmap](ROADMAP.md) for private session startup, signal handling, authentication, optional noVNC, performance and persistence. Keep the web profile separate. A missing credential must prevent network startup.
