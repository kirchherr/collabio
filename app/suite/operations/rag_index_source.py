"""Index a single explicitly selected saved document with the worker database role."""

import argparse
import json
import os
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager

import httpx
import psycopg
from fastapi import FastAPI

from suite.ai_control_plane.models import TenantPolicy
from suite.ai_control_plane.policy import PolicyViolation
from suite.platform.context import JwtPrincipalResolver
from suite.platform.tenant_policies import JsonFileTenantPolicyRepository
from suite.rag.persistent import PgAuthorizedChunks, PgRagPipeline
from suite.rag.pgvector_store import PgvectorVectorStore
from suite.rag.source_indexing import (
    FixedSizeTextChunker,
    PlainTextExtractor,
    SourceIndexCommand,
    SourceIndexingPipeline,
)
from suite.rag.vector_worker import (
    AuditLoggerVectorWorkerAuditSink,
    ReindexSourceCommand,
    VectorIndexStore,
    VectorIndexWorker,
)
from suite.storage.source_object_storage import PgSourceObjectRepository


class DocumentIndexWorker(VectorIndexWorker):
    def __init__(
        self, store: PgvectorVectorStore, audit: AuditLoggerVectorWorkerAuditSink, authorize: Callable[[], None]
    ) -> None:
        super().__init__(store, audit_sink=audit)
        self.pg_store = store
        self.authorize = authorize

    @contextmanager
    def reindex_store(self, command: ReindexSourceCommand) -> Iterator[VectorIndexStore]:
        with self.pg_store.reindex_transaction(
            command.tenant_id, command.source_object_id, command.source_version_id
        ) as store:
            self.authorize()
            yield store
            self.authorize()


def index_document(
    app: FastAPI, *, authorization: str, tenant: str, object_id: str, version_id: str, worker_dsn: str
) -> int:
    configured = app.state.rag_pipeline
    if not isinstance(configured, PgRagPipeline) or not worker_dsn.strip():
        raise ValueError("Persistent RAG must be configured")
    pipeline: PgRagPipeline = configured
    principals: JwtPrincipalResolver = app.state.principal_resolver
    user, claims = principals.resolve_with_claims(authorization)
    if user.tenant_id != tenant or object_id not in user.readable_object_ids:
        raise PolicyViolation("Source is unavailable for indexing")
    repository: PgSourceObjectRepository = app.state.workspace_source_object_repository
    policies: JsonFileTenantPolicyRepository = app.state.tenant_policy_repository
    model_id = pipeline.store.embedding_model_id
    model_version = pipeline.store.embedding_model_version
    version = pipeline.versions.get(embedding_model_id=model_id, embedding_model_version=model_version)
    access = PgAuthorizedChunks(repository)
    access.require_index_source(user, object_id, version_id, model_id, model_version)
    metadata = repository.get_metadata(tenant_id=tenant, object_id=object_id, version_id=version_id)

    def current_policy() -> TenantPolicy:
        return policies.current(tenant)

    def authorize() -> None:
        if (
            time.time() >= claims.expires_at_epoch
            or pipeline.versions.get(embedding_model_id=model_id, embedding_model_version=model_version) != version
        ):
            raise PolicyViolation("Indexing authorization expired or the embedding model changed")
        pipeline.llm_gateway.approved_embedder(version, user, current_policy(), metadata.classification)
        access.require_index_source(user, object_id, version_id, model_id, model_version)

    class SourceEmbedder:
        def embed(self, text: str) -> list[float]:
            return pipeline.llm_gateway.embed_source_chunk(
                text,
                version,
                user,
                current_policy(),
                metadata.classification,
                object_id,
                version_id,
                authorize,
            )

    authorize()
    store = PgvectorVectorStore(
        database_dsn=repository.database_dsn,
        lifecycle_database_dsn=worker_dsn,
        embedding_model_id=model_id,
        embedding_model_version=model_version,
    )
    audit = AuditLoggerVectorWorkerAuditSink(pipeline.audit_logger, user_id=user.user_id)
    indexer = SourceIndexingPipeline(
        resolver=access.resolver,
        text_extractor=PlainTextExtractor(),
        chunker=FixedSizeTextChunker(),
        embedding_provider=SourceEmbedder(),
        embedding_model_registry=pipeline.versions,
        worker=DocumentIndexWorker(store, audit, authorize),
        embedding_model_id=model_id,
        embedding_model_version=model_version,
    )
    result = indexer.index_source(
        SourceIndexCommand(tenant, object_id, version_id, metadata.acl_hash, metadata.acl_version)
    )
    return result.chunk_count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--object", required=True)
    parser.add_argument("--version", required=True)
    args = parser.parse_args()
    try:
        from main import app

        if sys.stdin.isatty():
            raise ValueError("Supply the token through a protected input stream")
        token = sys.stdin.readline(32769).strip()
        if not token or len(token) >= 32768:
            raise ValueError("Expected bearer token on standard input")
        count = index_document(
            app,
            authorization="Bearer " + token,
            tenant=args.tenant,
            object_id=args.object,
            version_id=args.version,
            worker_dsn=os.environ["SUITE_WORKER_DATABASE_DSN"],
        )
    except (ValueError, LookupError, OSError, PolicyViolation, psycopg.Error, httpx.HTTPError):
        print("Indexing unavailable or unauthorized", file=sys.stderr)
        return 1
    print(json.dumps({"indexed_chunks": count}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
