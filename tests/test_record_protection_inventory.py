import json

import pytest

from suite.operations.record_protection_inventory import inspect_versions
from suite.storage.adapter_policy import ObjectLockMode, load_storage_adapter_policy
from suite.storage.s3_compatible_content_store import S3CompatibleSourceObjectContentStore
from suite.storage.source_objects import LegalHoldState, SourceLifecycleState
from suite.storage.storage_manifest import build_storage_object_manifest_hash
from test_s3_compatible_content_store import (
    STORAGE_POLICY_PATH,
    FakeS3CompatibleClient,
    s3_capabilities,
    source_record_for_s3_content_store,
    storage_manifest_for_s3_content,
)


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({}, None),
        ({"object_version_id": "wrong"}, "provider_binding_mismatch"),
        ({"metadata": {}}, "provider_binding_mismatch"),
        ({"object_lock_retain_until_utc": "2033-06-12T11:59:59Z"}, "provider_lock_or_deadline_mismatch"),
        ({"object_lock_mode": ObjectLockMode.NONE}, "provider_lock_or_deadline_mismatch"),
        ({"legal_hold_enabled": False}, "provider_legal_hold_mismatch"),
    ],
)
def test_inventory_checks_exact_original_without_content(
    monkeypatch: pytest.MonkeyPatch,
    change: dict[str, object],
    reason: str | None,
) -> None:
    client = FakeS3CompatibleClient(s3_capabilities())
    store = S3CompatibleSourceObjectContentStore(
        client=client, storage_policy=load_storage_adapter_policy(STORAGE_POLICY_PATH)
    )
    record = source_record_for_s3_content_store(
        tenant_id="synthetic",
        object_id="private-id",
        text="private body",
        lifecycle_state=SourceLifecycleState.BUSINESS_RECORD,
        legal_hold_state=LegalHoldState.ACTIVE,
    )
    stored = store.put(record=record, bucket_id="business-records", object_key="private-key")
    manifest = storage_manifest_for_s3_content(
        record=record, content=stored, object_lock_mode=ObjectLockMode.COMPLIANCE, object_lock_legal_hold=True
    )
    manifest = manifest.model_copy(update={"manifest_hash": build_storage_object_manifest_hash(manifest)})
    original = client.object_version_controls
    monkeypatch.setattr(client, "object_version_controls", lambda **kw: original(**kw).model_copy(update=change))

    def forbidden(*args: object, **kwargs: object) -> None:
        pytest.fail("inventory attempted content access or mutation")

    monkeypatch.setattr(client, "get_object", forbidden)
    monkeypatch.setattr(client, "put_object", forbidden)
    findings: list[dict[str, str]] = []
    summary = inspect_versions("synthetic", [manifest], store, findings.append)
    assert findings == (
        [{"type": "finding", "manifest_digest": manifest.manifest_hash, "reason": reason}] if reason else []
    )
    assert summary["status"] == ("review_required" if reason else "verified")
    assert all(
        value not in json.dumps([summary, findings])
        for value in ("private-id", "private-key", "private body", "synthetic")
    )
    assert inspect_versions("synthetic", [], store, findings.append)["status"] == "no_protected_versions"
    with pytest.raises(ValueError, match="tenant scope"):
        inspect_versions("other", [manifest], store, findings.append)
    monkeypatch.setattr(client, "object_version_controls", forbidden)
    invalid = manifest.model_copy(update={"manifest_hash": "sha256:" + "0" * 64})
    assert inspect_versions("synthetic", [invalid], store, findings.append)["status"] == "review_required"
    assert findings[-1]["reason"] == "manifest_hash_mismatch"
