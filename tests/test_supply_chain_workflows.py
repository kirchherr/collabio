import base64
import json
import re
import runpy
from pathlib import Path
from unittest.mock import patch

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_DIR = REPO_ROOT / ".github" / "workflows"
CI_PATH = WORKFLOW_DIR / "ci.yml"
RELEASE_PATH = WORKFLOW_DIR / "release-provenance.yml"
PROMOTION_PATH = WORKFLOW_DIR / "promote-release.yml"
RUNBOOK_PATH = REPO_ROOT / "docs" / "operations" / "SUPPLY_CHAIN.md"
DOCKERFILE_PATH = REPO_ROOT / "Dockerfile"
COMPOSE_PATH = REPO_ROOT / "docker-compose.yml"
LOCK_SCRIPT_PATH = REPO_ROOT / "docker" / "regenerate-dependency-locks.sh"
DEPENDABOT_PATH = REPO_ROOT / ".github" / "dependabot.yml"
MAIN_BRANCH_RULESET_PATH = REPO_ROOT / ".github" / "rulesets" / "main.json"
VEX_PATH = REPO_ROOT / "security" / "vex" / "collabio.openvex.json"
VEX_REGISTER_PATH = REPO_ROOT / "security" / "vex" / "decision-register.json"
REQUIREMENTS_PATH = REPO_ROOT / "requirements.txt"
DEV_REQUIREMENTS_PATH = REPO_ROOT / "requirements-dev.txt"
PREVIEW_REQUIREMENTS_PATH = REPO_ROOT / "requirements-preview.txt"
RUNTIME_LOCK_PATH = REPO_ROOT / "requirements.lock"
DEV_LOCK_PATH = REPO_ROOT / "requirements-dev.lock"
PREVIEW_LOCK_PATH = REPO_ROOT / "requirements-preview.lock"
APP_PATH = REPO_ROOT / "app"
PREVIEW_RELEASE_GATE_PATH = APP_PATH / "suite" / "platform" / "source_object_preview_renderer_release_gate.py"
IMMUTABLE_ACTION_REF = re.compile(r"^[^\s@]+@[a-f0-9]{40}$")


def action_references(workflow: str) -> list[str]:
    return [line.split("uses:", 1)[1].split("#", 1)[0].strip() for line in workflow.splitlines() if "uses:" in line]


def test_all_github_actions_use_immutable_commit_references() -> None:
    references: list[str] = []
    for workflow_path in sorted(WORKFLOW_DIR.glob("*.yml")):
        references.extend(action_references(workflow_path.read_text(encoding="utf-8")))

    assert references
    assert all(IMMUTABLE_ACTION_REF.fullmatch(reference) for reference in references)


