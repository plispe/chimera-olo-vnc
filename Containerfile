ARG BASE
FROM ${BASE} AS runtime-deps
COPY packaging/runtime-apks.txt /etc/olo-runtime-apks
# Exclude bundled development files before committing the APK installation layer.
# Only lavapipe serves the headless Vulkan clients.
RUN set -eu; apk add --no-cache chimera-repo-user; \
    apk add --no-cache $(cat /etc/olo-runtime-apks); \
    rm -f /usr/include/python*/pyconfig.h /usr/lib/python*/config-*/python.o \
        /usr/share/pkgconfig/shared-mime-info.pc /usr/share/pkgconfig/xkeyboard-config.pc; \
    for driver in intel intel_hasvk nouveau radeon virtio; do \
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

FROM runtime-deps AS runtime
COPY --from=builder /out/ /opt/olo/
ENV PATH="/opt/olo/bin:${PATH}" OLO_DATA=/opt/olo/data
COPY --chmod=755 scripts/session.sh /opt/olo/session.sh
# scripts/start mounts a private host directory here.
RUN install -d -o 1000 -g 1000 -m 700 /exchange
USER 1000:1000
ENTRYPOINT ["/opt/olo/session.sh"]
