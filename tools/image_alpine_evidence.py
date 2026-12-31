"""Read only selected public package files in an isolated immutable Alpine image."""

import base64
import hashlib
import json
import re
from pathlib import Path


def capture() -> dict:
    paths = [
        Path("/etc") / name
        for name in ("alpine-release", "services", "protocols", "krb5.conf", "ssl/certs/ca-certificates.crt")
    ]
    keys = sorted(Path("/etc/apk/keys").glob("*.rsa.pub"))
    if not keys:
        raise ValueError("Missing APK verification keys")
    hashes = {}
    for path in paths + keys:
        if path.resolve() != path or not path.is_file() or path.stat().st_size > 2**20:
            raise ValueError("Unexpected Alpine input")
        hashes[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    certificates = re.findall(
        rb"-----BEGIN CERTIFICATE-----\s+([A-Za-z0-9+/=\s]+)-----END CERTIFICATE-----", paths[-1].read_bytes()
    )
    if not certificates or len(certificates) != paths[-1].read_bytes().count(b"-----BEGIN CERTIFICATE-----"):
        raise ValueError("Invalid CA bundle")
    return {
        "files": hashes,
        "certificate_der": sorted(
            hashlib.sha256(base64.b64decode(b"".join(data.split()), validate=True)).hexdigest() for data in certificates
        ),
    }


if __name__ == "__main__":
    print(json.dumps(capture(), sort_keys=True))
