# Roadmap

Each issue lists the implementation steps and acceptance criteria. The table shows prerequisites.

## [01 · Host VNC tests](https://github.com/plispe/chimera-olo-vnc/milestone/1)

Verify capture and input on the host. Choose the smallest working backend.

| Issue | Depends on |
| --- | --- |
| [#1 Verify the headless Olo baseline](https://github.com/plispe/chimera-olo-vnc/issues/1) | None |
| [#2 Compare the public and direct Wayland sockets](https://github.com/plispe/chimera-olo-vnc/issues/2) | #1 |
| [#3 Test view-only capture with WayVNC](https://github.com/plispe/chimera-olo-vnc/issues/3) | #2 |
| [#4 Test mouse and keyboard support and select a backend](https://github.com/plispe/chimera-olo-vnc/issues/4) | #2, #3 |
| [#5 Add the missing remote input support · complete](https://github.com/plispe/chimera-olo-vnc/issues/5) | #4 |

## [02 · Minimal Chimera image](https://github.com/plispe/chimera-olo-vnc/milestone/2)

Build Olo from source for linux/amd64 and isolate runtime files from build tools.

| Issue | Depends on |
| --- | --- |
| [#6 Pin the Chimera base and Olo sources](https://github.com/plispe/chimera-olo-vnc/issues/6) | None |
| [#7 Build the selected Olo programs in a clean container](https://github.com/plispe/chimera-olo-vnc/issues/7) | #6 |
| [#8 Identify runtime libraries and assets](https://github.com/plispe/chimera-olo-vnc/issues/8) | #7 |
| [#9 Package the runtime and measure image size](https://github.com/plispe/chimera-olo-vnc/issues/9) | #5, #8 |
| [#22 Audit every runtime layer and track image size](https://github.com/plispe/chimera-olo-vnc/issues/22) | #9 |

## [03 · Isolated session](https://github.com/plispe/chimera-olo-vnc/milestone/3)

Run one private desktop without host services. A headless image starts and serves browser frames. `scripts/test-lifecycle` covers restart and failure recovery.

| Issue | Depends on |
| --- | --- |
| [#10 Set up an unprivileged user and private directories](https://github.com/plispe/chimera-olo-vnc/issues/10) | #9 |
| [#11 Start headless Olo with Deskbar and Tracker · verified](https://github.com/plispe/chimera-olo-vnc/issues/11) | #10 |
| [#12 Keep the desktop and gateway alive across stop, restart and reconnect](https://github.com/plispe/chimera-olo-vnc/issues/12) | #11 |

## [04 · Local VNC access](https://github.com/plispe/chimera-olo-vnc/milestone/4)

Provide authenticated access through noVNC and a native client. The current preview works on loopback. The `web` image requires a password. Typing follows the client keyboard layout. The `web` image also offers a password-protected VNC port for native clients.

| Issue | Depends on |
| --- | --- |
| [#13 Configure authentication and network isolation](https://github.com/plispe/chimera-olo-vnc/issues/13) | #5, #10 |
| [#14 Connect VNC to the private session and test reconnection](https://github.com/plispe/chimera-olo-vnc/issues/14) | #12, #13 |
| [#15 Add a health check and repeatable integration test](https://github.com/plispe/chimera-olo-vnc/issues/15) | #14, #22 |
| [#16 Document first launch and MVP limitations](https://github.com/plispe/chimera-olo-vnc/issues/16) | #15 |

## [05 · Optional web client](https://github.com/plispe/chimera-olo-vnc/milestone/5)

Serve noVNC from the separate `web` image with one `podman run` command. The default image has no web parts.

| Issue | Depends on |
| --- | --- |
| [#17 Test native WebSocket transport with noVNC · complete](https://github.com/plispe/chimera-olo-vnc/issues/17) | #5 |
| [#18 Package an optional browser profile](https://github.com/plispe/chimera-olo-vnc/issues/18) | #16, #17 |

## [06 · Operations and maintenance](https://github.com/plispe/chimera-olo-vnc/milestone/6)

Measure resource use, test isolation and document repeatable updates.

| Issue | Depends on |
| --- | --- |
| [#19 Measure idle cost and responsiveness](https://github.com/plispe/chimera-olo-vnc/issues/19) | #16 |
| [#20 Test optional persistence and user isolation](https://github.com/plispe/chimera-olo-vnc/issues/20) | #16 |
| [#21 Set up CI and dependency updates](https://github.com/plispe/chimera-olo-vnc/issues/21) | #15, #22 |
