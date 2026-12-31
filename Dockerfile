FROM mcr.microsoft.com/playwright:v1.63.0-noble@sha256:eff16c30e6f3f4af0a03fa4b706120d5e9b0891c344a27d64559aff5900a4a27 AS office-frontend
WORKDIR /office-build
COPY frontend/office/package.json frontend/office/package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY frontend/office/build.mjs ./
COPY app/suite/ui/office/ ./src/
RUN npm run build

FROM python:3.12-alpine@sha256:c5ba3deef00c7758561a0f03c26f44f10589263d40e732b8748e0d1f38f6dd89 AS python-base

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1
ENV PIP_DISABLE_PIP_VERSION_CHECK=1
ENV PIP_ROOT_USER_ACTION=ignore

ARG LIBUUID_VERSION=2.42.3-r1
ARG BUSYBOX_VERSION=1.37.0-r35
ARG KRB5_VERSION=1.22.5-r0
ARG OPENSSL_VERSION=3.5.10-r0
ARG SQLITE_LIBS_VERSION=3.54.1-r2
RUN apk add --no-cache \
        "sqlite-libs=${SQLITE_LIBS_VERSION}" \
        "libuuid=${LIBUUID_VERSION}" \
        "busybox=${BUSYBOX_VERSION}" \
        "busybox-binsh=${BUSYBOX_VERSION}" \
        "ssl_client=${BUSYBOX_VERSION}" \
        "krb5-libs=${KRB5_VERSION}" \
        "libcrypto3=${OPENSSL_VERSION}" \
        "libssl3=${OPENSSL_VERSION}"

WORKDIR /workspace

FROM python-base AS base
ARG LIBPQ_VERSION=18.7-r0
RUN apk add --no-cache "libpq=${LIBPQ_VERSION}"
COPY requirements.lock .
RUN python -m pip install --require-hashes --requirement requirements.lock
RUN --network=none --mount=type=bind,source=tools/bind_system_libpq.py,target=/bind_system_libpq.py \
    python -I -B /bind_system_libpq.py && python -I -B -c 'import psycopg'

FROM base AS dev

COPY requirements-dev.lock .
COPY requirements-preview.lock .
COPY requirements-decoder.lock .
RUN python -m pip install --require-hashes --requirement requirements-dev.lock

COPY --from=office-frontend /office-build/dist /opt/collabio-office

COPY app ./app
COPY tests ./tests
COPY pyproject.toml .
COPY .trivyignore.yaml .

ENV PYTHONPATH=/workspace/app

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

FROM base AS runtime

RUN addgroup -S -g 10001 collabio \
    && adduser -S -D -H -u 10001 -G collabio collabio \
    && mkdir --parents /workspace/data \
    && chown 10001:10001 /workspace/data

COPY --from=office-frontend /office-build/dist /opt/collabio-office

COPY --chown=10001:10001 app ./app
COPY --chmod=0444 docs/kms_adapter_policy.json docs/legacy_sql_connector_policy.json docs/retention_manifest_policy.json docs/storage_adapter_policy.json ./docs/
COPY --chmod=0444 docs/modules/module_implementation_contract.json ./docs/modules/
COPY --chmod=0444 docs/operations/backup_failover_policy.json ./docs/operations/
COPY --chown=10001:10001 docs/operations/genoffice_evaluation_policy.json ./docs/operations/genoffice_evaluation_policy.json
COPY --chown=10001:10001 docs/operations/productivity_pilot_policy.json ./docs/operations/productivity_pilot_policy.json
COPY --chown=10001:10001 infra/self-hosted/provider-stack-policy.json ./infra/self-hosted/provider-stack-policy.json
RUN chmod 0555 docs docs/modules docs/operations

ENV PYTHONPATH=/workspace/app

EXPOSE 8000

USER 10001:10001

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

FROM rust:1.94.0-alpine3.23@sha256:ff0adc35894eb79586ce752a1b5a9eadc88b938c56d8f2b4b537b6258ff3fa10 AS eps-renderer
WORKDIR /build
ENV CARGO_BUILD_JOBS=2
ADD --checksum=sha256:fb53604bb3adb21bf08e2ba8277a9b6aa33e3d67345adf53f9889a71b3978cf2 https://static.crates.io/crates/cargo-auditable/cargo-auditable-0.7.8.crate /build/audit.crate
RUN tar xzf audit.crate && cargo install --locked --path cargo-auditable-0.7.8
ADD --checksum=sha256:5e6c263d40822daecf2d514506756bf88a538b28b93a010feb9ff8144fb86cfc https://static.crates.io/crates/pscat/pscat-0.8.0.crate /build/pscat.crate
RUN tar xzf pscat.crate
WORKDIR /build/pscat-0.8.0
RUN cargo auditable build --release --locked --no-default-features --bin pscat
RUN mkdir /notices && cp LICENSE-* THIRD_PARTY_NOTICES.md /notices/ \
    && find fonts -type f \( -name '*LICENSE*' -o -name 'PROVENANCE.md' \) -exec cp --parents {} /notices/ \;
