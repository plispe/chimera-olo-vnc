# Local review runbook

The preview was verified on Chimera Linux amd64 with rootless Podman. The current image is `localhost/chimera-olo-vnc:probe`.

## Start the preview

From the repository root, run:

```sh
scripts/start
cat "$XDG_RUNTIME_DIR/chimera-olo-vnc/url"
```

Open the printed private URL in Firefox on the same host. Treat its URL fragment as a session key. The noVNC gateway listens on `127.0.0.1:6080`. It accepts one browser or native viewer at a time. The container has no network and the raw RFB server has no TCP listener.

For a native GTK-VNC window, close the browser tab and run:

```sh
scripts/view
```

The viewer needs GTK 3, GTK-VNC 2.0 introspection bindings, PyGObject and Python 3. `scripts/view` connects to `$XDG_RUNTIME_DIR/chimera-olo-vnc/client.sock` over a private Unix socket.

Close the browser tab or viewer to disconnect. The desktop continues running. Reopen the private URL to reconnect to the same desktop. Stop the desktop and its host gateway with:

```sh
scripts/stop
```

## Lifecycle

| Event | Result |
| --- | --- |
| `scripts/start` again | Prints the same link. Starts the gateway again if it had stopped. |
| `scripts/restart` | New desktop, same link. An open browser tab reconnects by itself. |
| `podman restart chimera-olo-vnc` | New desktop behind the same gateway and link. |
| Viewer or tab closes | The desktop keeps running. |
| WayVNC or the compositor crashes | Both are started again. Open programs survive. |
| `olo-session` or `olo-bus` ends | The container exits with status 1. The gateway leaves after about 20 seconds. Read `podman logs chimera-olo-vnc`, then run `scripts/start`. |
| `scripts/stop` | Removes the container, gateway, link and state. Safe to repeat. |

There is no automatic restart policy. A session that ended keeps its container and log until the next start or stop. The session never locks or blanks, because its account has no password. A host logout has not been tested. The test covers a container removed behind the scripts.

`scripts/test-lifecycle` checks these cases in separate sessions on ports 6181 to 6185. It takes about 30 seconds and leaves the default session alone. Set `OLO_NAME` and `OLO_PORT` to run another session yourself.

## Keyboard

Olo runs a US layout. `scripts/keyboard.py` types the character the client sends and ignores how the client produced it, so a Czech layout works without any setting. Characters without a US key go through Olo's own keysym input. Held keys repeat only when the client repeats them for such characters. Dead keys are combined for native clients. That part has unit tests but no test with a real client.

## Web image

The `web` target adds python-websockets, noVNC 1.6.0 and the gateway to the runtime image. [packaging/web.snapshot](../packaging/web.snapshot) lists its extra packages. `scripts/session.sh` checks the password before it starts anything, then watches the gateway like WayVNC. The gateway compares passwords in constant time and allows one wrong guess per second. The browser keeps the password in session storage until the tab closes, so a page reload and a container restart reconnect without asking.

noVNC sends the password over plain HTTP. That is acceptable on loopback and inside an SSH tunnel only.

## Full image

The `full` target adds one layer to `web`: the programs in [packaging/apps.txt](../packaging/apps.txt) and the interface languages. `scripts/build-apps` fetches three Git LFS files and checks them against the hashes in the pinned commit. Olo starts its background services only in a login on a real screen, so `scripts/session.sh` starts the keyring, notifications, Token Manager, Calendar, To-Do and the Armada daemon. The keyring uses a key file because the account has no password.

## Native VNC

The `web` image also listens on container port 5900. `scripts/vncauth.py` speaks RFB 3.3, 3.7 and 3.8 with classic VNC authentication, which every common client has. It encrypts a challenge with DES and uses 8 bytes of the password. Nothing after it is encrypted. A client gets its place only after the password, so a silent connection cannot block the desktop. Wrong passwords share the limit of one guess per second with the page.

A client has 15 seconds to answer the greeting and 3 minutes to enter the password. If another client is connected, it is told so. WayVNC leaves the pointer out of the picture, so `scripts/cursor.py` sends an arrow to clients that accept a pointer shape.

The adapter waits for a real picture before it answers a client. GTK-VNC (`gvnccapture`) is the client used in the test.

## Health check

`olo-health` in the `web` image asks Olo over its socket and reads the greeting of WayVNC, the page and the VNC port. The test freezes the compositor and expects a failure while both ports are still open. Podman runs periodic checks through systemd, so on Chimera run `podman exec olo olo-health` from your own scheduler.

## What the preview verifies

The container starts Olo at 1280 × 800 with software rendering, Deskbar, Tracker and Terminal. WayVNC captures the desktop over a private socket. The host gateway translates keyboard and pointer input through per-client Olo IPC. The browser test typed `echo hello42` into Terminal and observed `hello42` in the resulting frame. A reconnect retained the same session.

The preview is for local evaluation. It has no password prompt beyond possession of the private URL. Keep port 6080 on loopback. Do not forward it to another interface. Input currently supports a fixed display. The client keyboard layout decides which characters arrive. Clipboard and authenticated remote access are outside this preview.

The image published as `docker.io/petrpliska/chimera-olo-vnc:probe` on 2026-12-24 has the digest `sha256:e998332944d3061cce93096697d108bc653c882d157ac8224c995ba9c95ffb71`. That digest passed both audits, the smoke test and `scripts/test-lifecycle`. The first `web` image was `sha256:50e4e6fc0d2969c1bfb3ab771ba3182c7ad0113151983a4706a5916820864c91`. The tags published later that day are:

- `tiny` and `web`: `sha256:09e1a6ba59d9960332a7517cd3537834ef7721055ea21877eb6187aa0124dc5f`
- `full` and `latest`: `sha256:0d8b7c3ff22c04a89c16597d8c41e95886ecc1b6d115ae16d8cb88c8887107ce`

Both passed the audits, the `web` and `keep` scenarios. The full image also passed `scripts/test-apps` and a GTK-VNC login. All are previews: #15 and #22 are still open. The gateway and the start scripts stay on the host.
