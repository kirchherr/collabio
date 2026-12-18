"""Publish only finding identifiers and locations from the CI scanner's private reports."""

import base64
import hashlib
import json
import re
import sys
from pathlib import Path

TARGETS = {"runtime", "preview-renderer", "office-image-decoder"}
FIELDS = {
    "Vulnerabilities": ("VulnerabilityID", "PkgName", "InstalledVersion", "FixedVersion"),
    "Misconfigurations": ("ID", "AVDID"),
    "Secrets": ("RuleID", "StartLine", "EndLine"),
    "Licenses": ("Name", "PkgName", "Category"),
}


def package_key(ecosystem: str, name: str) -> tuple[str, str]:
    if ecosystem == "pypi":
        name = re.sub(r"[-_.]+", "-", name).lower()
    return ecosystem, name


def license_summary(findings: list[dict], components: list[dict], installed: list[dict], config_id: str) -> dict:
    """Keep the original scanner labels alongside installed declarations, never infer a grant."""
    inventory = {package_key(p["ecosystem"], p["name"]): p for p in installed}
    if not inventory or len(inventory) != len(installed):
        raise ValueError("Empty or ambiguous package inventory")
    packages: dict[tuple[str, str], dict] = {}
    for component in components:
        purl = component.get("purl", "")
        if not purl.startswith(("pkg:apk/", "pkg:pypi/")):
            continue
        key = package_key(purl.split("/", 1)[0][4:], component["name"])
        if key in packages:
            raise ValueError("Ambiguous SBOM package")
        packages[key] = component
    if packages.keys() != inventory.keys() or any(
        inventory[key]["version"] != item["version"] for key, item in packages.items()
    ):
        raise ValueError("Installed packages differ from SBOM")

    covered = set()
    for finding in findings:
        ecosystem = {"OS Packages": "apk", "Python": "pypi"}.get(finding["target"])
        if not ecosystem or finding["kind"] != "Licenses":
            raise ValueError("Unrecognized license finding")
        key = package_key(ecosystem, finding["PkgName"])
        if key not in packages:
            raise ValueError("License finding missing from SBOM")
        package = inventory[key]
        component = packages[key]
        labels = [entry["license"] for entry in component.get("licenses", []) if "license" in entry]
        # Trivy hyphenates whitespace in non-SPDX CycloneDX license names.
        if finding["Name"].replace(" ", "-") not in {label.get("id") or label.get("name") for label in labels}:
            raise ValueError("License label missing from SBOM")
        declaration = package["declaration"]
        if not declaration.strip():
            raise ValueError("Missing installed license declaration")
        finding.update(
            purl=component["purl"],
            version=package["version"],
            source=package["source"],
            revision=package.get("revision", ""),
            declaration=declaration,
        )
        covered.add(ecosystem)
    if covered != {"apk", "pypi"}:
        raise ValueError("Incomplete license scanner coverage")
    return {"config_id": config_id, "status": "review_required", "findings": findings}


def verify_preview_packages(installed: list[dict]) -> None:
    packages = {p["name"]: p for p in installed if p["ecosystem"] == "apk"}
    headless = packages.get("collabio-libreoffice-headless", {})
    if (
        headless.get("source") != "libreoffice"
        or headless.get("revision") != "689d7588bdeeb05d867cdc7914c08f512f40eab4"
        or headless.get("version") != "25.8.7.3-r0"
        or headless.get("declaration") != "MPL-2.0"
    ):
        raise ValueError("Missing or unexpected headless LibreOffice provenance")
    excluded = {"libreoffice-common", "ttf-liberation", "fdk-aac", "faac", "faad2-libs", "aom-libs", "libmodplug"}
    prefixes = ("libdvd", "gst-", "gstreamer", "gtk+", "gtk4", "qt6-", "libxkbcommon")
    for name in packages:
        if name in excluded or name.startswith(prefixes):
            raise ValueError(f"Unexpected preview package: {name}")


