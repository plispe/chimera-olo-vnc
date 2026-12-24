# Technical research

## Desktop architecture

[accetto/ubuntu-vnc-xfce-g3](https://github.com/accetto/ubuntu-vnc-xfce-g3) provides a headless Ubuntu desktop through TigerVNC and noVNC. Olo already includes a Wayland compositor. We need to capture that output, including window decorations and the cursor. Xvnc would create a separate X server.

## Build inputs

- [Chimera downloads](https://chimera-linux.org/downloads/) point to the [official base](https://hub.docker.com/r/chimeralinux/chimera). The linux/amd64 manifest in [versions.env](../versions.env) was downloaded with digest preservation. The compressed base layer is 8,387,396 bytes before Mesa and Olo.
- [Olo at 4e76e6a](https://github.com/plispe/olo/commit/4e76e6aa9ef80e6397ea9466ea49f6d97d65bc8b) includes olo-wlproxy in its [Chimera build](https://github.com/plispe/olo/blob/4e76e6aa9ef80e6397ea9466ea49f6d97d65bc8b/tools/dev/chimera). Keep the Git revision, Rust nightly and Cargo.lock checksum together.
- The rolling APK repositories are https://repo.chimera-linux.org/current/main and https://repo.chimera-linux.org/current/user. The image digest fixes the base. APK availability can change independently. [The runtime inventory](../packaging/runtime.snapshot) records resolved versions. The local index offered wayvnc 0.10.2-r0, neatvnc-devel 1.0.1-r0 and libvncserver-devel 0.9.15-r1. Exact searches for novnc and websockify returned no matches.
- [tsession](https://github.com/plispe/olo/blob/4e76e6aa9ef80e6397ea9466ea49f6d97d65bc8b/tools/dev/tsession) isolates sessions. The [headless backend](https://github.com/plispe/olo/blob/4e76e6aa9ef80e6397ea9466ea49f6d97d65bc8b/crates/app_server/src/headless.rs) handles capture with software rendering.

## Capture and input

[WayVNC startup](https://github.com/any1/wayvnc/blob/v0.10.2/src/main.c#L417-L436) checks the globals advertised by the compositor. [Olo capture](https://github.com/plispe/olo/blob/4e76e6aa9ef80e6397ea9466ea49f6d97d65bc8b/crates/app_server/src/capture.rs) supports ext-image-copy-capture, damage tracking and shared memory. The [session proxy](https://github.com/plispe/olo/blob/4e76e6aa9ef80e6397ea9466ea49f6d97d65bc8b/crates/session/src/lib.rs#L1087-L1127) hides capture from ordinary clients. Only the trusted backend in a dedicated session should use the direct socket. Verify process isolation before release.

[Olo registers a virtual keyboard](https://github.com/plispe/olo/blob/4e76e6aa9ef80e6397ea9466ea49f6d97d65bc8b/crates/app_server/src/state.rs#L1860-L1882). Both sockets lack the virtual pointer WayVNC requires. Relative pointer support cannot replace it. The [host experiments](HANDOFF.md) therefore keep WayVNC in view-only mode and translate input via [Olo IPC](https://github.com/plispe/olo/blob/4e76e6aa9ef80e6397ea9466ea49f6d97d65bc8b/crates/protocol/src/lib.rs#L868-L890). Use one input owner per client. Never forward arbitrary network messages to IPC. Evaluate [neatvnc](https://github.com/any1/neatvnc) if the backend needs a native integration. Maintain one production path.

## Deployment goals

A dedicated UID, runtime directory and session bus belong to each desktop. Keep host home directories, devices, display sockets and container management sockets outside the container. Start VNC only after the desktop is ready. Test cursor updates, continuous frame changes and idle behavior without periodic screenshots.

VNC grants shell access. Require authentication before publishing on 127.0.0.1. Host loopback alone cannot isolate other local processes or containers on the same network. Verify network isolation, credential handling and an encrypted tunnel for remote access.

[noVNC](https://github.com/novnc/noVNC) needs WebSockets and an HTTP server for static files. Try [WayVNC WebSocket mode](https://github.com/any1/wayvnc/blob/v0.10.2/src/main.c#L2523) before adding [websockify](https://github.com/novnc/websockify). Keep raw RFB private in the web profile and measure each profile separately.
