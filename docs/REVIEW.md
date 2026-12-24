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

## What the preview verifies

The container starts Olo at 1280 × 800 with software rendering, Deskbar, Tracker and Terminal. WayVNC captures the desktop over a private socket. The host gateway translates keyboard and pointer input through per-client Olo IPC. The browser test typed `echo hello42` into Terminal and observed `hello42` in the resulting frame. A reconnect retained the same session.

The preview is for local evaluation. It has no password prompt beyond possession of the private URL. Keep port 6080 on loopback. Do not forward it to another interface. Input currently supports a fixed display. The client keyboard layout decides which characters arrive. Clipboard and authenticated remote access are outside this preview.

The image published as `docker.io/petrpliska/chimera-olo-vnc:probe` on 2026-12-24 has the digest `sha256:e998332944d3061cce93096697d108bc653c882d157ac8224c995ba9c95ffb71`. That digest passed both audits, the smoke test and `scripts/test-lifecycle`. The `web` tag published on the same day has the digest `sha256:284b740547ad9c7fba450178acdb772b27a83e372e680f7186ffd3e62087ef94`. It passed the same checks and a login, typing, reload and restart in headless Firefox. Both are previews: #15 and #22 are still open. The gateway and the start scripts stay on the host.