def wheel_summary(wheels: dict, installed: list[dict]) -> dict:
    versions = {p["name"]: p["version"] for p in installed if p["ecosystem"] == "pypi"}
    if "psycopg-binary" in versions or "psycopg-c" in versions:
        raise ValueError("Unexpected native Psycopg distribution")
    if "psycopg" in versions and not any(p["ecosystem"] == "apk" and p["name"] == "libpq" for p in installed):
        raise ValueError("Missing system libpq")
    for name in {"pillow", "cryptography"} & versions.keys():
        if name not in wheels or not any(".dist-info/sboms/" in path for path in wheels[name]["metadata"]):
            raise ValueError(f"Missing native wheel evidence for {name}")
    if "pillow" in wheels:
        from pillow_profile import INSTALLED, fingerprint

        if fingerprint(wheels["pillow"]["binaries"]) != INSTALLED:
            raise ValueError("Unexpected Pillow native installation")
    for name, item in wheels.items():
        if name not in versions or versions[name] != item["version"] or not item["binaries"]:
            raise ValueError("Unexpected native wheel")
        hashes = [*item["binaries"].values(), *item["metadata"].values()]
        if not all(re.fullmatch("[a-f0-9]{64}", sha) for sha in hashes):
            raise ValueError("Invalid wheel digest")
    return {
        "sha256": hashlib.sha256(json.dumps(wheels, sort_keys=True).encode()).hexdigest(),
        "packages": len(wheels),
        "native_files": sum(len(w["binaries"]) for w in wheels.values()),
    }


def distribution_summary(target: str, captured: dict, installed: list[dict]) -> dict:
    """Summarize bounded, private notice bytes. No notice text goes to CI artifacts."""
    if target != captured["target"] or not captured["files"]:
        raise ValueError("Missing or mismatched notice capture")
    files = {path: base64.b64decode(value, validate=True) for path, value in captured["files"].items()}
    if any(not data.strip() for data in files.values()):
        raise ValueError("Empty notice")
    browser = []
    hashes = captured["hashes"]
    if any(p["name"] == "pillow" for p in installed):
        from pillow_profile import change_notice

        notices = [data for path, data in files.items() if path.endswith("/site-packages/PILLOW-CHANGES.txt")]
        if notices != [change_notice().encode()]:
            raise ValueError("Missing or inconsistent Pillow change notice")
    if any(p["name"] == "psycopg" for p in installed):
        loader = hashes.get("psycopg/pq/misc.py", "")
        changes = files.get("/usr/share/doc/collabio-psycopg/CHANGES", b"")
        expected = f"Installed SHA256 {loader}".encode()
        if not re.fullmatch("[a-f0-9]{64}", loader) or expected not in changes.splitlines():
            raise ValueError("Missing or inconsistent Psycopg change notice")
    if target == "runtime":
        lock = json.loads(files["/opt/collabio-office/package-lock.json"])
        lines = set(files["/opt/collabio-office/THIRD_PARTY_NOTICES.txt"].decode().splitlines())
        for path, pkg in sorted(lock["packages"].items()):
            if path and not pkg.get("dev") and not pkg.get("optional"):
                entry = path.split("node_modules/")[-1] + "@" + pkg["version"]
                if f"{entry} ({pkg['license']})" not in lines:
                    raise ValueError(f"Missing editor attribution: {entry}")
                browser.append(entry)
        if not browser or not hashes.get("office.bundle.js"):
            raise ValueError("Missing editor inventory")
    elif target == "preview-renderer":
        changes = files["/usr/share/doc/collabio-libreoffice-headless/CHANGES"]
        if b"libavmediagst.so" not in changes or not any("LiberationSansNarrow" in name for name in hashes):
            raise ValueError("Missing LibreOffice changes or Narrow fonts")
    elif target == "office-image-decoder" and (
        "/usr/share/licenses/pscat/THIRD_PARTY_NOTICES.md" not in files or "pscat" not in hashes
    ):
        raise ValueError("Missing PSCat notices")
    return {
        "hosted": "review_required",
        "on_premises": "not_authorized",
        "inventory_sha256": hashlib.sha256(json.dumps(installed, sort_keys=True).encode()).hexdigest(),
        "notices_sha256": {path: hashlib.sha256(data).hexdigest() for path, data in files.items()},
        "asset_hashes": hashes,
        "editor_packages": browser,
        "missing_wheel_notices": captured["missing_wheel_notices"],
        "native_wheels": wheel_summary(captured["native_wheels"], installed),
        "python_version": captured["python_version"],
        "python_sha256": captured["python_sha256"],
    }


