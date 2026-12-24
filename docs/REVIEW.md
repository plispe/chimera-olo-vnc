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

Do not use `podman restart` for this preview. The container is started with automatic removal. `scripts/start` and `scripts/stop` manage the container and its temporary state together.

## What the preview verifies

The container starts Olo at 1280 × 800 with software rendering, Deskbar, Tracker and Terminal. WayVNC captures the desktop over a private socket. The host gateway translates a limited US keyboard and pointer input through per-client Olo IPC. The browser test typed `echo hello42` into Terminal and observed `hello42` in the resulting frame. A reconnect retained the same session.

The preview is for local evaluation. It has no password prompt beyond possession of the private URL. Keep port 6080 on loopback. Do not forward it to another interface. Input currently supports a fixed display and a US keymap. Clipboard and authenticated remote access are outside this preview.

The container image digest used in the initial smoke test was `sha256:e1f5337b155604e32e4d550bc122c061fc806f43ef104dbdecd1d2c379dca3f3`. The private noVNC gateway and persistent start scripts are host-side changes after that image build.