def test_release_build_context_excludes_operator_data_and_evidence() -> None:
    exclusions = set((REPO_ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines())
    assert {"data", ".provider-runtime", "backups/", "tmp/", ".tmp/", "e2e/work/artifacts/"} <= exclusions


def test_runtime_base_image_is_digest_pinned_and_update_managed() -> None:
    dockerfile = DOCKERFILE_PATH.read_text(encoding="utf-8")
    base_stages = [line for line in dockerfile.splitlines() if line.endswith(" AS python-base")]
    office_frontend_stages = [line for line in dockerfile.splitlines() if line.endswith(" AS office-frontend")]
    compose = COMPOSE_PATH.read_text(encoding="utf-8")
    dependabot = DEPENDABOT_PATH.read_text(encoding="utf-8")
    requirements = REQUIREMENTS_PATH.read_text(encoding="utf-8").splitlines()
    dev_requirements = DEV_REQUIREMENTS_PATH.read_text(encoding="utf-8").splitlines()
    preview_requirements = PREVIEW_REQUIREMENTS_PATH.read_text(encoding="utf-8").splitlines()

    assert len(base_stages) == 1
    assert re.fullmatch(r"FROM python:3\.12-alpine@sha256:[a-f0-9]{64} AS python-base", base_stages[0])
    assert len(office_frontend_stages) == 1
    assert re.fullmatch(
        r"FROM mcr\.microsoft\.com/playwright:v1\.63\.0-noble@sha256:[a-f0-9]{64} AS office-frontend",
        office_frontend_stages[0],
    )
    office_tooling = re.search(r"(?ms)^  office-dependency-lock:\n(.*?)(?=^  [a-z][a-z0-9-]*:|\Z)", compose)
    assert office_tooling is not None
    assert f"    image: {office_frontend_stages[0].split()[1]}\n" in office_tooling.group(1)
    assert "ARG LIBUUID_VERSION=2.42.3-r1" in dockerfile
    base = dockerfile.split(" AS python-base\n", 1)[1].split("\nFROM ", 1)[0]
    assert "RUN apk add --no-cache" in base
    assert '"libuuid=${LIBUUID_VERSION}"' in base
    assert 'package-ecosystem: "docker"' in dependabot
    assert 'directory: "/"' in dependabot
    assert 'interval: "weekly"' in dependabot

    assert "USER 10001:10001" in dockerfile
    assert "pip install --upgrade pip" not in dockerfile
    assert "fastapi==0.141.1" in requirements
    assert "httpx==0.28.1" in requirements
    assert "httpx==0.28.1" not in dev_requirements
    assert "httpx2==2.9.1" in dev_requirements
    assert "Pillow==13.0.0" in preview_requirements

    assert dockerfile.count("pip install --require-hashes --requirement") == 4
    profile = dockerfile.split("FROM python-base AS pillow-profile", 1)[1].split("\nFROM ", 1)[0]
    assert "requirements-preview.lock --target /pillow --no-compile" in profile
    assert "--network=none --mount=type=bind,source=tools/pillow_profile.py" in profile
    assert dockerfile.count("COPY --from=pillow-profile /pillow/ /usr/local/lib/python3.12/site-packages/") == 2
    image_stage = dockerfile.split("FROM python-base AS office-image-decoder", 1)[1].split("\nFROM ", 1)[0]
    eps_stage = dockerfile.split(" AS eps-renderer\n", 1)[1].split("\nFROM ", 1)[0]
    assert re.search(r"FROM rust:[^ ]+@sha256:[a-f0-9]{64} AS eps-renderer", dockerfile)
    assert len(re.findall(r"ADD --checksum=sha256:[a-f0-9]{64} https://static.crates.io/", eps_stage)) == 2
    assert "cargo auditable build --release --locked --no-default-features --bin pscat" in eps_stage
    assert "ghostscript" not in image_stage.lower() and "jbig2dec" not in image_stage.lower()
    assert "COPY --from=eps-renderer" in image_stage and "/usr/local/bin/pscat" in image_stage
    assert "/usr/share/licenses/pscat/" in image_stage
    assert "ARG CAIRO_VERSION=1.18.4-r1" in image_stage
    assert '"cairo=${CAIRO_VERSION}"' in image_stage
    assert "py3-cairosvg" not in image_stage
    assert "pip install --require-hashes --requirement requirements-decoder.lock" in image_stage
    assert "USER 10001:10001" in image_stage
    assert "COPY --chmod=0444 app/suite/platform/office_image_codec.py" in image_stage
    assert "RUN chmod 0555 app app/suite app/suite/platform" in image_stage
    assert "RUN chmod 0555 docs docs/modules docs/operations" in dockerfile
    assert "COPY --chmod=0444 docs/kms_adapter_policy.json" in dockerfile
    assert "COPY --chmod=0444 docs/modules/module_implementation_contract.json" in dockerfile
    assert "COPY --chmod=0444 docs/operations/backup_failover_policy.json" in dockerfile
    assert "COPY requirements.lock ." in dockerfile
    assert "COPY requirements-dev.lock ." in dockerfile
    assert "COPY requirements-preview.lock ." in dockerfile
    assert "pip install --requirement requirements.txt" not in dockerfile
    assert compose.count("ghcr.io/astral-sh/uv:0.12.2-python3.12-alpine@sha256:") == 3
    assert compose.count('profiles: ["tooling"]') == 4
    assert compose.count('entrypoint: ["/usr/local/bin/uv"]') == 3
    assert re.search(r'UV_EXCLUDE_NEWER: "\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z"', compose)
    assert compose.count("environment: *python-lock-environment") == 2
    assert compose.count('"sh docker/regenerate-dependency-locks.sh"') == 4
    assert "dependency-lock-decoder:\n    <<: *preview-lock" in compose
    assert "cat /tmp/requirements" not in compose
    assert "./requirements.lock:/workspace/requirements.lock" not in compose
    assert "./requirements-dev.lock:/workspace/requirements-dev.lock" not in compose
    assert "./requirements-preview.lock:/workspace/requirements-preview.lock" not in compose

    preview_release_gate = PREVIEW_RELEASE_GATE_PATH.read_text(encoding="utf-8")
    assert "source_object_preview_renderer_smoke import" not in preview_release_gate
    assert "source_object_preview_renderer_smoke_contract import" in preview_release_gate


def assert_hash_locked(lock_path: Path, minimum_packages: int) -> None:
    lines = lock_path.read_text(encoding="utf-8").splitlines()
    package_indexes = [
        index for index, line in enumerate(lines) if line and not line.startswith((" ", "#", "-")) and "==" in line
    ]

    assert len(package_indexes) >= minimum_packages
    for position, start in enumerate(package_indexes):
        end = package_indexes[position + 1] if position + 1 < len(package_indexes) else len(lines)
        assert re.match(r"^[A-Za-z0-9_.-]+==[^\s;]+", lines[start])
        assert any("--hash=sha256:" in line for line in lines[start:end])


def test_runtime_and_development_dependency_graphs_are_transitively_hash_locked() -> None:
    assert_hash_locked(RUNTIME_LOCK_PATH, minimum_packages=30)
    assert_hash_locked(DEV_LOCK_PATH, minimum_packages=45)
    assert_hash_locked(PREVIEW_LOCK_PATH, minimum_packages=1)

    decoder = REPO_ROOT / "requirements-decoder.lock"
    assert_hash_locked(decoder, minimum_packages=9)
    assert "cairosvg==2.9.1" in decoder.read_text()
    assert "pillow==13.0.0" in decoder.read_text()

    runtime_lock = RUNTIME_LOCK_PATH.read_text(encoding="utf-8")
    dev_lock = DEV_LOCK_PATH.read_text(encoding="utf-8")
    preview_lock = PREVIEW_LOCK_PATH.read_text(encoding="utf-8")
    assert "sh docker/regenerate-dependency-locks.sh" in runtime_lock
    assert "sh docker/regenerate-dependency-locks.sh" in dev_lock
    assert "sh docker/regenerate-dependency-locks.sh" in preview_lock
    assert "fastapi==0.141.1" in runtime_lock
    for path in (REQUIREMENTS_PATH, RUNTIME_LOCK_PATH, DEV_LOCK_PATH):
        assert re.search(r"^cryptography==51\.0\.1(?: |$)", path.read_text(encoding="utf-8"), re.MULTILINE)
    assert "pytest==9.0.3" in dev_lock
    assert "pillow==13.0.0" in preview_lock


def test_dependency_lock_regeneration_is_atomic_and_host_portable() -> None:
    script = LOCK_SCRIPT_PATH.read_text(encoding="utf-8")

    assert script.count("docker compose -p") == 4
    assert script.count("--profile tooling run -T --rm dependency-lock-") == 4
    assert script.count("mktemp") == 4
    assert script.count("test -s") == 4
    assert script.count("mv -f --") == 4
    assert "compose_project=${COMPOSE_PROJECT_NAME:-collabio}" in script
    assert '> "$runtime_tmp"' in script
    assert '> "$dev_tmp"' in script
    assert '> "$preview_tmp"' in script
    assert '> "$decoder_tmp"' in script


def test_ci_supply_chain_gate_scans_runtime_and_publishes_sbom() -> None:
    workflow = CI_PATH.read_text(encoding="utf-8")

    assert "supply-chain:" in workflow
    assert "Verify dependency locks are current" in workflow
    assert "sh docker/regenerate-dependency-locks.sh" in workflow
    lockfiles = "requirements.lock requirements-dev.lock requirements-preview.lock requirements-decoder.lock"
    assert f"git diff --exit-code -- {lockfiles}" in workflow
    assert "needs: quality" in workflow
    assert 'docker build --provenance=false --target "${TARGET}"' in workflow
    assert "target: [runtime, preview-renderer, office-image-decoder]" in workflow
    assert "fail-fast: false" in workflow
    assert "needs: [quality, image-checks]" in workflow
    assert 'test "${{ needs.image-checks.result }}" = success' in workflow
    assert 'docker save --output "${RUNNER_TEMP}/candidate.tar" "$id"' in workflow
    assert workflow.count("input: ${{ runner.temp }}/candidate.tar") == 4
    assert "--engine-self-test" in workflow
    assert "tools/decoder_image_smoke.py" in workflow
    assert "artifacts/*.image-id" in workflow
    assert "python -W error - < tools/runtime_image_smoke.py" in workflow
    assert "scanners: vuln,secret,misconfig" in workflow
    assert "scanners: license" in workflow
    assert "severity: HIGH,CRITICAL" in workflow
    assert "severity: CRITICAL" in workflow
    assert "ignore-unfixed: true" not in workflow
    assert workflow.count("trivyignores: .trivyignore.yaml") == 1
    assert "format: cyclonedx" in workflow
    assert "artifacts/collabio-${{ matrix.target }}.cdx.json" in workflow
    assert "retention-days: 30" in workflow
    assert "TRIVY_VEX:" not in workflow
    assert workflow.count("TRIVY_SHOW_SUPPRESSED:") == 2
    assert workflow.count("skip-files:") == 4
    assert workflow.count("version: v0.73.0") == 5
    assert workflow.count("!cancelled() && steps.evidence.outcome == 'success'") == 5
    assert "continue-on-error" not in workflow
    assert workflow.count("output: ${{ runner.temp }}") == 3
    assert "tools/scan_evidence.py" in workflow
    assert 'bash tools/image_evidence.sh "$TARGET" "$IMAGE_ID" "$RUNNER_TEMP/candidate.tar"' in workflow
    helper = (REPO_ROOT / "tools/image_evidence.sh").read_text()
    assert 'tar -xOf "$archive" "$config" | sha256sum' in helper
    assert "docker run --network none --read-only --cap-drop ALL" in helper
    assert '--entrypoint python "$image" -I -B -' in helper


def test_default_branch_ruleset_requires_pr_and_both_github_actions_checks() -> None:
    ruleset = json.loads(MAIN_BRANCH_RULESET_PATH.read_text(encoding="utf-8"))
    rules = {rule["type"]: rule for rule in ruleset["rules"]}

    assert ruleset["target"] == "branch"
    assert ruleset["enforcement"] == "active"
    assert ruleset["bypass_actors"] == []
    assert ruleset["conditions"] == {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}}
    assert {"deletion", "non_fast_forward", "required_linear_history"} <= rules.keys()

    pull_request = rules["pull_request"]["parameters"]
    assert pull_request["allowed_merge_methods"] == ["squash", "rebase"]
    assert pull_request["required_approving_review_count"] == 0
    assert pull_request["required_review_thread_resolution"] is True
    assert pull_request["require_last_push_approval"] is False

    status_checks = rules["required_status_checks"]["parameters"]
    assert status_checks["strict_required_status_checks_policy"] is True
    assert status_checks["required_status_checks"] == [
        {"context": "quality", "integration_id": 15368},
        {"context": "supply-chain", "integration_id": 15368},
    ]


