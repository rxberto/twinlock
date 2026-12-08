# Wireshark's tshark for scripts/compare.py, pinned so the comparison can be run again.
FROM debian:trixie-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0
RUN apt-get update -qq \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends tshark=4.4.19-0+deb13u1 \
 && rm -rf /var/lib/apt/lists/*
USER 65534
ENTRYPOINT ["tshark"]
