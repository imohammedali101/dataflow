# THROWAWAY PROTOTYPE. Builds only the patched Go server and lays it over the official v1.1.0 image.
FROM golang:1.25-bookworm AS build
ENV GOTOOLCHAIN=auto GOPROXY=https://proxy.golang.org,direct GOMODCACHE=/c/mod GOCACHE=/c/build GOFLAGS=-p=2
RUN apt-get update && apt-get install -y --no-install-recommends clang-19 lld-19 libstdc++-12-dev libpcre2-dev pkg-config python3-pip python3-requests patch binutils zlib1g-dev && rm -rf /var/lib/apt/lists/* \
 && pip3 install --break-system-packages --no-cache-dir cmake && ln -s /usr/bin/clang++-19 /usr/local/bin/clang++ && ln -s /usr/bin/clang-19 /usr/local/bin/clang \
 && printf '#!/bin/sh\nshift\nexec python3 "$@"\n' > /usr/local/bin/uv && chmod +x /usr/local/bin/uv
WORKDIR /ragflow
COPY go.mod go.sum ./
RUN --mount=type=cache,id=rfprobe_go,target=/c go mod download
COPY . .
RUN patch -p1 < 0001.patch && git init -q . && ./build.sh --cpp
RUN pip3 install --break-system-packages --no-cache-dir huggingface_hub && ln -s /usr/bin/ld.lld-19 /usr/bin/ld.lld
RUN --mount=type=cache,id=rfprobe_go,target=/c --mount=type=cache,id=rfprobe_native,target=/root/ragflow-native-libs ./build.sh --go && ls -la bin
FROM infiniflow/ragflow:v1.1.0
COPY --from=build --chmod=755 /ragflow/bin/ragflow_server /ragflow/bin/ragflow_server
