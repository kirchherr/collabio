FROM python:3.12-alpine@sha256:c5ba3deef00c7758561a0f03c26f44f10589263d40e732b8748e0d1f38f6dd89
RUN apk add --no-cache fontforge=20251009-r1 py3-fonttools=4.60.1-r1 binutils=2.45.1-r1
USER 1000:1000
WORKDIR /work
