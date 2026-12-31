"""Read exact-version provider controls for one tenant's registered historical records."""

import argparse
import json
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from hashlib import sha256

import psycopg

from suite.ai_control_plane.models import DataClass
from suite.storage.adapter_policy import ObjectLockMode
from suite.storage.persistent_source_object_runtime import build_persistent_source_object_repository
from suite.storage.s3_compatible_content_store import (
    S3CompatibleSourceObjectContentStore,
    build_s3_restore_binding_metadata,
)
from suite.storage.source_object_storage import SourceObjectStorageError
from suite.storage.source_objects import LegalHoldState, SourceLifecycleState
from suite.storage.storage_manifest import StorageObjectManifest, build_storage_object_manifest_hash


def _protection_issue(store: S3CompatibleSourceObjectContentStore, manifest: StorageObjectManifest) -> str | None:
    if manifest.object_lock_mode == ObjectLockMode.NONE or manifest.object_lock_legal_hold != (
        manifest.legal_hold_state == LegalHoldState.ACTIVE
    ):
        return "manifest_protection_inconsistent"
    try:
        version = store.version_for_manifest(manifest)
        controls = store.client.object_version_controls(
            bucket_id=manifest.bucket_id, object_key=manifest.object_key, object_version_id=version
        )
    except (KeyError, SourceObjectStorageError):
        return "provider_version_unavailable"
    binding = build_s3_restore_binding_metadata(manifest)
    if not store.restore_reference_resolution_enabled:
        del binding["storage_manifest_hash"]
    if (controls.bucket_id, controls.object_key, controls.object_version_id) != (
        manifest.bucket_id,
        manifest.object_key,
        version,
    ) or any(controls.metadata.get(k) != v for k, v in binding.items()):
        return "provider_binding_mismatch"
    if not controls.covers_lock(manifest.object_lock_mode, manifest.object_lock_retain_until_utc):
        return "provider_lock_or_deadline_mismatch"
    if controls.legal_hold_enabled != manifest.object_lock_legal_hold:
        return "provider_legal_hold_mismatch"
    return None


def inspect_versions(
    tenant: str,
    manifests: Iterable[StorageObjectManifest],
    store: S3CompatibleSourceObjectContentStore,
    finding: Callable[[dict[str, str]], None],
) -> dict[str, object]:
    checked_at = datetime.now(UTC).isoformat()
    total = protected = verified = failed = 0
    digest = sha256()
    for manifest in manifests:
        if manifest.tenant_id != tenant:
            raise ValueError("Manifest outside tenant scope")
        total += 1
        ref = build_storage_object_manifest_hash(manifest)
        digest.update(ref.encode("ascii"))
        issue = None
        if ref != manifest.manifest_hash:
            issue = "manifest_hash_mismatch"
        elif (
            manifest.worm_required
            or manifest.object_lock_mode != ObjectLockMode.NONE
            or manifest.legal_hold_state == LegalHoldState.ACTIVE
            or manifest.lifecycle_state in {SourceLifecycleState.BUSINESS_RECORD, SourceLifecycleState.WORM_EVIDENCE}
            or manifest.classification in {DataClass.GOBD, DataClass.LEGAL_HOLD}
        ):
            protected += 1
            issue = _protection_issue(store, manifest)
            if issue is None:
                verified += 1
        if issue:
            failed += 1
            finding({"type": "finding", "manifest_digest": ref, "reason": issue})
    return {
        "type": "record_protection_inventory.v1",
        "started_at": checked_at,
        "tenant_sha256": sha256(tenant.encode()).hexdigest(),
        "manifest_set_sha256": digest.hexdigest(),
        "manifests": total,
        "protected": protected,
        "verified": verified,
        "findings": failed,
        "status": "review_required" if failed else "verified" if verified else "no_protected_versions",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tenant", required=True)
    args = parser.parse_args()
    try:
        repo = build_persistent_source_object_repository()
        if not isinstance(repo.content_store, S3CompatibleSourceObjectContentStore):
            raise ValueError("S3-compatible repository required")
        result = inspect_versions(
            args.tenant,
            repo.iter_storage_manifests(tenant_id=args.tenant),
            repo.content_store,
            lambda row: print(json.dumps(row)),
        )
    except (ValueError, KeyError, OSError, psycopg.Error):
        print(json.dumps({"type": "record_protection_inventory.v1", "status": "incomplete"}))
        return 1
    print(json.dumps(result))
    return 0 if result["status"] == "verified" else 2


if __name__ == "__main__":
    raise SystemExit(main())
