from __future__ import annotations

import json
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from copy import copy
from datetime import UTC, datetime
from typing import Any

import psycopg

from suite.ai_control_plane.models import DataClass
from suite.rag.models import ChunkMetadata, VectorCandidate, VectorEmbeddingRecord, VectorLifecycleState
from suite.rag.source_indexing import EmbeddingModelVersion


def vector_literal(values: Sequence[float]) -> str:
    if not values:
        raise ValueError("embedding vector must not be empty")
    return "[" + ",".join(format(float(value), ".17g") for value in values) + "]"


def iso_utc(value: Any) -> str:
    if isinstance(value, datetime):
        normalized = value
        if normalized.tzinfo is not None:
            normalized = normalized.astimezone(UTC)
        return normalized.isoformat().replace("+00:00", "Z")
    return str(value)


def vector_candidate(row: tuple[Any, ...]) -> VectorCandidate:
    return VectorCandidate(
        chunk_id=str(row[0]),
        score=float(row[1]),
        metadata=ChunkMetadata(
            tenant_id=str(row[2]),
            source_object_id=str(row[3]),
            source_object_type=str(row[4]),
            source_version_id=str(row[5]),
            chunk_id=str(row[0]),
            classification=DataClass(str(row[6])),
            retention_policy_id=str(row[7]),
            legal_hold_state=str(row[8]),
            acl_hash=str(row[9]),
            acl_version=int(row[10]),
            created_at_utc=iso_utc(row[11]),
            embedding_model_id=str(row[12]),
            embedding_model_version=str(row[13]),
            content_hash=str(row[14]),
        ),
    )


