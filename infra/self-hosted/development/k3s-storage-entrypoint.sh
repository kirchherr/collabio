#!/bin/sh

set -eu

# The launcher substitutes the payload hash before mounting this hook.
printf '%s  %s\n' '@PAYLOAD_SHA256@' /opt/collabio-storage.tar | sha256sum -c -
tar -xf /opt/collabio-storage.tar -C /
chmod 1777 /tmp
command -v lvm >/dev/null
command -v cryptsetup >/dev/null
command -v udevadm >/dev/null
test "$(printf collabio | xargs printf %s)" = collabio

install -d -m 0755 /run/udev

if [ ! -S /run/udev/control ]; then
  /sbin/udevd --daemon --resolve-names=never
fi

attempt=0
while [ ! -S /run/udev/control ]; do
  attempt=$((attempt + 1))
  if [ "$attempt" -ge 50 ]; then
    printf 'udev control socket did not become ready\n' >&2
    exit 1
  fi
  sleep 0.1
done

# A socket may briefly exist even if udevd fails to acquire an inotify instance.
# eudev 3.2.14 supports a bounded rules reload but no control ping.
udevadm control --timeout=5 --reload
test -S /run/udev/control
