"""Publish only finding identifiers and locations from the CI scanner's private reports."""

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


def export_evidence(source: Path, output: Path, target: str) -> None:
    if target not in TARGETS:
        raise ValueError("Invalid image target")
    reports = [f"{target}-security.json", f"{target}-licenses.json"]
    if target == "runtime":
        reports.insert(0, "repository-security.json")
    missing = []
    files = []
    config_id = ""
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
        path = output / name
        path.write_text(json.dumps({"findings": findings}, sort_keys=True) + "\n", encoding="utf-8")
        files.append(path)

    sbom = output / f"collabio-{target}.cdx.json"
    document = json.loads(sbom.read_bytes()) if sbom.is_file() else {}
    properties = document.get("metadata", {}).get("component", {}).get("properties", [])
    ids = [p.get("value") for p in properties if p.get("name") == "aquasecurity:trivy:ImageID"]
    components = document.get("components", [])
    if target == "office-image-decoder":
        inventory = Path(__file__).with_name("pscat-runtime.txt").read_text().splitlines()
        expected = {f"pkg:cargo/{entry}" for entry in inventory}
        actual = {c["purl"] for c in components if c.get("purl", "").startswith("pkg:cargo/")}
        legacy = any(c.get("name") in {"ghostscript", "jbig2dec"} for c in components)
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