def test_release_tags_require_quality_scans_sboms_and_attestations_for_both_images() -> None:
    workflow = RELEASE_PATH.read_text(encoding="utf-8")

    assert 'tags:\n      - "v*"' in workflow
    assert "id-token: write" in workflow
    assert "attestations: write" in workflow
    assert "artifact-metadata: write" in workflow
    assert "packages: write" in workflow
    assert "Verify dependency locks are current" in workflow
    assert "docker compose run --rm quality" in workflow
    assert "docker build --provenance=false --target runtime" in workflow
    assert workflow.count("python3 tools/publish_release_image.py") == 2
    assert "artifacts/image-digest.txt" in workflow
    assert "RepoDigests" not in workflow
    gate = workflow.split("Gate repository dependencies", 1)[1].split("Verify dependency locks", 1)[0]
    assert "scan-type: fs" in gate and "exit-code: 1" in gate
    assert "severity: HIGH,CRITICAL" in gate and "trivyignores: .trivyignore.yaml" in gate
    assert "continue-on-error" not in workflow
    assert "Smoke-test non-root runtime" in workflow
    assert "python -W error - < tools/runtime_image_smoke.py" in workflow
    assert "docker save --output" in workflow
    assert "format: cyclonedx" in workflow
    assert "docker build --provenance=false --target preview-renderer" in workflow
    assert "Smoke-test isolated preview renderer" in workflow
    assert "artifacts/preview-image-digest.txt" in workflow
    assert "collabio-preview-renderer.cdx.json" in workflow
    assert "steps.preview-publish.outputs.digest" in workflow
    assert workflow.count("actions/attest@") == 4
    assert "sbom-path: artifacts/collabio-runtime.cdx.json" in workflow
    assert "sbom-path: artifacts/collabio-preview-renderer.cdx.json" in workflow
    assert workflow.count("subject-name:") == 4
    assert workflow.count("subject-digest:") == 4
    assert workflow.count("push-to-registry: true") == 4
    assert "subject-path:" not in workflow
    assert "sha256sum" in workflow
    assert "retention-days: 90" in workflow
    assert "TRIVY_VEX:" not in workflow
    assert workflow.count("TRIVY_SHOW_SUPPRESSED:") == 3
    assert workflow.count("skip-files:") == 8
    assert workflow.count("version: v0.73.0") == 9
    assert workflow.count("severity: UNKNOWN,HIGH,CRITICAL") == 2
    assert workflow.count("severity: CRITICAL") == 2
    assert "image-ref:" not in workflow
    assert workflow.count("input: ${{ env.RELEASE_ARCHIVE }}") == 4
    assert workflow.count("input: ${{ env.PREVIEW_RELEASE_ARCHIVE }}") == 4
    assert workflow.index("tools/scan_evidence.py") < workflow.index("docker login")
    assert 'publish_release_image.py "${RUNTIME_ID}"' in workflow
    assert 'publish_release_image.py "${PREVIEW_ID}"' in workflow
    assert "*.json *.image-id *.config-id" in workflow


