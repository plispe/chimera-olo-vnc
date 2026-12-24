ARG BASE
FROM ${BASE} AS runtime-deps
COPY packaging/runtime-apks.txt /etc/olo-runtime-apks
RUN apk add --no-cache chimera-repo-user && apk add --no-cache $(cat /etc/olo-runtime-apks)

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

FROM runtime-deps AS runtime
COPY --from=builder /out/ /opt/olo/
ENV PATH="/opt/olo/bin:${PATH}" OLO_DATA=/opt/olo/data
USER 1000:1000
