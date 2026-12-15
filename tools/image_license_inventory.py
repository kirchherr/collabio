"""Read the installed declarations inside a frozen networkless image, without importing packages."""

import json
import re
from importlib.metadata import distributions
from pathlib import Path


def apk_packages(database: str) -> list[dict[str, str]]:
    packages = []
    for record in database.strip().split("\n\n"):
        fields = {line[0]: line[2:] for line in record.splitlines() if line[:2] in {"P:", "V:", "L:", "o:", "c:"}}
        packages.append(
            {
                "ecosystem": "apk",
                "name": fields["P"],
                "version": fields["V"],
                "source": fields.get("o", fields["P"]),
                "revision": fields.get("c", ""),
                "declaration": fields.get("L", ""),
            }
        )
    return packages


def inventory() -> list[dict[str, str]]:
    packages = apk_packages(Path("/lib/apk/db/installed").read_text())
    for dist in distributions():
        name = re.sub(r"[-_.]+", "-", dist.metadata["Name"]).lower()
        # Older wheels such as CairoSVG use License. Never export a license body.
        declaration = dist.metadata.get("License-Expression") or dist.metadata.get("License", "")
        packages.append(
            {
                "ecosystem": "pypi",
                "name": name,
                "version": dist.version,
                "source": name,
                "declaration": declaration if re.fullmatch(r"[a-zA-Z0-9().+ :_-]{1,160}", declaration) else "",
            }
        )
    return packages


if __name__ == "__main__":
    print(json.dumps(inventory(), sort_keys=True))
