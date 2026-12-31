import hmac
import json
import os
import subprocess
import sys
import time
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient

from main import build_app
from rag_workload import run_workload
from suite.ai_control_plane.models import DataClass, TenantPolicy
from suite.ai_control_plane.policy import PolicyViolation
from suite.ai_control_plane.registries import InMemoryModelRegistry
from suite.operations.rag_index_source import index_document
from suite.persistence.migrator import apply_migrations
from suite.platform.context import DEFAULT_DEV_JWT_SECRET, DEFAULT_JWT_AUDIENCE, DEFAULT_JWT_ISSUER
from suite.rag.persistent import build_rag_pipeline
from suite.rag.vector_worker import DeletionPropagationCommand, ReindexSourceCommand, VectorIndexWorker
from suite.storage.adapter_policy import load_storage_adapter_policy
from suite.storage.s3_sdk_client import build_boto3_s3_compatible_client
from suite.storage.source_objects import SourceLifecycleState, build_source_object_manifest_hash
from test_api import base64url_bytes, base64url_json
from test_pgvector_integration import embedding_record, env_or_skip, pgvector_store
from test_principal_store import seed_principal_authz, set_tenant
from test_s3_compatible_content_store import FakeS3CompatibleClient, s3_capabilities
from test_source_object_storage_bridge import STORAGE_POLICY_PATH, source_record_for_storage_bridge


