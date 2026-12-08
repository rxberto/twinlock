# Twinlock's command line in a container, for machines where installing Python
# is not an option. The interface (`twinlock ui`, `twinlock demo`) listens on
# 127.0.0.1 only, so it is for `pip install twinlock` or `uvx`, not for this image.
#
#   docker run --rm -v "$PWD:/data" ghcr.io/rxberto/twinlock scan capture.pcap
#
# Every base image is pinned by digest and every Python package by hash.

# 1. The interface (built into the wheel, as on PyPI).
FROM node:22-slim@sha256:be979e5523c76fa4d5ca4ebd3099078f220aa47ec39c48ad5b5df9314debd6eb AS web
WORKDIR /src
COPY web/package.json web/package-lock.json web/
RUN npm --prefix web ci --no-audit --no-fund
COPY web web
COPY docs/assets/social-preview.png docs/assets/social-preview.png
RUN npm --prefix web run build

# 2. The wheel, and the exact dependencies from uv.lock with their hashes.
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS build
COPY --from=ghcr.io/astral-sh/uv:0.11.32@sha256:df4cae8f3a96d175e2e5f992e597550000edbe78fdc2594d5cd8de1a217f504c /uv /usr/local/bin/uv
WORKDIR /src
COPY pyproject.toml uv.lock README.md LICENSE ./
COPY src src
COPY --from=web /src/src/twinlock/ui src/twinlock/ui
RUN uv build --wheel -o /dist \
 && uv export --locked --no-dev --no-emit-project --format requirements.txt -o /dist/requirements.txt

# 3. What runs: no compilers, no uv, not root.
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
LABEL org.opencontainers.image.source="https://github.com/rxberto/twinlock" \
      org.opencontainers.image.description="Predicts which network connections break when you migrate to post-quantum cryptography." \
      org.opencontainers.image.licenses="Apache-2.0"
RUN --mount=type=bind,from=build,source=/dist,target=/dist \
    pip install --no-cache-dir --require-hashes --no-deps -r /dist/requirements.txt \
 && pip install --no-cache-dir --no-deps /dist/*.whl \
 && useradd --uid 10001 --create-home twinlock
USER 10001
WORKDIR /data
ENTRYPOINT ["twinlock"]
CMD ["--help"]