def test_release_subject_requires_matching_push_receipts_and_tested_image() -> None:
    publish = runpy.run_path(str(REPO_ROOT / "tools/publish_release_image.py"))["publish"]
    config = "sha256:" + "a" * 64
    digest = "sha256:" + "b" * 64
    receipt = f"sha-123: digest: {digest} size: 345"
    subject = f"ghcr.io/test/image@{digest}"
    args = ("tested:v1", "ghcr.io/test/image", "v1.0.0", "123")
    with patch("subprocess.check_output", side_effect=[config, "", receipt, "", config, "", receipt]) as calls:
        assert publish(*args) == subject
        assert calls.call_args_list[3].args[0] == ["docker", "pull", subject]
    for results in (
        [config, "", "missing"],
        [config, "", receipt + "\n" + receipt],
        [config, "", receipt, "", digest],
        [config, "", receipt, "", config, "", f"digest: {config}"],
    ):
        with patch("subprocess.check_output", side_effect=results), pytest.raises(ValueError):
            publish(*args)


def write_scan_fixture(source: Path, output: Path, target: str) -> None:
    config = "sha256:" + "f" * 64
    (output / f"{target}.config-id").write_text(config)
    report: dict = {"Metadata": {"ImageID": config}, "Results": []}
    (source / f"{target}-security.json").write_text(json.dumps(report))
    properties = [{"name": "aquasecurity:trivy:ImageID", "value": config}]
    components: list[dict] = []
    inventory = []
    for kind, group, name, label, level in (
        ("apk", "OS Packages", "example", "GPL-2.0-only", "HIGH"),
        ("pypi", "Python", "test_pkg", "Python Software Foundation License", "UNKNOWN"),
    ):
        entry = {"PkgName": name, "Name": label, "Severity": level, "Text": "private"}
        report["Results"].append({"Target": group, "Licenses": [entry]})
        components.append(
            {
                "name": name,
                "version": "1.0",
                "purl": f"pkg:{kind}/{name}@1.0",
                "licenses": [{"license": {"name": label.replace(" ", "-")}}],
            }
        )
        inventory.append(
            {
                "ecosystem": kind,
                "name": name.replace("_", "-"),
                "version": "1.0",
                "source": "upstream",
                "declaration": label,
            }
        )
    if target == "preview-renderer":
        name = "collabio-libreoffice-headless"
        version = "25.8.7.3-r0"
        components.append({"name": name, "version": version, "purl": f"pkg:apk/alpine/{name}@{version}"})
        inventory.append(
            {
                "ecosystem": "apk",
                "name": name,
                "version": version,
                "source": "libreoffice",
                "revision": "689d7588bdeeb05d867cdc7914c08f512f40eab4",
                "declaration": "MPL-2.0",
            }
        )
    (source / f"{target}-licenses.json").write_text(json.dumps(report))
    (source / f"{target}-inventory.json").write_text(json.dumps(inventory))
    files = {
        "/opt/collabio-office/package-lock.json": '{"packages":{"node_modules/pkg":{"version":"1","license":"MIT"}}}',
        "/opt/collabio-office/THIRD_PARTY_NOTICES.txt": "pkg@1 (MIT)\nprivate notice",
        "/usr/share/doc/collabio-libreoffice-headless/CHANGES": "removed libavmediagst.so",
        "/usr/share/licenses/pscat/THIRD_PARTY_NOTICES.md": "private notice",
    }
    capture = {
        "target": target,
        "files": {name: base64.b64encode(text.encode()).decode() for name, text in files.items()},
        "hashes": {name: "f" * 64 for name in ("pscat", "office.bundle.js", "LiberationSansNarrow.ttf")},
        "python_version": "3.12.16",
        "python_sha256": "1" * 64,
        "missing_wheel_notices": [],
        "native_wheels": {},
    }
    (source / f"{target}-notices.json").write_text(json.dumps(capture))
    if target == "office-image-decoder":
        crates = (REPO_ROOT / "tools/pscat-runtime.txt").read_text().splitlines()
        assert "pscat@0.8.0" in crates and "tiny-skia@0.12.0" in crates
        components.extend({"purl": f"pkg:cargo/{entry}"} for entry in crates)
    sbom = {"bomFormat": "CycloneDX", "components": components, "metadata": {"component": {"properties": properties}}}
    (output / f"collabio-{target}.cdx.json").write_text(json.dumps(sbom))