def export_evidence(source: Path, output: Path, target: str) -> None:
    if target not in TARGETS:
        raise ValueError("Invalid image target")
    reports = [f"{target}-security.json", f"{target}-licenses.json"]
    if target == "runtime":
        reports.insert(0, "repository-security.json")
    missing = []
    files = []
    config_id = ""
    sbom = output / f"collabio-{target}.cdx.json"
    document = json.loads(sbom.read_bytes()) if sbom.is_file() else {}
    components = document.get("components", [])
    for suffix in ("image-id", "config-id"):
        image = output / f"{target}.{suffix}"
        if image.is_file() and re.fullmatch(r"sha256:[a-f0-9]{64}", image.read_text().strip()):
            files.append(image)
            if suffix == "config-id":
                config_id = image.read_text().strip()
        else:
            missing.append(image.name)
    for name in reports:
        raw = source / name
        if not raw.is_file():
            missing.append(name)
            continue
        findings = []
        report = json.loads(raw.read_bytes())
        if name != "repository-security.json" and report.get("Metadata", {}).get("ImageID") != config_id:
            missing.append(name)
            continue
        for result in report["Results"]:
            for kind, fields in FIELDS.items():
                for item in result.get(kind, []):
                    metadata = {k: item[k] for k in ("Severity", *fields) if k in item}
                    findings.append({"kind": kind, "target": result["Target"], **metadata})
        summary = {"findings": findings}
        if name == f"{target}-licenses.json":
            inventory = source / f"{target}-inventory.json"
            if not inventory.is_file():
                missing.append(inventory.name)
                continue
            installed = json.loads(inventory.read_bytes())
            summary = license_summary(findings, components, installed, config_id)
            if target == "preview-renderer":
                verify_preview_packages(installed)
            captured = json.loads((source / f"{target}-notices.json").read_bytes())
            summary["distribution"] = distribution_summary(target, captured, installed)
        path = output / name
        path.write_text(json.dumps(summary, sort_keys=True) + "\n", encoding="utf-8")
        files.append(path)

    properties = document.get("metadata", {}).get("component", {}).get("properties", [])
    ids = [p.get("value") for p in properties if p.get("name") == "aquasecurity:trivy:ImageID"]
    if target == "office-image-decoder":
        inventory = Path(__file__).with_name("pscat-runtime.txt").read_text().splitlines()
        expected = {f"pkg:cargo/{entry}" for entry in inventory}
        actual = {c["purl"] for c in components if c.get("purl", "").startswith("pkg:cargo/")}
        excluded = {"ghostscript", "jbig2dec", "py3-pillow", "python3", "libimagequant", "psycopg", "fastapi", "boto3"}
        legacy = any(c.get("name") in excluded for c in components)
        if not expected or actual != expected or legacy:
            missing.append("decoder inventory")
    if document.get("bomFormat") == "CycloneDX" and components and ids == [config_id]:
        files.append(sbom)
    else:
        missing.append(sbom.name)
    with (output / "SHA256SUMS").open("w", encoding="utf-8") as manifest:
        for path in files:
            manifest.write(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n")
    if missing:
        raise ValueError(f"Incomplete scan evidence: {', '.join(missing)}")


if __name__ == "__main__":
    export_evidence(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