class PgvectorVectorStore:
    def __init__(
        self,
        *,
        database_dsn: str,
        embedding_model_id: str,
        embedding_model_version: str,
        query_embedder: Callable[[str], Sequence[float]] | None = None,
        lifecycle_database_dsn: str | None = None,
    ) -> None:
        self.database_dsn = database_dsn
        self.lifecycle_database_dsn = lifecycle_database_dsn or database_dsn
        self.embedding_model_id = embedding_model_id
        self.embedding_model_version = embedding_model_version
        self.query_embedder = query_embedder
        self._transaction: psycopg.Connection[Any] | None = None

    @contextmanager
    def _write_session(self) -> Iterator[psycopg.Connection[Any]]:
        if self._transaction is not None:
            yield self._transaction
        else:
            with psycopg.connect(self.lifecycle_database_dsn) as connection:
                yield connection

    @staticmethod
    def _lock_source(connection: psycopg.Connection[Any], tenant: str, object_id: str, version: str) -> None:
        key = json.dumps([tenant, object_id, version])
        connection.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (key,))

    @contextmanager
    def reindex_transaction(self, tenant_id: str, source_id: str, version_id: str) -> Iterator[PgvectorVectorStore]:
        with psycopg.connect(self.lifecycle_database_dsn) as connection:
            self._lock_source(connection, tenant_id, source_id, version_id)
            bound = copy(self)
            bound._transaction = connection
            yield bound

    def search(self, *, tenant_id: str, query: str, top_k: int) -> list[VectorCandidate]:
        if self.query_embedder is None:
            raise ValueError("Query embedding must be provided through the gateway")
        return self.search_by_embedding(
            tenant_id=tenant_id,
            embedding=self.query_embedder(query),
            top_k=top_k,
        )

    def search_by_embedding(
        self,
        *,
        tenant_id: str,
        embedding: Sequence[float],
        top_k: int,
    ) -> list[VectorCandidate]:
        query_vector = vector_literal(embedding)
        with psycopg.connect(self.database_dsn) as connection:
            self._set_tenant(connection, tenant_id)
            rows = connection.execute(
                """
                SELECT
                    chunk_id,
                    1 - (embedding <=> %s::vector) AS score,
                    tenant_id,
                    source_object_id,
                    source_object_type,
                    source_version_id,
                    classification,
                    retention_policy_id,
                    legal_hold_state,
                    acl_hash,
                    acl_version,
                    created_at_utc,
                    embedding_model_id,
                    embedding_model_version,
                    content_hash
                FROM collabio.vector_embedding_chunks
                WHERE tenant_id = %s
                  AND lifecycle_state = 'active'
                  AND (expires_at_utc IS NULL OR expires_at_utc > now())
                  AND embedding_dimensions = %s
                  AND embedding_model_id = %s
                  AND embedding_model_version = %s
                ORDER BY embedding <=> %s::vector
                LIMIT %s
                """,
                (
                    query_vector,
                    tenant_id,
                    len(embedding),
                    self.embedding_model_id,
                    self.embedding_model_version,
                    query_vector,
                    top_k,
                ),
            ).fetchall()

        return [vector_candidate(row) for row in rows]

    def upsert_embedding(self, record: VectorEmbeddingRecord) -> None:
        if record.metadata.embedding_model_id != self.embedding_model_id:
            raise ValueError("record embedding_model_id does not match this pgvector store")
        if record.metadata.embedding_model_version != self.embedding_model_version:
            raise ValueError("record embedding_model_version does not match this pgvector store")

        metadata = record.metadata
        with self._write_session() as connection:
            self._set_tenant(connection, metadata.tenant_id)
            cursor = connection.execute(
                """
                INSERT INTO collabio.vector_embedding_chunks (
                    tenant_id,
                    source_object_id,
                    source_object_type,
                    source_version_id,
                    chunk_id,
                    classification,
                    retention_policy_id,
                    legal_hold_state,
                    acl_hash,
                    acl_version,
                    embedding_model_id,
                    embedding_model_version,
                    embedding_dimensions,
                    embedding,
                    content_hash,
                    content_byte_length,
                    lifecycle_state,
                    indexed_at_utc,
                    expires_at_utc,
                    audit_event_id,
                    created_at_utc
                )
                VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s::vector, %s, %s, %s, %s, %s, %s, %s
                )
                ON CONFLICT (
                    tenant_id,
                    source_object_id,
                    source_version_id,
                    chunk_id,
                    embedding_model_id,
                    embedding_model_version
                )
                DO UPDATE SET
                    source_object_type = EXCLUDED.source_object_type,
                    classification = EXCLUDED.classification,
                    retention_policy_id = EXCLUDED.retention_policy_id,
                    legal_hold_state = EXCLUDED.legal_hold_state,
                    acl_hash = EXCLUDED.acl_hash,
                    acl_version = EXCLUDED.acl_version,
                    embedding_dimensions = EXCLUDED.embedding_dimensions,
                    embedding = EXCLUDED.embedding,
                    content_hash = EXCLUDED.content_hash,
                    content_byte_length = EXCLUDED.content_byte_length,
                    lifecycle_state = EXCLUDED.lifecycle_state,
                    indexed_at_utc = EXCLUDED.indexed_at_utc,
                    expires_at_utc = EXCLUDED.expires_at_utc,
                    audit_event_id = EXCLUDED.audit_event_id,
                    last_reindexed_at_utc = now()
                WHERE collabio.vector_embedding_chunks.lifecycle_state IN ('active', 'reindex_pending')
                """,
                (
                    metadata.tenant_id,
                    metadata.source_object_id,
                    metadata.source_object_type,
                    metadata.source_version_id,
                    metadata.chunk_id,
                    metadata.classification.value,
                    metadata.retention_policy_id,
                    metadata.legal_hold_state,
                    metadata.acl_hash,
                    metadata.acl_version,
                    metadata.embedding_model_id,
                    metadata.embedding_model_version,
                    record.embedding_dimensions,
                    vector_literal(record.embedding),
                    metadata.content_hash,
                    record.content_byte_length,
                    record.lifecycle_state.value,
                    record.indexed_at_utc,
                    record.expires_at_utc,
                    record.audit_event_id,
                    metadata.created_at_utc,
                ),
            )

            if self._transaction is not None and cursor.rowcount != 1:
                raise ValueError("A terminal vector cannot be reindexed")

    def transition_lifecycle(
        self,
        *,
        tenant_id: str,
        source_object_id: str,
        source_version_id: str,
        chunk_id: str,
        lifecycle_state: VectorLifecycleState,
        audit_event_id: str | None = None,
    ) -> bool:
        with self._write_session() as connection:
            self._set_tenant(connection, tenant_id)
            cursor = connection.execute(
                self._lifecycle_transition_sql(
                    where_clause="""
                        tenant_id = %s
                        AND source_object_id = %s
                        AND source_version_id = %s
                        AND chunk_id = %s
                        AND embedding_model_id = %s
                        AND embedding_model_version = %s
                    """,
                    lifecycle_state=lifecycle_state,
                ),
                (
                    *self._lifecycle_transition_parameters(lifecycle_state, audit_event_id),
                    tenant_id,
                    source_object_id,
                    source_version_id,
                    chunk_id,
                    self.embedding_model_id,
                    self.embedding_model_version,
                ),
            )
            return cursor.rowcount == 1

    def mark_source_for_reindex(
        self,
        *,
        tenant_id: str,
        source_object_id: str,
        source_version_id: str,
        audit_event_id: str | None = None,
    ) -> int:
        with self._write_session() as connection:
            self._set_tenant(connection, tenant_id)
            cursor = connection.execute(
                """
                UPDATE collabio.vector_embedding_chunks
                SET
                    lifecycle_state = 'reindex_pending'::collabio.vector_lifecycle_state,
                    audit_event_id = COALESCE(%s, audit_event_id)
                WHERE tenant_id = %s
                  AND source_object_id = %s
                  AND source_version_id = %s
                  AND embedding_model_id = %s
                  AND embedding_model_version = %s
                  AND lifecycle_state = 'active'
                """,
                (
                    audit_event_id,
                    tenant_id,
                    source_object_id,
                    source_version_id,
                    self.embedding_model_id,
                    self.embedding_model_version,
                ),
            )
            return cursor.rowcount

    def delete_reindex_orphans(
        self,
        *,
        tenant_id: str,
        source_object_id: str,
        source_version_id: str,
        keep_chunk_ids: set[str],
        audit_event_id: str | None = None,
    ) -> int:
        with self._write_session() as connection:
            self._set_tenant(connection, tenant_id)
            cursor = connection.execute(
                """
                UPDATE collabio.vector_embedding_chunks
                SET
                    lifecycle_state = 'deleted'::collabio.vector_lifecycle_state,
                    deletion_requested_at_utc = COALESCE(deletion_requested_at_utc, now()),
                    deleted_at_utc = COALESCE(deleted_at_utc, now()),
                    audit_event_id = COALESCE(%s, audit_event_id)
                WHERE tenant_id = %s
                  AND source_object_id = %s
                  AND source_version_id = %s
                  AND embedding_model_id = %s
                  AND embedding_model_version = %s
                  AND lifecycle_state = 'reindex_pending'
                  AND NOT (chunk_id = ANY(%s::text[]))
                """,
                (
                    audit_event_id,
                    tenant_id,
                    source_object_id,
                    source_version_id,
                    self.embedding_model_id,
                    self.embedding_model_version,
                    sorted(keep_chunk_ids),
                ),
            )
            return cursor.rowcount

    def transition_source_lifecycle(
        self,
        *,
        tenant_id: str,
        source_object_id: str,
        source_version_id: str,
        lifecycle_state: VectorLifecycleState,
        audit_event_id: str | None = None,
    ) -> int:
        if lifecycle_state == VectorLifecycleState.ACTIVE:
            raise ValueError("source lifecycle propagation cannot reactivate chunks")

        with self._write_session() as connection:
            self._set_tenant(connection, tenant_id)
            self._lock_source(connection, tenant_id, source_object_id, source_version_id)
            cursor = connection.execute(
                self._lifecycle_transition_sql(
                    where_clause="""
                        tenant_id = %s
                        AND source_object_id = %s
                        AND source_version_id = %s
                        AND embedding_model_id = %s
                        AND embedding_model_version = %s
                    """,
                    lifecycle_state=lifecycle_state,
                ),
                (
                    *self._lifecycle_transition_parameters(lifecycle_state, audit_event_id),
                    tenant_id,
                    source_object_id,
                    source_version_id,
                    self.embedding_model_id,
                    self.embedding_model_version,
                ),
            )
            return cursor.rowcount

    def _lifecycle_transition_sql(self, *, where_clause: str, lifecycle_state: VectorLifecycleState) -> str:
        set_clauses = [
            "lifecycle_state = %s::collabio.vector_lifecycle_state",
            "audit_event_id = COALESCE(%s, audit_event_id)",
        ]

        if lifecycle_state == VectorLifecycleState.RESTRICTED:
            set_clauses.append("restricted_at_utc = COALESCE(restricted_at_utc, now())")
        elif lifecycle_state == VectorLifecycleState.DELETED:
            set_clauses.extend(
                [
                    "deletion_requested_at_utc = COALESCE(deletion_requested_at_utc, now())",
                    "deleted_at_utc = COALESCE(deleted_at_utc, now())",
                ]
            )
        elif lifecycle_state == VectorLifecycleState.CRYPTOSHREDDED:
            set_clauses.extend(
                [
                    "deletion_requested_at_utc = COALESCE(deletion_requested_at_utc, now())",
                    "deleted_at_utc = COALESCE(deleted_at_utc, now())",
                    "cryptoshredded_at_utc = COALESCE(cryptoshredded_at_utc, now())",
                ]
            )
        elif lifecycle_state == VectorLifecycleState.ACTIVE:
            set_clauses.append("last_reindexed_at_utc = now()")

        return f"""
            UPDATE collabio.vector_embedding_chunks
            SET {", ".join(set_clauses)}
            WHERE {where_clause}
        """

    def _lifecycle_transition_parameters(
        self,
        lifecycle_state: VectorLifecycleState,
        audit_event_id: str | None,
    ) -> tuple[str, str | None]:
        return lifecycle_state.value, audit_event_id

    def _set_tenant(self, connection: psycopg.Connection[Any], tenant_id: str) -> None:
        connection.execute("SELECT set_config('app.tenant_id', %s, false)", (tenant_id,))


