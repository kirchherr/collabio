ARG ALPINE_BASE_IMAGE

FROM ${ALPINE_BASE_IMAGE} AS storage_runtime

ARG LVM2_VERSION
ARG CRYPTSETUP_VERSION
ARG EUDEV_VERSION
ARG DEVICE_MAPPER_VERSION
ARG UTIL_LINUX_VERSION

RUN apk add --no-cache \
      "cryptsetup=${CRYPTSETUP_VERSION}" \
      "device-mapper=${DEVICE_MAPPER_VERSION}" \
      "eudev=${EUDEV_VERSION}" \
      "lvm2=${LVM2_VERSION}" \
      "util-linux=${UTIL_LINUX_VERSION}"

# Only the read-only exporter is runnable. k3d starts the pinned upstream K3s image.
RUN set -eu; set -- lib usr/lib sbin usr/sbin bin/udevadm etc/lvm etc/udev; \
    find "$@" -exec touch -h -t 200001010000 {} + \
    && tar --exclude=lib/apk -cf /storage.tar "$@" \
    && chmod 0444 /storage.tar

FROM ${ALPINE_BASE_IMAGE}
COPY --from=storage_runtime /storage.tar /storage.tar
USER 65532:65532
ENTRYPOINT ["/bin/cat", "/storage.tar"]
