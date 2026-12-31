"""Synthetic, disposable service checks for tools/hosted_drill.sh only."""

import json
import sys
import time
from functools import partial
from hashlib import sha256
from pathlib import Path

import psycopg
import pytest

from rag_workload import measure
from suite.ai_control_plane.audit import InMemoryAuditLogger, PgAuditLogger
from suite.ai_control_plane.models import DataClass, UserContext
from suite.operations.postgres_restore_drill import run_postgres_restore_drill_from_environment
from suite.platform.office_document_repository import PgOfficeDocumentRepository
from suite.platform.office_documents import (
    OfficeDocumentNotFoundError,
    OfficeDocumentSaveCommand,
    OfficeDocumentService,
)
from suite.platform.workspace_source_objects import build_default_workspace_source_object_repository
from suite.storage.exact_version_restore_drill import (
    build_restore_target_isolation_ref_hash,
    run_exact_version_restore_drill,
)
from suite.storage.s3_compatible_content_store import (
    S3CompatibleSourceObjectContentStore,
    build_s3_compatible_provider_profile_evidence,
)
from suite.storage.s3_sdk_client import build_boto3_s3_compatible_client
from suite.storage.source_object_storage import PgSourceObjectRepository, SourceObjectStorageError
from suite.storage.source_objects import (
    LegalHoldState,
    PgSourceObjectWriteReceiptStore,
    SourceLifecycleState,
    build_source_object_manifest_hash,
)
from test_office_documents_pg import command
from test_source_object_storage_bridge import source_record_for_storage_bridge

