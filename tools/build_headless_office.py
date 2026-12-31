"""Repackage the verified Alpine LibreOffice payload for offline document conversion."""

import hashlib
import shutil
import subprocess
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

VERSION = "25.8.7.3-r0"
COMMIT = "689d7588bdeeb05d867cdc7914c08f512f40eab4"
MEDIA = {"libavmediagst.so", "libavmediagtk.so", "libavmediaqt6.so"}
PLUGINS = MEDIA | {"liblibreofficekitgtk.so"}
OUTPUT = Path("/output")
KEY = Path("/signing/headless.rsa")


def trim_plugins(root: Path) -> set[str]:
    program = root / "usr/lib/libreoffice/program"
    registry = program / "services/services.rdb"
    namespace = "http://openoffice.org/2010/uno-components"
    ET.register_namespace("", namespace)
    tree = ET.parse(registry)
    components = tree.getroot()
    for name in sorted(MEDIA):
        uri = f"vnd.sun.star.expand:$LO_LIB_DIR/{name}"
        (component,) = components.findall(f"{{{namespace}}}component[@uri='{uri}']")
        components.remove(component)
    tree.write(registry, encoding="utf-8", xml_declaration=True)

    # Drop a shared-library requirement only when its last consumer disappears.
    plugins = {program / name for name in PLUGINS}
    removed: set[str] = set()
    retained: set[str] = set()
    listing = subprocess.check_output(["scanelf", "-BRn", "-F", "%n %F", root], text=True)
    for line in listing.splitlines():
        libraries, _, filename = line.partition(" ")
        target = removed if Path(filename) in plugins else retained
        target.update(f"so:{name}" for name in libraries.split(",") if name)
    for path in plugins:
        path.unlink()
    return removed - retained


def main() -> None:
    package = Path(f"libreoffice-common-{VERSION}.apk")
    subprocess.run(["apk", "verify", package], check=True)
    info = subprocess.check_output(["tar", "xzOf", package, ".PKGINFO"], text=True)
    fields: dict[str, list[str]] = defaultdict(list)
    for line in info.splitlines():
        if line and not line.startswith("#"):
            key, value = line.split(" = ", 1)
            fields[key].append(value)
    for key, expected in {
        "pkgname": "libreoffice-common",
        "pkgver": VERSION,
        "origin": "libreoffice",
        "commit": COMMIT,
        "license": "MPL-2.0",
    }.items():
        if fields[key] != [expected]:
            raise ValueError(f"Unexpected LibreOffice {key}")

    root = Path("payload")
    root.mkdir()
    subprocess.run(["apk", "extract", "--destination", root, package], check=True)
    unused = trim_plugins(root) & set(fields["depend"])
    if unused != {
        "so:libQt6Core.so.6",
        "so:libQt6Gui.so.6",
        "so:libQt6Multimedia.so.6",
        "so:libQt6MultimediaWidgets.so.6",
        "so:libQt6Widgets.so.6",
        "so:libgdk-3.so.0",
        "so:libgstpbutils-1.0.so.0",
        "so:libgstreamer-1.0.so.0",
        "so:libgstvideo-1.0.so.0",
        "so:libgtk-3.so.0",
        "so:libgtk-4.so.1",
    }:
        raise ValueError(f"Review changed plugin dependencies: {sorted(unused)}")
    provides = set(fields["provides"])
    for name in PLUGINS:
        provides.remove(f"so:{name}=0")
    provides.add(f"libreoffice-common={VERSION}")
    notices = root / "usr/share/doc/collabio-libreoffice-headless"
    notices.mkdir(parents=True)
    (notices / "upstream.PKGINFO").write_text(info)
    with package.open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    (notices / "CHANGES").write_text(
        f"Alpine {package} SHA256 {checksum}\n"
        f"Collabio removed {', '.join(sorted(PLUGINS))}, associated UNO registrations and unused dependencies.\n"
    )
    metadata = {
        "name": "collabio-libreoffice-headless",
        "description": "LibreOffice common files without multimedia and GTK integration",
        "version": VERSION,
        "origin": "libreoffice",
        "repo-commit": COMMIT,
        "license": "MPL-2.0",
        "url": fields["url"][0],
        "depends": " ".join(sorted(set(fields["depend"]) - unused)),
        "provides": " ".join(sorted(provides)),
    }
    keys = OUTPUT / "keys"
    shutil.copytree("/etc/apk/keys", keys)
    subprocess.run(["openssl", "genrsa", "-out", KEY, "3072"], check=True)
    subprocess.run(["openssl", "rsa", "-in", KEY, "-pubout", "-out", keys / "headless.rsa.pub"], check=True)
    args = [arg for key, value in metadata.items() for arg in ("-I", f"{key}:{value}")]
    result = OUTPUT / "headless.apk"
    subprocess.run(["apk", "mkpkg", "--sign-key", KEY, *args, "-F", root, "-o", result], check=True)
    subprocess.run(["apk", "--keys-dir", keys, "verify", result], check=True)


if __name__ == "__main__":
    main()