@pytest.mark.parametrize(
    "change",
    ["libreoffice-common", "gst-plugins-bad", "libdvdcss", "fdk-aac", "faac", "qt6-qtmultimedia", "revision"],
)
def test_preview_rejects_restored_media_and_changed_origin(tmp_path: Path, change: str) -> None:
    target = "preview-renderer"
    output = tmp_path / "out"
    output.mkdir()
    write_scan_fixture(tmp_path, output, target)
    (output / f"{target}.image-id").write_text("sha256:" + "1" * 64)
    path = tmp_path / f"{target}-inventory.json"
    inventory = json.loads(path.read_bytes())
    if change == "revision":
        inventory[-1]["revision"] = "unverified"
    else:
        inventory.append({"ecosystem": "apk", "name": change, "version": "1"})
        sbom_path = output / f"collabio-{target}.cdx.json"
        sbom = json.loads(sbom_path.read_bytes())
        sbom["components"].append({"name": change, "version": "1", "purl": f"pkg:apk/alpine/{change}@1"})
        sbom_path.write_text(json.dumps(sbom))
    path.write_text(json.dumps(inventory))
    export = runpy.run_path(str(REPO_ROOT / "tools/scan_evidence.py"))["export_evidence"]
    with pytest.raises(ValueError, match=r"headless LibreOffice|Unexpected preview package"):
        export(tmp_path, output, target)


