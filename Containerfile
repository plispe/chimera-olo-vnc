ARG BASE
# Where the Olo programs come from: the compiled stage, or a published image.
ARG OLO=compiled
FROM ${BASE} AS runtime-deps
COPY packaging/runtime-apks.txt /etc/olo-runtime-apks
# Exclude bundled development files before committing the APK installation layer.
# lavapipe draws without a GPU, the Intel and AMD drivers with --device.
RUN set -eu; apk add --no-cache chimera-repo-user; \
    apk add --no-cache $(cat /etc/olo-runtime-apks); \
    rm -f /usr/include/python*/pyconfig.h /usr/lib/python*/config-*/python.o \
        /usr/share/pkgconfig/shared-mime-info.pc /usr/share/pkgconfig/xkeyboard-config.pc; \
    for driver in intel_hasvk nouveau virtio; do \
        rm -f "/usr/lib/libvulkan_$driver.so" "/usr/share/vulkan/icd.d/${driver}_icd.x86_64.json"; \
    done; \
    test -f /usr/lib/libvulkan_lvp.so

FROM ${BASE} AS builder
WORKDIR /recipe
COPY packaging/build-apks.txt packaging/
RUN apk add --no-cache chimera-repo-user && apk add --no-cache $(cat packaging/build-apks.txt)
COPY versions.env ./
COPY packaging/bin.txt packaging/
COPY scripts/build-olo scripts/stage scripts/
RUN --mount=type=cache,target=/cache/target,id=olo-release-amd64 \
    --mount=type=cache,target=/root/.cargo/registry,id=olo-registry \
    --mount=type=cache,target=/root/.rustup,id=olo-rustup \
    bash scripts/build-olo
RUN llvm-strip --strip-all /out/bin/*

FROM builder AS apps
COPY packaging/apps.txt packaging/
COPY scripts/build-apps scripts/
RUN --mount=type=cache,target=/cache/target,id=olo-apps-amd64 \
    --mount=type=cache,target=/root/.cargo/registry,id=olo-registry \
    --mount=type=cache,target=/root/.rustup,id=olo-rustup \
    bash scripts/build-apps

FROM scratch AS compiled
COPY --from=builder /out/ /opt/olo/

FROM ${OLO} AS olo

FROM runtime-deps AS runtime
COPY --from=olo /opt/olo/ /opt/olo/
ENV PATH="/opt/olo/bin:${PATH}" OLO_DATA=/opt/olo/data
COPY --chmod=755 scripts/session.sh /opt/olo/session.sh
# scripts/start mounts a private host directory here.
RUN install -d -o 1000 -g 1000 -m 700 /exchange /home/olo
USER 1000:1000
ENTRYPOINT ["/opt/olo/session.sh"]

# Python unpacks the archive. The base has no tar.
FROM runtime-deps AS novnc
ARG NOVNC NOVNC_SHA
# Checked below: Podman 4 has no ADD --checksum.
ADD https://codeload.github.com/novnc/noVNC/tar.gz/refs/tags/v${NOVNC} /novnc.tar.gz
RUN echo "${NOVNC_SHA}  /novnc.tar.gz" | sha256sum -c - && \
    mkdir -p /src /out && python3 -m tarfile -e /novnc.tar.gz /src && cd "/src/noVNC-${NOVNC}" && \
    cp -R core vendor LICENSE.txt /out/

# Desktop and browser access in one container. See packaging/web.snapshot.
FROM runtime AS web
ARG WEBSOCKETS
USER 0:0
RUN apk add --no-cache "python-websockets=${WEBSOCKETS}"
COPY --from=novnc /out/ /opt/olo/web/noVNC/
COPY --chmod=644 scripts/gateway.py scripts/input_probe.py scripts/cursor.py scripts/keyboard.py scripts/vncauth.py web/index.html /opt/olo/web/
COPY --chmod=755 scripts/olo-health /usr/local/bin/olo-health
USER 1000:1000
EXPOSE 6080 5900

# The same desktop and access with the other Olo apps, as one more layer.
FROM web AS full
COPY --from=apps /out-apps/ /opt/olo/
