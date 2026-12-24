# Releases and updates

## What CI does

`.github/workflows/check.yml` runs on pull requests and on `main`. It builds both images, audits every layer, compares the packages with the snapshots and runs the smoke test and the `web` scenario. It has no registry login and cannot publish.

It does not build the full image, whose apps take about 15 minutes to compile on a fast computer. It does not compile Olo. `scripts/image --prebuilt` takes the programs from the published digest in [packaging/prebuilt.env](../packaging/prebuilt.env) and refuses if `OLO_REV` has moved on. The scenarios `restart`, `crash`, `ended` and `refuse` need a Chimera host, because `scripts/start` uses `apk`. Run them locally.

## Publish

Petr approves each release. On a Chimera host, with a clean checkout of the commit to release:

```bash
scripts/image --target web -t localhost/chimera-olo-vnc:candidate    # or --target full
audit=$(mktemp -d)
podman save --format oci-dir -o "$audit/image" localhost/chimera-olo-vnc:candidate
python3 scripts/check-layers.py "$audit/image"
python3 scripts/check-runtime.py "$audit/image"
OLO_WEB_IMAGE=localhost/chimera-olo-vnc:candidate scripts/test-lifecycle
OLO_FULL_IMAGE=localhost/chimera-olo-vnc:candidate scripts/test-apps pictures    # full only
podman push --digestfile "$audit/digest" localhost/chimera-olo-vnc:candidate docker://docker.io/petrpliska/chimera-olo-vnc:tiny
cat "$audit/digest"
```

Push the small image to `tiny` and `web`, the full one to `full` and `latest`. Look at the pictures: an app can open its window and still say that it cannot work. The digest must equal the one in `$audit/image/index.json`. Record it in [REVIEW.md](REVIEW.md).

## Roll back

Every published digest stays available. Users can run an older one at once with `docker.io/petrpliska/chimera-olo-vnc@sha256:…`. To move the tag back, pull that digest, push it to the tag as above and compare the digest again. Earlier digests are in the history of REVIEW.md.

## Update one thing at a time

- **Olo:** change `OLO_REV`, `LOCK_SHA` and `NIGHTLY` in [versions.env](../versions.env). Compile with `scripts/image`, publish the result and then update `packaging/prebuilt.env`. It must point to a `runtime` image, never to `web`.
- **Chimera base and packages:** change `BASE` or `packaging/runtime-apks.txt`. Chimera is a rolling distribution and keeps only current packages, so a pinned version can disappear and stop the build. Review the difference before changing `packaging/runtime.snapshot`.
- **Browser client:** change [packaging/web.env](../packaging/web.env) and `packaging/web.snapshot`.
