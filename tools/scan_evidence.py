"""Publish only finding identifiers and locations from the CI scanner's private reports."""

import hashlib
import json
import sys
from pathlib import Path

REPORTS = ("repository-security.json", "runtime-security.json", "runtime-licenses.json")
FIELDS = {
    "Vulnerabilities": ("VulnerabilityID", "PkgName", "InstalledVersion", "FixedVersion"),
    "Misconfigurations": ("ID", "AVDID"),
    "Secrets": ("RuleID", "StartLine", "EndLine"),
    "Licenses": ("Name", "PkgName", "Category"),
}


def export_evidence(source: Path, output: Path) -> None:
    missing = []
    files = []
    for name in REPORTS:
        raw = source / name
        if not raw.is_file():
            missing.append(name)
            continue
        findings = []
        report = json.loads(raw.read_bytes())
        for result in report["Results"]:
            for kind, fields in FIELDS.items():
                for item in result.get(kind, []):
                    metadata = {k: item[k] for k in ("Severity", *fields) if k in item}
                    findings.append({"kind": kind, "target": result["Target"], **metadata})
        path = output / name
        path.write_text(json.dumps({"findings": findings}, sort_keys=True) + "\n", encoding="utf-8")
        files.append(path)

    sbom = output / "collabio-runtime.cdx.json"
    if sbom.is_file() and json.loads(sbom.read_bytes()).get("bomFormat") == "CycloneDX":
        files.append(sbom)
    else:
        missing.append(sbom.name)
    with (output / "SHA256SUMS").open("w", encoding="utf-8") as manifest:
        for path in files:
            manifest.write(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n")
    if missing:
        raise ValueError(f"Incomplete scan evidence: {', '.join(missing)}")


if __name__ == "__main__":
    export_evidence(Path(sys.argv[1]), Path(sys.argv[2]))
