import time
from threading import BoundedSemaphore, Event
from typing import Any

import pytest

from suite.platform.workspace_source_objects import build_default_workspace_source_object_repository
from suite.storage import s3_read_budget
from suite.storage.adapter_policy import load_storage_adapter_policy
from suite.storage.s3_compatible_content_store import S3CompatibleSourceObjectContentStore
from suite.storage.s3_sdk_client import Boto3S3CompatibleObjectStoreClient
from suite.storage.source_object_storage import PgSourceObjectRepository, SourceObjectStorageError
from test_s3_compatible_content_store import (
    STORAGE_POLICY_PATH,
    FakeS3CompatibleClient,
    s3_capabilities,
    source_record_for_s3_content_store,
    storage_manifest_for_s3_content,
)
from test_s3_sdk_client import FakeBoto3S3Client


def workspace(**overrides: str) -> S3CompatibleSourceObjectContentStore:
    repo = build_default_workspace_source_object_repository(
        {
            "SUITE_WORKSPACE_SOURCE_OBJECT_REPOSITORY_BACKEND": "postgres",
            "SUITE_DATABASE_DSN": "postgresql://test.invalid/drill",
            "SUITE_WORKSPACE_SOURCE_OBJECT_CONTENT_STORE_BACKEND": "s3-compatible",
            "SUITE_S3_ENDPOINT_URL": "http://127.0.0.1:1",
            "SUITE_S3_ACCESS_KEY_ID": "synthetic",
            "SUITE_S3_SECRET_ACCESS_KEY": "synthetic",
            **overrides,
        }
    )
    assert isinstance(repo, PgSourceObjectRepository)
    assert isinstance(repo.content_store, S3CompatibleSourceObjectContentStore)
    return repo.content_store


def test_read_limits_are_opt_in_and_isolated_from_writes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AWS_MAX_ATTEMPTS", "4")
    assert workspace().interactive_reader is None
    store = workspace(SUITE_WORKSPACE_S3_READ_PROFILE="interactive")
    assert isinstance(store.client, Boto3S3CompatibleObjectStoreClient)
    assert isinstance(store.interactive_reader, Boto3S3CompatibleObjectStoreClient)
    writer: Any = store.client.sdk_client
    reader: Any = store.interactive_reader.sdk_client
    assert writer.meta.config.retries["total_max_attempts"] == 4
    assert reader.meta.config.retries["total_max_attempts"] == 2
    assert reader.meta.config.retries["mode"] == "standard"
    assert reader.meta.config.connect_timeout == 1
    assert reader.meta.config.read_timeout == 2
    with pytest.raises(ValueError, match="SUITE_WORKSPACE_S3_READ_PROFILE"):
        workspace(SUITE_WORKSPACE_S3_READ_PROFILE="unlimited")


def test_timed_out_work_retains_capacity_until_it_finishes(monkeypatch: pytest.MonkeyPatch) -> None:
    slots = BoundedSemaphore(1)
    monkeypatch.setattr(s3_read_budget, "_slots", slots)
    monkeypatch.setattr(s3_read_budget, "READ_SECONDS", 0.2)
    started, release, expired = Event(), Event(), Event()

    def blocked() -> bytes:
        started.set()
        release.wait(5)
        with pytest.raises(SourceObjectStorageError, match="deadline"):
            s3_read_budget.check_read_deadline()
        expired.set()
        return b"too late"

    try:
        with pytest.raises(SourceObjectStorageError, match="deadline"):
            s3_read_budget.bounded_read(blocked)
        assert started.is_set()
        with pytest.raises(SourceObjectStorageError, match="capacity"):
            s3_read_budget.bounded_read(lambda: b"must not run")
    finally:
        release.set()
    assert expired.wait(2)
    assert slots.acquire(timeout=2)
    slots.release()
    assert s3_read_budget.bounded_read(lambda: b"ready") == b"ready"


def test_interactive_restore_uses_one_budget_and_never_falls_back(monkeypatch: pytest.MonkeyPatch) -> None:
    writer = FakeS3CompatibleClient(s3_capabilities())
    reader = FakeS3CompatibleClient(s3_capabilities())
    store = S3CompatibleSourceObjectContentStore(
        client=writer,
        interactive_reader=reader,
        storage_policy=load_storage_adapter_policy(STORAGE_POLICY_PATH),
        restore_reference_resolution_enabled=True,
    )
    record = source_record_for_s3_content_store(tenant_id="tenant-test", object_id="test", text="expected")
    stored = store.put(record=record, bucket_id="working-objects", object_key="tenant-test/wiki/test/v1/content")
    manifest = storage_manifest_for_s3_content(record=record, content=stored)
    assert not reader.objects
    with pytest.raises(SourceObjectStorageError, match="binding not found"):
        store.get(manifest=manifest)
    entered, finish = Event(), Event()

    def stalled_lookup(**kwargs: str) -> None:
        entered.set()
        finish.wait(5)
        raise SourceObjectStorageError("late lookup")

    monkeypatch.setattr(reader, "list_object_versions", stalled_lookup)
    monkeypatch.setattr(s3_read_budget, "READ_SECONDS", 0.2)
    start = time.monotonic()
    try:
        with pytest.raises(SourceObjectStorageError, match="deadline"):
            store.get(manifest=manifest)
        assert entered.is_set() and time.monotonic() - start < 2
    finally:
        finish.set()


@pytest.mark.parametrize("failure", ["stream", "wrong_version", "ok"])
def test_stream_cleanup_and_exact_version(failure: str) -> None:
    class Body:
        closed = False

        def read(self) -> bytes:
            if failure == "stream":
                raise TimeoutError("private endpoint")
            return b"ok"

        def close(self) -> None:
            self.closed = True

    body = Body()

    class SDK(FakeBoto3S3Client):
        def get_object(self, **kwargs: object) -> dict[str, object]:
            assert kwargs["VersionId"] == "v1"
            return {"Body": body, "VersionId": "v2" if failure == "wrong_version" else "v1"}

    client = Boto3S3CompatibleObjectStoreClient(sdk_client=SDK())
    args = {"bucket_id": "test", "object_key": "test", "object_version_id": "v1"}
    if failure == "ok":
        assert client.get_object(**args) == b"ok"
    else:
        with pytest.raises(SourceObjectStorageError, match=r"stream failed|unexpected object version") as error:
            client.get_object(**args)
        assert "private endpoint" not in str(error.value)
    assert body.closed
