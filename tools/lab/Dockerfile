# The lab: Go for real TLS connections, iproute2 for netem. Pinned by digest.
FROM golang:1.26-bookworm@sha256:ea47ee45f1284d60f9cc09cb2c3bb4f508c256b640bd8bb30342ff13d1adcb52
RUN apt-get update -q && apt-get install -y -q --no-install-recommends iproute2 && rm -rf /var/lib/apt/lists/*
WORKDIR /lab
COPY go.mod main.go ./
RUN CGO_ENABLED=0 go build -trimpath -o /usr/local/bin/lab .
ENTRYPOINT ["/usr/local/bin/lab"]