def test_license_evidence_preserves_installed_expression_and_source(tmp_path: Path) -> None:
    parse = runpy.run_path(str(REPO_ROOT / "tools/image_license_inventory.py"))["apk_packages"]
    apk = parse("P:example\nV:1.0\nL:GPL-2.0-only OR MIT\no:upstream\nc:abc\nF:ignored\n")
    target = "preview-renderer"
    output = tmp_path / "out"
    output.mkdir()
    write_scan_fixture(tmp_path, output, target)
    path = tmp_path / f"{target}-inventory.json"
    path.write_text(json.dumps(apk + json.loads(path.read_bytes())[1:]))
    (output / f"{target}.image-id").write_text("sha256:" + "1" * 64)
    export = runpy.run_path(str(REPO_ROOT / "tools/scan_evidence.py"))["export_evidence"]
    export(tmp_path, output, target)
    payload = (output / f"{target}-licenses.json").read_text()
    assert "private" not in payload and "ignored" not in payload
    result = json.loads(payload)
    assert result["status"] == "review_required" and result["config_id"] == "sha256:" + "f" * 64
    os_item, wheel = result["findings"]
    assert os_item["Name"] == "GPL-2.0-only" and os_item["declaration"] == "GPL-2.0-only OR MIT"
    assert os_item["source"] == "upstream" and os_item["revision"] == "abc"
    assert wheel["Severity"] == "UNKNOWN" and wheel["purl"] == "pkg:pypi/test_pkg@1.0"
    assert wheel["Name"] == "Python Software Foundation License"


@pytest.mark.parametrize("change", ["missing", "duplicate", "version", "label", "partial", "declaration", "unknown"])
def test_license_evidence_rejects_unbound_findings(tmp_path: Path, change: str) -> None:
    target = "preview-renderer"
    output = tmp_path / "out"
    output.mkdir()
    write_scan_fixture(tmp_path, output, target)
    (output / f"{target}.image-id").write_text("sha256:" + "1" * 64)
    path = tmp_path / f"{target}-inventory.json"
    inventory = json.loads(path.read_bytes())
    report = tmp_path / f"{target}-licenses.json"
    data = json.loads(report.read_bytes())
    if change == "missing":
        inventory.pop()
    elif change == "duplicate":
        inventory.append(inventory[0])
    elif change == "version":
        inventory[0]["version"] = "2"
    elif change == "partial":
        data["Results"].pop()
    elif change == "label":
        data["Results"][0]["Licenses"][0]["Name"] = "unmatched"
    elif change == "declaration":
        inventory[0]["declaration"] = ""
    else:
        data["Results"][0]["Licenses"][0]["PkgName"] = "unmatched"
    path.write_text(json.dumps(inventory))
    report.write_text(json.dumps(data))
    export = runpy.run_path(str(REPO_ROOT / "tools/scan_evidence.py"))["export_evidence"]
    with pytest.raises(ValueError):
        export(tmp_path, output, target)