class PgvectorEmbeddingModelVersionRegistry:
    _projection = """
        SELECT embedding_model_id, embedding_model_version, provider, deployment, dimensions,
               distance_metric, checksum, approved_for_data_classes, approved_at_utc, retired_at_utc
        FROM collabio.embedding_models
    """

    def __init__(self, *, database_dsn: str) -> None:
        self.database_dsn = database_dsn

    def get(
        self,
        *,
        embedding_model_id: str,
        embedding_model_version: str,
    ) -> EmbeddingModelVersion:
        with psycopg.connect(self.database_dsn) as connection:
            row = connection.execute(
                self._projection + " WHERE embedding_model_id = %s AND embedding_model_version = %s",
                (embedding_model_id, embedding_model_version),
            ).fetchone()

        if row is None:
            raise LookupError(f"Unknown embedding model version: {embedding_model_id}@{embedding_model_version}")
        return self._from_row(row)

    def list_model_versions(self) -> tuple[EmbeddingModelVersion, ...]:
        with psycopg.connect(self.database_dsn) as connection:
            rows = connection.execute(
                self._projection + " ORDER BY embedding_model_id, embedding_model_version"
            ).fetchall()
        return tuple(self._from_row(row) for row in rows)

    def upsert(self, model_version: EmbeddingModelVersion) -> EmbeddingModelVersion:
        raise ValueError("The persistent embedding registry is read-only for the API role")

    @staticmethod
    def _from_row(row: tuple[Any, ...]) -> EmbeddingModelVersion:
        return EmbeddingModelVersion(
            embedding_model_id=str(row[0]),
            embedding_model_version=str(row[1]),
            provider=str(row[2]),
            deployment=str(row[3]),
            dimensions=int(row[4]),
            distance_metric=str(row[5]),
            checksum=str(row[6]),
            approved_for_data_classes=frozenset(DataClass(value) for value in row[7]),
            approved_at_utc=iso_utc(row[8]) if row[8] is not None else None,
            retired_at_utc=iso_utc(row[9]) if row[9] is not None else None,
        )