def test_production_rag_requires_explicit_persistent_backend(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUITE_DATA_DIR", str(tmp_path))
    state = build_app().state
    monkeypatch.setenv("SUITE_ENV", "production")
    monkeypatch.delenv("SUITE_RAG_BACKEND", raising=False)
    deps = (state.workspace_source_object_repository, state.llm_gateway, state.audit_logger)
    assert build_rag_pipeline(*deps) is None
    monkeypatch.setenv("SUITE_RAG_BACKEND", "demo")
    with pytest.raises(ValueError, match="Unsupported RAG backend"):
        build_rag_pipeline(*deps)
    monkeypatch.setenv("SUITE_RAG_BACKEND", "pgvector")
    with pytest.raises(ValueError, match="PostgreSQL source metadata"):
        build_rag_pipeline(*deps)


def test_persistent_rag_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    owner = env_or_skip("SUITE_MIGRATION_DATABASE_DSN")
    apply_migrations(owner)
    tenant, model_id = f"rag-{uuid4().hex}", f"embed-{uuid4().hex}:v1"
    digest = "1" * 64
    object_id = "saved-document"
    env = {
        "SUITE_DATA_DIR": str(tmp_path),
        "SUITE_RAG_BACKEND": "pgvector",
        "SUITE_RAG_EMBEDDING_MODEL_ID": model_id,
        "SUITE_RAG_EMBEDDING_MODEL_VERSION": "1",
        "SUITE_RAG_ANSWER_MODEL_ID": "local-answer",
        "SUITE_AUTH_MODE": "jwt",
        "SUITE_JWT_HS256_SECRET": "synthetic-rag-test-key",
        "SUITE_PRINCIPAL_DIRECTORY_BACKEND": "postgres",
        "SUITE_AUDIT_LOGGER_BACKEND": "postgres",
        "SUITE_WORKSPACE_SOURCE_OBJECT_REPOSITORY_BACKEND": "postgres",
        "SUITE_WORKSPACE_SOURCE_OBJECT_CONTENT_STORE_BACKEND": "s3-compatible",
        "SUITE_S3_ENDPOINT_URL": "http://rag-test-minio:9000",
        "SUITE_S3_ACCESS_KEY_ID": "rag-probe",
        "SUITE_S3_SECRET_ACCESS_KEY": "collabio-rag-synthetic",
    }
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    if os.getenv("SUITE_RAG_TEST_MINIO") == "1":
        sdk = build_boto3_s3_compatible_client(
            endpoint_url=env["SUITE_S3_ENDPOINT_URL"],
            access_key_id=env["SUITE_S3_ACCESS_KEY_ID"],
            secret_access_key=env["SUITE_S3_SECRET_ACCESS_KEY"],
        )
        sdk.ensure_bucket_profiles(storage_policy=load_storage_adapter_policy(STORAGE_POLICY_PATH))
    else:
        fake = FakeS3CompatibleClient(s3_capabilities())
        monkeypatch.setattr(
            "suite.platform.workspace_source_objects.build_boto3_s3_compatible_client", lambda **_: fake
        )

    registry = tmp_path / "registries"
    registry.mkdir()
    models = [
        InMemoryModelRegistry.default()
        .get("mock-summarizer")
        .model_copy(
            update={
                "model_id": name,
                "provider": "ollama",
                "checksum": f"sha256:{digest}",
                "supports_embeddings": name == model_id,
            }
        )
        .model_dump(mode="json")
        for name in (model_id, "local-answer")
    ]
    policy = TenantPolicy(
        tenant_id=tenant,
        ai_enabled=True,
        rag_enabled=True,
        allowed_model_ids={model_id, "local-answer"},
        allowed_data_classes={DataClass.AI_PROMPT, DataClass.INTERNAL},
    )
    (registry / "models.json").write_text(json.dumps(models))
    (registry / "tenant_policies.json").write_text(json.dumps([policy.model_dump(mode="json")]))
    with psycopg.connect(owner) as db:
        set_tenant(db, tenant)
        seed_principal_authz(
            db, tenant_id=tenant, subject="reader", user_id="reader", readable_object_id=object_id, policy_id="abac"
        )
        db.execute("UPDATE collabio.abac_policy_bindings SET status='disabled' WHERE tenant_id=%s", (tenant,))
        db.execute(
            """
            INSERT INTO collabio.embedding_models (embedding_model_id,embedding_model_version,provider,
                deployment,dimensions,distance_metric,checksum,approved_for_data_classes,approved_at_utc)
            VALUES (%s,'1','ollama','local',3,'cosine',%s,ARRAY['internal'],now())
        """,
            (model_id, f"sha256:{digest}"),
        )

    prompts: list[str] = []
    queries: list[str] = []
    revoke_during_embedding = False
    revoke_at_dispatch = False
    lookup_pending = False
    revoke_during_generation = False
    installed_digest = digest
    answer_digest = digest

    def set_group_active(active: bool) -> None:
        with psycopg.connect(owner) as db:
            set_tenant(db, tenant)
            db.execute(
                """UPDATE collabio.tenant_principal_group_memberships SET
                       status=%s, revoked_at_utc=CASE WHEN %s THEN NULL ELSE now() END WHERE tenant_id=%s""",
                ("active" if active else "revoked", active, tenant),
            )

    class ModelServer(BaseHTTPRequestHandler):
        def reply(self, body: dict[str, object]) -> None:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(body).encode())

        def do_GET(self) -> None:
            nonlocal lookup_pending
            assert self.path == "/api/tags"
            if lookup_pending:
                set_group_active(False)
                lookup_pending = False
            self.reply(
                {
                    "models": [
                        {"name": model_id, "digest": installed_digest},
                        {"name": "local-answer", "digest": answer_digest},
                    ]
                }
            )

        def do_POST(self) -> None:
            nonlocal lookup_pending
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path == "/api/embed":
                queries.append(body["input"])
                lookup_pending = revoke_at_dispatch
                if revoke_during_embedding:
                    set_group_active(False)
                vector = [0, 1, 0] if body["input"] == "X" * 1200 else [1, 0, 0]
                self.reply({"model": body["model"], "embeddings": [vector]})
            else:
                assert self.path == "/api/generate"
                prompts.append(body["prompt"])
                if revoke_during_generation:
                    set_group_active(False)
                self.reply({"response": "synthetic answer", "model": body["model"], "done": True})

    with ThreadingHTTPServer(("127.0.0.1", 0), ModelServer) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            monkeypatch.setenv("OLLAMA_BASE_URL", f"http://127.0.0.1:{server.server_port}")
            app = build_app()
            client = TestClient(app)
            with monkeypatch.context() as settings:
                for unsafe_key in ("", DEFAULT_DEV_JWT_SECRET):
                    settings.setenv("SUITE_JWT_HS256_SECRET", unsafe_key)
                    with pytest.raises(ValueError, match="JWT signing key"):
                        build_rag_pipeline(
                            app.state.workspace_source_object_repository, app.state.llm_gateway, app.state.audit_logger
                        )
            versions = app.state.embedding_model_registry.list_model_versions()
            registered = next(v for v in versions if v.embedding_model_id == model_id)
            with pytest.raises(ValueError, match="read-only"):
                app.state.embedding_model_registry.upsert(registered)
            snippet = "Indexed fragment only."
            source = source_record_for_storage_bridge(
                tenant_id=tenant, object_id=object_id, version_id="v1", text="X" * 1200 + snippet
            )
            metadata = source.metadata.model_copy(update={"lifecycle_state": SourceLifecycleState.SAVED_VERSION})
            metadata.manifest_hash = build_source_object_manifest_hash(metadata)
            source = source.model_copy(update={"metadata": metadata})
            app.state.workspace_source_object_repository.add(source)
            store = pgvector_store(
                app_dsn=env_or_skip("SUITE_DATABASE_DSN"),
                worker_dsn=env_or_skip("SUITE_WORKER_DATABASE_DSN"),
                model_id=model_id,
                query_embedding=[1, 0, 0],
            )
            record = embedding_record(
                tenant_id=tenant,
                source_object_id=object_id,
                chunk_id="chunk-0001",
                model_id=model_id,
                embedding=[1, 0, 0],
                content_hash="sha256:" + sha256(snippet.encode()).hexdigest(),
            )
            record.metadata.acl_hash = metadata.acl_hash
            record.metadata.classification = metadata.classification
            record.content_byte_length = len(snippet)
            now = int(time.time())
            claims = {
                "iss": DEFAULT_JWT_ISSUER,
                "aud": DEFAULT_JWT_AUDIENCE,
                "sub": "reader",
                "tenant_id": tenant,
                "iat": now,
                "exp": now + 600,
            }
            token = base64url_json({"alg": "HS256", "typ": "JWT"}) + "." + base64url_json(claims)
            signature = hmac.new(env["SUITE_JWT_HS256_SECRET"].encode(), token.encode(), sha256).digest()
            headers = {"Authorization": f"Bearer {token}.{base64url_bytes(signature)}"}
            question = "Synthetic retrieval question"

            def query(expected_status: int = 200) -> list[dict[str, object]]:
                result = client.post("/v1/rag/query", json={"question": question, "top_k": 1}, headers=headers)
                assert result.status_code == expected_status, result.text
                return list(result.json().get("sources", []))

            def index(version_id: str) -> int:
                return index_document(
                    app,
                    authorization=headers["Authorization"],
                    tenant=tenant,
                    object_id=object_id,
                    version_id=version_id,
                    worker_dsn=env_or_skip("SUITE_WORKER_DATABASE_DSN"),
                )

            lookup_pending = True
            direct = client.post(
                "/v1/ai/inference",
                headers=headers,
                json={"input_text": "private text", "model_id": "local-answer", "source_object_ids": [object_id]},
            )
            assert direct.status_code == 403 and not lookup_pending and not prompts
            set_group_active(True)
            revoke_during_embedding = True
            with pytest.raises(PolicyViolation):
                index("v1")
            assert queries == ["X" * 1200]
            assert store.search_by_embedding(tenant_id=tenant, embedding=[1, 0, 0], top_k=2) == []
            revoke_during_embedding = False
            set_group_active(True)
            assert index("v1") == 2
            assert queries[-2:] == ["X" * 1200, snippet]
            if os.getenv("SUITE_RAG_TEST_MINIO") == "1":
                retry = subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "suite.operations.rag_index_source",
                        "--tenant",
                        tenant,
                        "--object",
                        object_id,
                        "--version",
                        "v1",
                    ],
                    input=headers["Authorization"].removeprefix("Bearer "),
                    text=True,
                    capture_output=True,
                    timeout=60,
                    check=True,
                )
                assert json.loads(retry.stdout) == {"indexed_chunks": 2}
            else:
                assert index("v1") == 2
            queries.clear()
            with (
                pytest.raises(RuntimeError, match="abort transaction"),
                store.reindex_transaction(tenant, object_id, "v1") as transaction,
            ):
                assert (
                    transaction.mark_source_for_reindex(
                        tenant_id=tenant, source_object_id=object_id, source_version_id="v1"
                    )
                    == 2
                )
                raise RuntimeError("abort transaction")
            sources = query()
            assert [(s["object_id"], s["version_id"], s["chunk_id"]) for s in sources] == [
                (object_id, "v1", "chunk-0001")
            ]
            assert len(prompts) == 1 and snippet in prompts[0] and "XXXX" not in prompts[0]
            assert queries == [question]
            if os.environ.get("SUITE_RAG_TEST_WORKLOAD") == "1":
                run_workload(app, headers, question, sources[0], tenant)
                del prompts[1:]
                del queries[1:]
            installed_digest = "0" * 64
            query(503)
            assert queries == [question]
            installed_digest = digest
            answer_digest = "2" * 64
            query(503)
            direct = client.post(
                "/v1/ai/inference",
                headers=headers,
                json={"input_text": "private text", "model_id": "local-answer"},
            )
            assert direct.status_code == 502
            assert direct.json() == {"detail": "Model service unavailable"}
            assert len(prompts) == 1
            answer_digest = digest
            with psycopg.connect(owner) as db:
                set_tenant(db, tenant)
                db.execute("UPDATE collabio.abac_policy_bindings SET status='active' WHERE tenant_id=%s", (tenant,))
            assert query() == [] and len(prompts) == 1
            with psycopg.connect(owner) as db:
                set_tenant(db, tenant)
                db.execute("UPDATE collabio.abac_policy_bindings SET status='disabled' WHERE tenant_id=%s", (tenant,))
            original_hash = record.metadata.content_hash
            record.metadata.content_hash = "sha256:" + "0" * 64
            store.upsert_embedding(record)
            assert query() == [] and len(prompts) == 1
            record.metadata.content_hash = original_hash
            assert (
                store.mark_source_for_reindex(tenant_id=tenant, source_object_id=object_id, source_version_id="v1") == 2
            )
            assert query() == []
            worker = VectorIndexWorker(store)
            rebuilt = worker.reindex_source(
                ReindexSourceCommand(
                    tenant_id=tenant,
                    source_object_id=object_id,
                    source_version_id="v1",
                    chunks=(record,),
                    expected_acl_hash=metadata.acl_hash,
                    expected_acl_version=metadata.acl_version,
                )
            )
            assert rebuilt.upserted_chunks == 1
            assert query() == sources
            revoke_during_embedding = True
            assert query() == []
            assert len(prompts) == 2
            revoke_during_embedding = False
            set_group_active(True)
            revoke_at_dispatch = True
            assert query(403) == [] and len(prompts) == 2
            revoke_at_dispatch = False
            set_group_active(True)
            assert query() == sources
            newer = metadata.model_copy(update={"version_id": "v2"})
            newer.manifest_hash = build_source_object_manifest_hash(newer)
            app.state.workspace_source_object_repository.add(source.model_copy(update={"metadata": newer}))
            assert query() == [] and len(prompts) == 3
            with pytest.raises(PolicyViolation):
                index("v1")
            assert index("v2") == 2
            assert [s["version_id"] for s in query()] == ["v2"]
            revoke_during_generation = True
            assert query(403) == [] and len(prompts) == 5
            revoke_during_generation = False
            set_group_active(True)
            deleted = worker.propagate_deletion(
                DeletionPropagationCommand(tenant_id=tenant, source_object_id=object_id, source_version_id="v2")
            )
            assert deleted.transitioned_chunks == 2
            with pytest.raises((ValueError, psycopg.errors.InsufficientPrivilege)):
                index("v2")
            assert query() == [] and len(prompts) == 5
            with psycopg.connect(owner) as db:
                db.execute(
                    "UPDATE collabio.embedding_models SET retired_at_utc=now() WHERE embedding_model_id=%s", (model_id,)
                )
            calls = len(queries)
            query(403)
            assert len(queries) == calls
            events = app.state.audit_logger.events_for_tenant(tenant)
            assert any(
                event.event_type == "rag.source_embedding"
                and event.input_hash
                and event.output_hash
                and event.source_object_ids == [object_id]
                and event.metadata["source_version_id"] == "v2"
                for event in events
            )
            assert {"rag.query_embedding", "rag.retrieval", "ai.inference"} <= {event.event_type for event in events}
            assert all(question not in e.model_dump_json() and snippet not in e.model_dump_json() for e in events)
        finally:
            server.shutdown()
            thread.join()