# Bind the redistributed notices to the Rust inventory checked against CycloneDX in CI.
COPY tools/pscat-runtime.txt /notices/
RUN set -eu; while IFS=@ read -r crate version; do \
        test "$crate" != pscat || continue; \
        dest="/notices/crates/$crate-$version"; mkdir -p "$dest"; \
        for src in "$CARGO_HOME"/registry/src/*/"$crate-$version"; do \
            find "$src" -maxdepth 1 -type f \( -iname '*licen*' -o -iname 'copying*' -o -iname 'notice*' \) \
                -exec cp {} "$dest/" \; ; \
        done; \
        test -n "$(ls -A "$dest")"; \
    done < /notices/pscat-runtime.txt

FROM python-base AS pillow-profile
COPY requirements-preview.lock .
RUN python -m pip install --require-hashes --requirement requirements-preview.lock --target /pillow --no-compile
RUN --network=none --mount=type=bind,source=tools/pillow_profile.py,target=/profile.py \
    python -I -B /profile.py /pillow

FROM python-base AS office-image-decoder

COPY requirements-decoder.lock .
COPY --from=pillow-profile /pillow/ /usr/local/lib/python3.12/site-packages/
ARG CAIRO_VERSION=1.18.4-r1
RUN apk add --no-cache "cairo=${CAIRO_VERSION}" \
    && python -m pip install --require-hashes --requirement requirements-decoder.lock \
    && addgroup -S -g 10001 images \
    && adduser -S -D -H -u 10001 -G images images \
    && mkdir -p /run/office-images \
    && chown 10001:10001 /run/office-images
COPY --from=eps-renderer /build/pscat-0.8.0/target/release/pscat /usr/local/bin/pscat
COPY --from=eps-renderer /notices/ /usr/share/licenses/pscat/
COPY --chmod=0444 app/suite/platform/office_image_codec.py app/suite/platform/office_image_worker.py /workspace/app/suite/platform/
RUN chmod 0555 app app/suite app/suite/platform
ENV PYTHONPATH=/workspace/app
USER 10001:10001
ENTRYPOINT ["python", "-m", "suite.platform.office_image_worker"]

FROM python-base AS headless-office-build
WORKDIR /build
RUN apk add --no-cache "openssl=${OPENSSL_VERSION}" && apk fetch --no-cache libreoffice-common
COPY tools/build_headless_office.py .
# The signing key never leaves tmpfs. Only the package and public keys are mounted during installation.
RUN --network=none --mount=type=tmpfs,target=/signing python build_headless_office.py

FROM base AS preview-renderer

COPY requirements-preview.lock .
COPY --from=pillow-profile /pillow/ /usr/local/lib/python3.12/site-packages/

# Keep the Alpine fix for CVE-2026-58016 in the preview dependency set.
ARG GLIB_VERSION=2.88.4-r1
ARG LIBREOFFICE_VERSION=25.8.7.3-r0
ARG QPDF_VERSION=12.3.2-r0
ARG POPPLER_UTILS_VERSION=25.12.0-r1
ARG FONTCONFIG_VERSION=2.17.1-r1
ARG DEJAVU_FONT_VERSION=2.37-r6
ARG LIBERATION_FONT_VERSION=2.1.5-r2
ARG NARROW_FONT_VERSION=1.07.6-r2

RUN --mount=type=bind,from=headless-office-build,source=/output,target=/packages \
    apk --keys-dir /packages/keys add --no-cache /packages/headless.apk \
        "glib=${GLIB_VERSION}" \
        "libreoffice-writer=${LIBREOFFICE_VERSION}" \
        "libreoffice-calc=${LIBREOFFICE_VERSION}" \
        "libreoffice-impress=${LIBREOFFICE_VERSION}" \
        "qpdf=${QPDF_VERSION}" \
        "poppler-utils=${POPPLER_UTILS_VERSION}" \
        "fontconfig=${FONTCONFIG_VERSION}" \
        "font-dejavu=${DEJAVU_FONT_VERSION}" \
        "font-liberation=${LIBERATION_FONT_VERSION}" \
        "font-liberation-sans-narrow=${NARROW_FONT_VERSION}" \
    && addgroup -S -g 10002 preview \
    && adduser -S -D -H -u 10002 -G preview preview \
    && mkdir --parents /job/control /job/input /job/cdr /job/output /job/tmp \
    && chown -R 10002:10002 /job

COPY --chown=10002:10002 app ./app

ENV PYTHONPATH=/workspace/app
ENV HOME=/job/tmp/home
ENV TMPDIR=/job/tmp

WORKDIR /job
USER 10002:10002

ENTRYPOINT ["python", "-m", "suite.platform.source_object_preview_conversion_worker"]

FROM base AS openxml-validator-build

ARG DOTNET8_SDK_VERSION=8.0.134-r0

RUN apk add --no-cache "dotnet8-sdk=${DOTNET8_SDK_VERSION}"

WORKDIR /src/openxml-validator
COPY tools/openxml-validator/Collabio.OpenXmlValidator.csproj .
COPY tools/openxml-validator/packages.lock.json .
RUN dotnet restore --locked-mode
COPY tools/openxml-validator/Program.cs .
RUN dotnet publish --configuration Release --no-restore --output /opt/collabio-openxml-validator \
    && find /opt/collabio-openxml-validator -type f -exec chmod 0444 {} +

FROM base AS libreoffice-fidelity-runner

ARG LIBREOFFICE_VERSION=25.8.7.3-r0
ARG POPPLER_UTILS_VERSION=25.12.0-r1
ARG FONTCONFIG_VERSION=2.17.1-r1
ARG DEJAVU_FONT_VERSION=2.37-r6
ARG LIBERATION_FONT_VERSION=2.1.5-r2
ARG NARROW_FONT_VERSION=1.07.6-r2
ARG DOTNET8_RUNTIME_VERSION=8.0.34-r0

RUN --mount=type=bind,from=headless-office-build,source=/output,target=/packages \
    apk --keys-dir /packages/keys add --no-cache /packages/headless.apk \
        "libreoffice-writer=${LIBREOFFICE_VERSION}" \
        "poppler-utils=${POPPLER_UTILS_VERSION}" \
        "fontconfig=${FONTCONFIG_VERSION}" \
        "font-dejavu=${DEJAVU_FONT_VERSION}" \
        "font-liberation=${LIBERATION_FONT_VERSION}" \
        "font-liberation-sans-narrow=${NARROW_FONT_VERSION}" \
        "dotnet8-runtime=${DOTNET8_RUNTIME_VERSION}" \
    && addgroup -S -g 10004 fidelity \
    && adduser -S -D -H -u 10004 -G fidelity fidelity \
    && mkdir --parents /job/input /job/output /job/tmp/home \
    && chown -R 10004:10004 /job

COPY --from=openxml-validator-build /opt/collabio-openxml-validator /opt/collabio-openxml-validator
COPY --chown=10004:10004 app ./app

ENV PYTHONPATH=/workspace/app \
    HOME=/job/tmp/home \
    TMPDIR=/job/tmp \
    DOTNET_CLI_TELEMETRY_OPTOUT=1 \
    DOTNET_NOLOGO=1

WORKDIR /job
USER 10004:10004

ENTRYPOINT ["python", "-m", "suite.operations.genoffice_docx_libreoffice_runner"]

FROM base AS word-fidelity-collector

ARG POPPLER_UTILS_VERSION=25.12.0-r1
ARG DOTNET8_RUNTIME_VERSION=8.0.34-r0

RUN apk add --no-cache \
        "poppler-utils=${POPPLER_UTILS_VERSION}" \
        "dotnet8-runtime=${DOTNET8_RUNTIME_VERSION}" \
    && addgroup -S -g 10005 wordcollector \
    && adduser -S -D -H -u 10005 -G wordcollector wordcollector \
    && mkdir --parents /job/input /job/handoff /job/output /job/tmp/home \
    && chown -R 10005:10005 /job

COPY --from=openxml-validator-build /opt/collabio-openxml-validator /opt/collabio-openxml-validator
COPY --chown=10005:10005 app ./app

ENV PYTHONPATH=/workspace/app \
    HOME=/job/tmp/home \
    TMPDIR=/job/tmp \
    DOTNET_CLI_TELEMETRY_OPTOUT=1 \
    DOTNET_NOLOGO=1

WORKDIR /job
USER 10005:10005

ENTRYPOINT ["python", "-m", "suite.operations.genoffice_docx_word_runner"]