@pytest.mark.parametrize("change", ["missing", "extra", "ghostscript", "jbig2dec", "libimagequant", "py3-pillow"])
def test_decoder_requires_exact_rust_inventory(tmp_path: Path, change: str) -> None:
    target = "office-image-decoder"
    export = runpy.run_path(str(REPO_ROOT / "tools/scan_evidence.py"))["export_evidence"]
    output = tmp_path / "out"
    output.mkdir()
    write_scan_fixture(tmp_path, output, target)
    (output / f"{target}.image-id").write_text("sha256:" + "1" * 64)
    path = output / f"collabio-{target}.cdx.json"
    sbom = json.loads(path.read_bytes())
    if change == "missing":
        sbom["components"].pop()
    elif change == "extra":
        sbom["components"].append({"purl": "pkg:cargo/extra@1.2.3"})
    else:
        sbom["components"].append({"name": change})
    path.write_text(json.dumps(sbom))
    with pytest.raises(ValueError, match="decoder inventory"):
        export(tmp_path, output, target)


def test_scan_evidence_keeps_identifiers_and_hashes_without_raw_context(tmp_path: Path) -> None:
    export = runpy.run_path(str(REPO_ROOT / "tools/scan_evidence.py"))["export_evidence"]
    output = tmp_path / "out"
    output.mkdir()
    report = {"Results": [{"Target": "source", "Secrets": [{"RuleID": "key", "Match": "private", "Code": "private"}]}]}
    (tmp_path / "repository-security.json").write_text(json.dumps(report))
    with pytest.raises(ValueError, match="Incomplete scan evidence"):
        export(tmp_path, output, "runtime")
    summary = (output / "repository-security.json").read_text()
    assert "private" not in summary and '"RuleID": "key"' in summary
    write_scan_fixture(tmp_path, output, "runtime")
    (output / "runtime.image-id").write_text("sha256:" + "1" * 64)
    export(tmp_path, output, "runtime")
    assert len((output / "SHA256SUMS").read_text().splitlines()) == 6


@pytest.mark.parametrize("target", ["preview-renderer", "office-image-decoder"])
def test_image_evidence_requires_own_reports_and_digest(tmp_path: Path, target: str) -> None:
    export = runpy.run_path(str(REPO_ROOT / "tools/scan_evidence.py"))["export_evidence"]
    output = tmp_path / "out"
    output.mkdir()
    write_scan_fixture(tmp_path, output, target)
    (output / f"{target}.image-id").write_text("latest")
    with pytest.raises(ValueError, match="image-id"):
        export(tmp_path, output, target)
    (output / f"{target}.image-id").write_text("sha256:" + "a" * 64)
    export(tmp_path, output, target)
    assert len((output / "SHA256SUMS").read_text().splitlines()) == 5
    (output / f"{target}.config-id").write_text("sha256:" + "0" * 64)
    with pytest.raises(ValueError, match=r"security\.json"):
        export(tmp_path, output, target)


def test_promotion_rechecks_live_protection_and_rejects_weakened_policies() -> None:
    check = runpy.run_path(str(REPO_ROOT / "tools/promotion_environment.py"))["check"]
    rule = {
        "id": 9,
        "type": "required_reviewers",
        "prevent_self_review": True,
        "reviewers": [{"type": "Team", "reviewer": {"id": 42}}],
    }
    environment = {
        "id": 1,
        "name": "production",
        "protection_rules": [rule],
        "deployment_branch_policy": {"protected_branches": False, "custom_branch_policies": True},
    }
    main = {"id": 7, "name": "main", "type": "branch"}
    policies = {"total_count": 1, "branch_policies": [main]}

    def run(env: dict, branches: dict) -> str:
        with patch("subprocess.check_output", side_effect=[json.dumps(env), json.dumps(branches)]) as calls:
            result = str(check("production"))
            assert calls.call_args_list[0].args[0] == ["gh", "api", "repos/{owner}/{repo}/environments/production"]
            return result

    value = run(environment, policies)
    assert re.fullmatch("[a-f0-9]{64}", value)
    assert value != run({**environment, "id": 2}, policies)
    assert value != run({**environment, "protection_rules": [{**rule, "id": 10}]}, policies)
    changes: tuple[dict[str, object], ...] = (
        {"name": "staging"},
        {"can_admins_bypass": True},
        {"deployment_branch_policy": None},
        {"protection_rules": []},
        {"protection_rules": [{**rule, "reviewers": []}]},
        {"protection_rules": [{**rule, "prevent_self_review": False}]},
    )
    for changed in changes:
        with pytest.raises(ValueError):
            run({**environment, **changed}, policies)
    for extra in (
        {"total_count": 2},
        {"branch_policies": [{**main, "type": "tag"}]},
        {"branch_policies": [{**main, "name": "*"}]},
    ):
        with pytest.raises(ValueError):
            run(environment, {**policies, **extra})
    with patch("subprocess.check_output", side_effect=TimeoutError), pytest.raises(TimeoutError):
        check("production")
    with pytest.raises(ValueError):
        check("other")