TENANT = "drill-held-records"
OFFICE_TENANT = "drill-native-office"
DOCUMENT = "held-document"
ORIGINAL = "http://dr-objects:9000"
RECOVERED = "http://dr-recovered:9000"
TEST_KEY = "rag-probe"
TEST_SECRET = "collabio-rag-synthetic"
PAYLOAD = "0123456789abcdef" * (5 * 1024 * 1024 // 16)


def repository(host: str, *, recovered: bool = False, profile: str = "interactive") -> PgSourceObjectRepository:
    if host not in {"dr-primary", "dr-standby", "dr-return", "dr-pitr", "dr-logical"}:
        raise ValueError("Only rehearsal hosts are allowed")
    repo = build_default_workspace_source_object_repository(
        {
            "SUITE_WORKSPACE_SOURCE_OBJECT_REPOSITORY_BACKEND": "postgres",
            "SUITE_WORKSPACE_SOURCE_OBJECT_CONTENT_STORE_BACKEND": "s3-compatible",
            "SUITE_WORKSPACE_S3_READ_PROFILE": profile,
            "SUITE_DATABASE_DSN": f"postgresql://collabio_app:collabio_app@{host}/drill",
            "SUITE_S3_ENDPOINT_URL": RECOVERED if recovered else ORIGINAL,
            "SUITE_S3_ACCESS_KEY_ID": TEST_KEY,
            "SUITE_S3_SECRET_ACCESS_KEY": TEST_SECRET,
            "SUITE_S3_RESTORE_REFERENCE_RESOLUTION_ENABLED": str(recovered).lower(),
        }
    )
    assert isinstance(repo, PgSourceObjectRepository)
    return repo


def audit_tail(host: str) -> tuple[int, str]:
    # Only the isolated RAG fixture creates tenants with this prefix.
    with psycopg.connect(f"postgresql://collabio_owner:collabio_owner@{host}/drill") as connection:
        ((tenant,),) = connection.execute(
            "SELECT DISTINCT tenant_id FROM collabio.audit_events WHERE tenant_id LIKE 'rag-%'"
        ).fetchall()
    logger = PgAuditLogger(database_dsn=f"postgresql://collabio_audit_writer:collabio_audit_writer@{host}/drill")
    chain = logger.verify_tenant(tenant)
    assert chain.ok and chain.verified_events >= 300
    return chain.verified_events, logger.events_for_tenant(tenant)[-1].event_hash


def office_versions(repo: PgSourceObjectRepository, *, create: bool = False) -> None:
    """Reopen both versions through the native service, including its stored user ACL."""
    receipts = PgSourceObjectWriteReceiptStore(database_dsn=repo.database_dsn)
    service = OfficeDocumentService(
        repository=PgOfficeDocumentRepository(
            database_dsn=repo.database_dsn, source_repository=repo, receipt_store=receipts
        ),
        source_repository=repo,
        audit=InMemoryAuditLogger(),
    )
    editor = UserContext(tenant_id=OFFICE_TENANT, user_id="creator", role_ids={"office-editor"})
    marker = Path("/tmp/office.json")
    change = command("save", "Revised rehearsal document")
    if create:
        first = service.create(user_context=editor, command=command(), write_enabled=True)
        document = first.document.object_id
        editor.readable_object_ids.add(document)
        second = service.save(
            user_context=editor,
            object_id=document,
            write_enabled=True,
            command=OfficeDocumentSaveCommand(
                **change.model_dump(), expected_current_version_id=first.version.version_id
            ),
        )
        marker.write_text(json.dumps([document, first.version.version_id, second.version.source_write_receipt_hash]))
    document, version, receipt_hash = json.loads(marker.read_text())
    editor.readable_object_ids.add(document)
    original = service.read_content(user_context=editor, object_id=document, version_id=version)
    current = service.read_content(user_context=editor, object_id=document)
    assert original.content == command().document and current.content == change.document
    assert len(service.history(user_context=editor, object_id=document).versions) == 2
    receipt = receipts.get(tenant_id=OFFICE_TENANT, receipt_hash=receipt_hash)
    assert receipt.created_by == editor.user_id and receipt.content_hash == current.version.content_hash
    with pytest.raises(OfficeDocumentNotFoundError):
        service.read_content(user_context=editor.model_copy(update={"user_id": "ungranted"}), object_id=document)


def logical_restore() -> None:
    report = run_postgres_restore_drill_from_environment(
        {
            "SUITE_POSTGRES_RESTORE_SOURCE_DSN": "postgresql://collabio_owner:collabio_owner@dr-primary/drill",
            "SUITE_POSTGRES_RESTORE_TARGET_DSN": "postgresql://collabio_owner:collabio_owner@dr-logical/drill",
            "SUITE_POSTGRES_BACKUP_DIRECTORY": "/tmp/dump",
            "SUITE_POSTGRES_RESTORE_RECEIPT_PATH": "/tmp/dump/receipt",
        }
    )
    assert report.restore_ready and report.office_document_controls_verified, report.blocking_reasons
    assert repository("dr-logical").latest(tenant_id=TENANT, object_id=DOCUMENT).text == "synthetic-v2"
    office_versions(repository("dr-logical"))
    events, tail = audit_tail("dr-primary")
    assert audit_tail("dr-logical") == (events, tail)
    Path("/tmp/chain.json").write_text(json.dumps([events, tail]))
    print(
        json.dumps(
            {
                "logical_report": report.report_hash,
                "tables": report.table_count,
                "rows": report.row_count_total,
                "migrations": report.migration_count,
                "audit_events": events,
                "backup": report.backup_sha256,
            }
        )
    )


def write(repo: PgSourceObjectRepository, version: str) -> None:
    text = PAYLOAD if version == "v1" else f"synthetic-{version}"
    record = source_record_for_storage_bridge(tenant_id=TENANT, object_id=DOCUMENT, version_id=version, text=text)
    metadata = record.metadata.model_copy(
        update={
            "classification": DataClass.GOBD,
            "kms_key_ref": f"kms://{TENANT}/gobd/v1",
            "lifecycle_state": SourceLifecycleState.BUSINESS_RECORD,
            "legal_hold_state": LegalHoldState.ACTIVE,
            "retention_policy_id": "rp-gobd-10y",
        }
    )
    metadata.manifest_hash = build_source_object_manifest_hash(metadata)
    repo.add(record.model_copy(update={"metadata": metadata}))
    latest = repo.latest(tenant_id=TENANT, object_id=DOCUMENT)
    assert latest.metadata.version_id == version and latest.text == text


def copy_held_version() -> None:
    source = repository("dr-pitr")
    assert isinstance(source.content_store, S3CompatibleSourceObjectContentStore)
    target = build_boto3_s3_compatible_client(
        endpoint_url=RECOVERED, access_key_id=TEST_KEY, secret_access_key=TEST_SECRET
    )
    target.ensure_bucket_profiles(storage_policy=source.storage_policy)
    # Metadata alone cannot satisfy a read on an empty replacement store.
    with pytest.raises(SourceObjectStorageError):
        repository("dr-pitr", recovered=True).get(tenant_id=TENANT, object_id=DOCUMENT, version_id="v1")
    report = run_exact_version_restore_drill(
        repository=source,
        target_client=target,
        storage_policy=source.storage_policy,
        retention_policy=source.retention_policy,
        source_provider_profile_evidence=build_s3_compatible_provider_profile_evidence(
            client=source.content_store.client, storage_policy=source.storage_policy, provider_profile_id="original"
        ),
        target_provider_profile_evidence=build_s3_compatible_provider_profile_evidence(
            client=target, storage_policy=source.storage_policy, provider_profile_id="recovered"
        ),
        target_isolation_ref_hash=build_restore_target_isolation_ref_hash(
            source_endpoint=ORIGINAL,
            target_endpoint=RECOVERED,
            source_provider_profile_id="original",
            target_provider_profile_id="recovered",
        ),
        tenant_ids=(TENANT, OFFICE_TENANT),
    )
    assert report.restore_ready and report.restored_object_count == report.source_manifest_count == 3
    assert report.object_lock_control_verified_count == report.legal_hold_control_verified_count == 3
    print(json.dumps({"restore_hash": report.report_hash, "empty_store_rejected": True}))


def read_held(repo: PgSourceObjectRepository) -> None:
    record = repo.get(tenant_id=TENANT, object_id=DOCUMENT, version_id="v1")
    assert record.text == PAYLOAD
    assert record.metadata.legal_hold_state == LegalHoldState.ACTIVE
    assert record.metadata.retention_policy_id == "rp-gobd-10y"
    assert record.metadata.classification == DataClass.GOBD


def verify(repo: PgSourceObjectRepository) -> None:
    read_held(repo)
    assert repo.latest(tenant_id=TENANT, object_id=DOCUMENT).metadata.version_id == "v1"
    for version in ("v2", "v3"):
        with pytest.raises(KeyError):
            repo.get_metadata(tenant_id=TENANT, object_id=DOCUMENT, version_id=version)
    with pytest.raises(KeyError):
        repo.get(tenant_id="other-drill-tenant", object_id=DOCUMENT, version_id="v1")
    (manifest,) = repo.list_storage_manifests(tenant_id=TENANT)
    assert isinstance(repo.content_store, S3CompatibleSourceObjectContentStore)
    version_id = repo.content_store.version_for_manifest(manifest)
    assert version_id != manifest.object_version_id
    controls = repo.content_store.client.object_version_controls(
        bucket_id=manifest.bucket_id, object_key=manifest.object_key, object_version_id=version_id
    )
    assert controls.object_version_id == version_id and controls.legal_hold_enabled
    assert manifest.object_lock_retain_until_utc and controls.object_lock_mode.value.lower() == "compliance"
    assert controls.covers_lock(manifest.object_lock_mode, manifest.object_lock_retain_until_utc)
    print(
        json.dumps(
            {
                "bytes": len(PAYLOAD),
                "sha256": sha256(PAYLOAD.encode()).hexdigest(),
                "provider_until": controls.object_lock_retain_until_utc,
                "manifest_until": manifest.object_lock_retain_until_utc,
                "hold": True,
                "mode": controls.object_lock_mode,
                "only_v1": True,
                "other_tenant_denied": True,
            }
        )
    )


def main(mode: str) -> None:
    if not __debug__:
        raise RuntimeError("Rehearsal requires assertions")
    if mode in {"v1", "v2"}:
        write(repository("dr-primary"), mode)
        if mode == "v1":
            office_versions(repository("dr-primary"), create=True)
    elif mode == "logical":
        logical_restore()
    elif mode == "promoted":
        repo = repository("dr-standby")
        assert list(audit_tail("dr-standby")) == json.loads(Path("/tmp/chain.json").read_text())
        assert repo.get(tenant_id=TENANT, object_id=DOCUMENT, version_id="v1").text == PAYLOAD
        assert repo.latest(tenant_id=TENANT, object_id=DOCUMENT).text == "synthetic-v2"
        office_versions(repo)
        write(repo, "v3")
    elif mode == "v4":
        write(repository("dr-standby"), mode)
    elif mode in {"lagging", "caught_up", "returned"}:
        repo = repository("dr-return")
        expected = "v3" if mode == "lagging" else "v4"
        assert repo.latest(tenant_id=TENANT, object_id=DOCUMENT).text == f"synthetic-{expected}"
        if mode == "lagging":
            with pytest.raises(KeyError):
                repo.get_metadata(tenant_id=TENANT, object_id=DOCUMENT, version_id="v4")
        if mode == "returned":
            assert list(audit_tail("dr-return")) == json.loads(Path("/tmp/chain.json").read_text())
            read_held(repo)
            for version in ("v2", "v3", "v4"):
                record = repo.get(tenant_id=TENANT, object_id=DOCUMENT, version_id=version)
                assert record.text == f"synthetic-{version}"
            office_versions(repo)
            write(repo, "v5")
    elif mode == "copy":
        copy_held_version()
    elif mode == "offline":
        repo = repository("dr-return")
        assert repo.get_metadata(tenant_id=TENANT, object_id=DOCUMENT, version_id="v5").version_id == "v5"

        def unavailable() -> None:
            with pytest.raises(SourceObjectStorageError, match=r"deadline exceeded|SDK call failed: get_object"):
                repo.get(tenant_id=TENANT, object_id=DOCUMENT, version_id="v5")

        start = time.perf_counter()
        result = measure(unavailable, 8, 8)
        elapsed = time.perf_counter() - start
        assert elapsed < 6
        print(json.dumps({"unavailable_reads": 8, "batch_seconds": round(elapsed, 3), **result}), flush=True)
        read_held(repository("dr-pitr", recovered=True))
    elif mode == "verify":
        assert list(audit_tail("dr-pitr")) == json.loads(Path("/tmp/chain.json").read_text())
        repo = repository("dr-pitr", recovered=True)
        office_versions(repo)
        print(json.dumps({"office_versions": 2, "office_acl_denied": True, "receipt_verified": True}))
        verify(repo)
    elif mode == "load":
        readers = {name: repository("dr-pitr", recovered=True, profile=name) for name in ("sdk", "interactive")}
        for reader in readers.values():
            read_held(reader)
        for concurrency in (1, 4, 8):
            for name, reader in readers.items():
                result = measure(partial(read_held, reader), 100, concurrency)
                print(json.dumps({"operation": "held_read", "profile": name, **result}), flush=True)
    else:
        raise ValueError("Unknown drill phase")


if __name__ == "__main__":
    main(sys.argv[1])
