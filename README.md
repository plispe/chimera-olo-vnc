# chimera-olo-vnc

Run a headless [Olo desktop](https://github.com/plispe/olo/tree/chimera-linux) on Chimera Linux with rootless Podman. The desktop uses its own Wayland compositor and Mesa software rendering. No host GPU or display socket is needed, but an Intel or AMD GPU can help.

## Run it

On Linux amd64 with rootless Podman:

```bash
podman run -d --name olo -p 127.0.0.1:6080:6080 -e OLO_PASSWORD='choose a password' docker.io/petrpliska/chimera-olo-vnc:full
```

| Tag | Contents | Download |
| --- | --- | --- |
| `:full`, `:latest` | the desktop and 19 more apps | 943 MB |
| `:tiny`, `:web` | Deskbar, Tracker and Terminal | 349 MB |

Both offer the browser and classic VNC. Open http://127.0.0.1:6080 and enter the password. `podman stop olo` ends the desktop, `podman start olo` brings up a new one, and `podman rm -f olo` removes it. If the page does not appear, `podman logs olo` says why. A password that is too short ends the container at once.

The container refuses to start without a password of at least 8 characters. `OLO_PASSWORD` is visible in `podman inspect`. To avoid that, store the password as a secret once and replace `-e …` with `--secret olo-password`:

```bash
printf %s 'choose a password' | podman secret create olo-password -
```

### With a VNC client

Publish port 5900 as well, or instead of 6080:

```bash
podman run -d --name olo -p 127.0.0.1:6080:6080 -p 127.0.0.1:5900:5900 -e OLO_PASSWORD='choose a password' docker.io/petrpliska/chimera-olo-vnc:full
```

Connect an ordinary VNC client to `127.0.0.1:5900` with the same password. Classic VNC looks at the first 8 characters only, so make those hard to guess, and use plain ASCII there. If port 5900 is taken, `-p 127.0.0.1:5901:5900` works too.

`podman exec olo olo-health` checks that the desktop, WayVNC, the page and the VNC port all answer.

Whoever knows the password gets a shell in the container, and the container has network access. Keep `127.0.0.1` in every `-p` option: neither connection is encrypted. The page refuses any address other than `127.0.0.1` or `localhost`. The VNC port has no such check. For a remote host, use `ssh -L 6080:127.0.0.1:6080 -L 5900:127.0.0.1:5900 host` and connect locally. One client can connect at a time, in the browser or over VNC.

### Keep your files

Everything is lost with the container unless you add a volume:

```bash
podman run -d --name olo -p 127.0.0.1:6080:6080 -e OLO_PASSWORD='choose a password' -v olo-home:/home/olo docker.io/petrpliska/chimera-olo-vnc:full
```

The volume holds files, settings and accounts. The keyring's key lies beside the keyring, so whoever can read the volume can read the saved passwords. `podman volume rm olo-home` deletes it all.

### Draw on the GPU

Add `--device /dev/dri/renderD128` to `podman run`. Your user needs read and write access to that file. Scrolling text then took 27 % of one core instead of 66 % on an Intel GPU. The container gets access to the GPU, so leave the option out if you do not trust what runs inside. AMD is untested. With other GPUs the desktop draws in software.

### What does not work in the full image

- **Rex** has no local server. Olo's client is included, the server is a separate program from another vendor. Rex and Armada also lack the helpers they install on other computers.
- **Armada** and **Token Manager** run, but the image has no `claude`, `codex`, `git` or `ssh`.
- **Log Viewer** finds no journal. Preferences for Bluetooth, Wi-Fi, sound and power have no hardware to control.
- **Weather**, **Telegram**, **Mail** and **Calendar** need your own key or account.

## Interactive preview on Chimera Linux

This keeps the container without any network. The gateway runs on the host instead.

Build the image below once. Run `scripts/start` on a Chimera amd64 host with rootless Podman, Python 3.15, apk, curl and tar. Open the private link printed by the script in a browser on the same host. Retrieve it again with `cat "$XDG_RUNTIME_DIR/chimera-olo-vnc/url"`. Treat the full link as a password. Close the tab to disconnect. Reopen the link to resume. `scripts/start` is safe to repeat: it prints the link of a running session and repairs a stopped gateway. `scripts/restart` replaces the desktop and keeps the link. Run `scripts/stop` to discard the desktop, the link and its temporary files.

The gateway serves noVNC 1.6.0 on 127.0.0.1:6080 and verifies the WebSocket origin and a random session key. One client can connect at a time. Local RFB 3.8 clients with Unix socket support can use `$XDG_RUNTIME_DIR/chimera-olo-vnc/client.sock` instead. No TCP VNC port is open. The container has no network. The host downloads web assets once and keeps them in `~/.cache/chimera-olo-vnc`. The preview supports a fixed display and raw frames. Typing follows the keyboard layout of the client, including Czech. Clipboard and remote access remain open.

### Native VNC window

Close the browser tab and run `scripts/view` on the same host. The GTK-VNC viewer uses the private Unix socket with the RFB shared flag set. It requires Python 3, PyGObject, GTK 3 and GTK-VNC 2.0 introspection bindings. Closing the window leaves the session running. Only one viewer can connect at a time.

## Try the container

On Linux amd64, use rootless Podman, Bash and Python 3 with Pillow on the host. The build downloads the pinned Olo source. The smoke test can also use Pillow from a prepared sibling Olo checkout.

```bash
scripts/image -t localhost/chimera-olo-vnc:probe
scripts/image --target web -t localhost/chimera-olo-vnc:web
scripts/image --target full -t localhost/chimera-olo-vnc:full
scripts/smoke localhost/chimera-olo-vnc:probe desktop.png
```

If you already have the image, run only the second command. The test saves a screenshot and removes its temporary container. It opens no TCP port. The image starts the desktop by itself, but only offers it on a private socket in `/exchange`. Use `scripts/start` to connect.

A preview build is published as `docker.io/petrpliska/chimera-olo-vnc:probe`. To use it without building, pull it and set `OLO_IMAGE=docker.io/petrpliska/chimera-olo-vnc:probe` for `scripts/start`.

## First release

We plan to support one user per container, one display at 1×, a private D-Bus, authenticated VNC on host loopback, clean shutdown and reconnection to the same desktop. The browser client comes in the separate `web` image. The first release excludes GDM, X11 sessions, browsers, audio forwarding, clipboard sharing and hardware acceleration.

Keep compilers, headers, source trees, Cargo caches and test tools out of every runtime layer. Audit the exported image before distribution. Changes to Olo itself belong in [the Chimera fork](https://github.com/plispe/olo/tree/chimera-linux).

[Implementation handoff](docs/HANDOFF.md) · [Research](docs/RESEARCH.md) · [Roadmap](docs/ROADMAP.md) · [Releases](docs/RELEASE.md) · [Issues](https://github.com/plispe/chimera-olo-vnc/issues)