def test_promotion_is_digest_bound_attested_and_environment_protected() -> None:
    workflow = PROMOTION_PATH.read_text(encoding="utf-8")

    assert "workflow_dispatch:" in workflow
    assert "needs: protection" in workflow
    assert workflow.count("python3 tools/promotion_environment.py") == 2
    assert workflow.index("tools/promotion_environment.py") < workflow.index("environment:\n      name:")
    assert workflow.index('"$actual" == "$EXPECTED"') < workflow.index("docker login")
    assert "environment_protection_sha256" in workflow
    assert "RepoDigests" not in workflow
    assert ".image_name == $image" in workflow
    assert '[[ "$staged" == "${IMAGE_DIGEST}" ]]' in workflow
    assert '[[ "$digest" == "${IMAGE_DIGEST}" ]]' in workflow
    assert "environment:\n      name: ${{ inputs.target_environment }}" in workflow
    assert '[[ "${GITHUB_REF}" == "refs/heads/main" ]]' in workflow
    assert '[[ "${PROMOTION_POLICY_CONFIGURED}" == "true" ]]' in workflow
    assert '[[ "${IMAGE_DIGEST}" =~ ^sha256:[0-9a-f]{64}$ ]]' in workflow
    assert "Require release tag to resolve to requested digest" in workflow
    assert workflow.count("gh attestation verify") == 3
    assert 'predicate-type "https://cyclonedx.org/bom"' in workflow
    assert "--signer-workflow" in workflow
    assert "--source-ref" in workflow
    assert "--deny-self-hosted-runners" in workflow
    assert "Require prior staging admission for production" in workflow
    assert '.target_environment == "staging"' in workflow
    assert 'decision: "admitted"' in workflow
    assert "approval_evidence_system" in workflow
    assert "content_included: false" in workflow
    assert "secrets_included: false" in workflow
    assert "Attest promotion admission" in workflow
    assert "push-to-registry: true" in workflow
    assert 'docker tag "${IMAGE_NAME}@${IMAGE_DIGEST}"' in workflow
    assert "retention-days: 90" in workflow


def test_supply_chain_runbook_defines_failure_and_exception_culture() -> None:
    runbook = RUNBOOK_PATH.read_text(encoding="utf-8")

    assert "No scan may silently continue" in runbook
    assert "CycloneDX" in runbook
    assert "requirements.lock" in runbook
    assert "protected GitHub Environments" in runbook
    assert "OCI digest" in runbook
    assert "immutable commit SHA" in runbook
    assert "owner, reason, exact scope, expiry date" in runbook
    assert "gh attestation verify" in runbook


def test_retired_openvex_decision_remains_scoped_to_cryptography_49() -> None:
    vex = json.loads(VEX_PATH.read_text(encoding="utf-8"))
    register = json.loads(VEX_REGISTER_PATH.read_text(encoding="utf-8"))
    statement = vex["statements"][0]
    decision = register["decisions"][0]

    assert vex["@context"] == "https://openvex.dev/ns/v0.2.0"
    assert statement["vulnerability"]["name"] == "CVE-2026-69247"
    assert statement["products"] == [{"@id": "pkg:pypi/cryptography@49.0.0"}]
    assert statement["status"] == "not_affected"
    assert statement["justification"] == "vulnerable_code_not_in_execute_path"

    assert decision["vulnerability_id"] == statement["vulnerability"]["name"]
    assert decision["product"] == statement["products"][0]["@id"]
    assert decision["owner"]
    assert decision["reviewer"]
    assert decision["upstream_reference"].startswith("https://github.com/pyca/cryptography/")
    assert decision["expires_at"] == "2026-12-06"

    application_source = "\n".join(path.read_text(encoding="utf-8") for path in sorted(APP_PATH.rglob("*.py"))).lower()
    assert "pkcs7" not in application_source
