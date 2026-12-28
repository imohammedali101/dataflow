# Holds one program and nothing else: no shell, no package manager. build.sh compiles the program first.
FROM gcr.io/distroless/static-debian12:nonroot
COPY kg.bin /kg
COPY e5-small.mean.json /etc/kg/e5-small.mean.json
ENTRYPOINT ["/kg"]
