# chimera-olo-vnc

Run a headless [Olo desktop](https://github.com/plispe/olo/tree/chimera-linux) on Chimera Linux with rootless Podman. The desktop uses its own Wayland compositor and Mesa software rendering. No host GPU or display socket is needed.

**Current status** · The container smoke test starts Deskbar, Tracker and Terminal and reads a 1280 × 800 frame through a private WayVNC socket. Input works in a separate host test with a custom client. Authenticated network access and a persistent desktop for standard VNC clients are still in development.

## Try the container

On Linux amd64, use rootless Podman, Bash and Python 3 with Pillow on the host. The build downloads the pinned Olo source. The smoke test can also use Pillow from a prepared sibling Olo checkout.

```bash
scripts/image -t localhost/chimera-olo-vnc:probe
scripts/smoke localhost/chimera-olo-vnc:probe desktop.png
```

If you already have the image, run only the second command. The test saves a screenshot and removes its temporary container. It opens no TCP port. Running the image directly starts the base shell until the session entrypoint is ready.

## First release

We plan to support one user per container, one display at 1×, a private D-Bus, authenticated VNC on host loopback, clean shutdown and reconnection to the same desktop. The first release excludes GDM, X11 sessions, browsers, audio forwarding, clipboard sharing, persistent profiles and hardware acceleration. A separate noVNC profile will follow.

Keep compilers, headers, source trees, Cargo caches and test tools out of every runtime layer. Audit the exported image before distribution. Changes to Olo itself belong in [the Chimera fork](https://github.com/plispe/olo/tree/chimera-linux).

[Implementation handoff](docs/HANDOFF.md) · [Research](docs/RESEARCH.md) · [Roadmap](docs/ROADMAP.md) · [Issues](https://github.com/plispe/chimera-olo-vnc/issues)
