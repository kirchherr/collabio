import os

import psycopg

from suite.ai_control_plane.audit import InMemoryAuditLogger, PgAuditLogger
from suite.ai_control_plane.models import DataClass, InferenceRequest, Purpose, TenantPolicy, UserContext
from suite.ai_control_plane.policy import PolicyViolation
from suite.llm_gateway.gateway import LocalLLMGateway
from suite.platform.context import DEFAULT_DEV_JWT_SECRET
from suite.platform.runtime import is_production_environment, suite_auth_mode
from suite.rag.models import RagQuery, SourceChunk, VectorCandidate
from suite.rag.pgvector_store import (
    PgvectorEmbeddingModelVersionRegistry,
    PgvectorVectorStore,
    vector_candidate,
    vector_literal,
)
from suite.rag.pipeline import RagPipeline
from suite.rag.repositories import (
    AuthorizedChunkRepository,
    InMemoryAclAuthorizer,
    InMemorySourceChunkRepository,
    InMemoryVectorStore,
)
from suite.rag.source_indexing import FixedSizeTextChunker, PlainTextExtractor
from suite.storage.s3_compatible_content_store import S3CompatibleSourceObjectContentStore
from suite.storage.source_object_storage import PgSourceObjectRepository
from suite.storage.source_objects import SourceObjectRepository, SourceObjectResolver

_READABLE_SOURCE = """
WITH latest AS (
    SELECT DISTINCT ON (object_id) * FROM collabio.source_object_metadata
    WHERE tenant_id = %(tenant_id)s AND object_id = ANY(%(object_ids)s::text[])
    ORDER BY object_id, persisted_at_utc DESC, version_id DESC
)
SELECT DISTINCT ON (s.object_id) s.* FROM latest AS s
JOIN collabio.embedding_models AS em ON em.embedding_model_id=%(embedding_model_id)s
  AND em.embedding_model_version=%(embedding_model_version)s
JOIN collabio.tenant_principals AS p ON p.tenant_id=s.tenant_id AND p.user_id=%(user_id)s
JOIN collabio.tenant_principal_memberships AS tm ON tm.tenant_id=p.tenant_id
  AND tm.issuer=p.issuer AND tm.subject=p.subject
JOIN collabio.object_acl_entries AS a ON a.tenant_id=s.tenant_id AND a.object_id=s.object_id
  AND a.object_type=s.object_type AND a.acl_version=s.acl_version
WHERE s.object_type='document'
  AND s.parent_object_id IS NULL AND s.thread_id IS NULL
  AND s.lifecycle_state IN ('saved_version','business_record')
  AND lower(trim(split_part(s.mime_type,';',1)))='text/plain'
  AND s.content_byte_length BETWEEN 1 AND 1048576
  AND em.approved_at_utc <= now() AND em.retired_at_utc IS NULL
  AND s.classification=ANY(em.approved_for_data_classes)
  AND p.status='active' AND tm.status='active' AND a.status='active'
  AND a.permission IN ('read','write','admin') AND (a.expires_at_utc IS NULL OR a.expires_at_utc>now())
  AND NOT EXISTS (SELECT 1 FROM collabio.object_acl_entries newer WHERE newer.tenant_id=s.tenant_id
    AND newer.object_id=s.object_id AND newer.object_type=s.object_type
    AND newer.acl_version>s.acl_version)
  AND NOT EXISTS (SELECT 1 FROM collabio.abac_policy_bindings b
    WHERE b.tenant_id=s.tenant_id AND b.status='active')
  AND (
    (a.acl_subject_type='user' AND a.acl_subject_id=p.user_id)
    OR (a.acl_subject_type='role' AND a.acl_subject_id=ANY(%(roles)s::text[]) AND EXISTS (
      SELECT 1 FROM collabio.tenant_principal_role_assignments r
      JOIN collabio.tenant_roles tr USING (tenant_id,role_id)
      WHERE r.tenant_id=p.tenant_id AND r.issuer=p.issuer AND r.subject=p.subject
        AND r.role_id=a.acl_subject_id AND r.status='active' AND tr.status='active'))
    OR (a.acl_subject_type='group' AND EXISTS (
      SELECT 1 FROM collabio.tenant_principal_group_memberships g
      JOIN collabio.tenant_groups tg USING (tenant_id,group_id)
      WHERE g.tenant_id=p.tenant_id AND g.issuer=p.issuer AND g.subject=p.subject
        AND g.group_id=a.acl_subject_id AND g.status='active' AND tg.status='active'))
  )
"""


class PgAuthorizedChunks:
    def __init__(self, repository: PgSourceObjectRepository) -> None:
        self.dsn = repository.database_dsn
        self.resolver = SourceObjectResolver(repository)

    def require_access(self, user: UserContext, candidates: list[VectorCandidate]) -> None:
        with psycopg.connect(self.dsn) as conn:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            conn.execute("SELECT set_config('app.tenant_id', %s, true)", (user.tenant_id,))
            if not all(self._allowed(conn, user, c) for c in candidates):
                raise PolicyViolation("Source access changed during retrieval")

    def allowed(self, user: UserContext, candidate: VectorCandidate) -> bool:
        with psycopg.connect(self.dsn) as conn:
            conn.execute("SELECT set_config('app.tenant_id', %s, true)", (user.tenant_id,))
            return self._allowed(conn, user, candidate)

    def _allowed(self, conn: psycopg.Connection, user: UserContext, candidate: VectorCandidate) -> bool:
        m = candidate.metadata
        if (
            m.tenant_id != user.tenant_id
            or m.source_object_id not in user.readable_object_ids
            or candidate.chunk_id != m.chunk_id
        ):
            return False
        row = conn.execute(
            "WITH readable AS ("
            + _READABLE_SOURCE
            + """
            ) SELECT 1 FROM readable s JOIN collabio.vector_embedding_chunks v
              ON v.tenant_id=s.tenant_id AND v.source_object_id=s.object_id AND v.source_version_id=s.version_id
              AND v.source_object_type=s.object_type AND v.acl_hash=s.acl_hash AND v.acl_version=s.acl_version
              AND v.classification=s.classification AND v.retention_policy_id=s.retention_policy_id
              AND v.legal_hold_state=s.legal_hold_state
            WHERE s.version_id=%(source_version_id)s AND s.object_type=%(source_object_type)s
              AND s.acl_hash=%(acl_hash)s AND s.acl_version=%(acl_version)s
              AND s.classification=%(classification)s AND s.retention_policy_id=%(retention_policy_id)s
              AND s.legal_hold_state=%(legal_hold_state)s
              AND v.chunk_id=%(chunk_id)s AND v.content_hash=%(content_hash)s
              AND v.embedding_model_id=%(embedding_model_id)s AND v.embedding_model_version=%(embedding_model_version)s
              AND v.lifecycle_state='active' AND (v.expires_at_utc IS NULL OR v.expires_at_utc>now())
            """,
            {
                **m.model_dump(mode="json"),
                "object_ids": [m.source_object_id],
                "user_id": user.user_id,
                "roles": sorted(user.role_ids),
            },
        ).fetchone()
        return row is not None

    def require_index_source(
        self, user: UserContext, object_id: str, version_id: str, model_id: str, model_version: str
    ) -> None:
        if object_id in user.readable_object_ids:
            with psycopg.connect(self.dsn) as conn:
                conn.execute("SELECT set_config('app.tenant_id', %s, true)", (user.tenant_id,))
                row = conn.execute(
                    "SELECT 1 FROM (" + _READABLE_SOURCE + ") readable WHERE version_id=%(source_version_id)s",
                    {
                        "tenant_id": user.tenant_id,
                        "object_ids": [object_id],
                        "source_version_id": version_id,
                        "user_id": user.user_id,
                        "roles": sorted(user.role_ids),
                        "embedding_model_id": model_id,
                        "embedding_model_version": model_version,
                    },
                ).fetchone()
                if row is not None:
                    return
        raise PolicyViolation("Source is unavailable for indexing")

    def get_authorized_chunk(self, *, user_context: UserContext, candidate: VectorCandidate) -> SourceChunk | None:
        if not self.allowed(user_context, candidate):
            return None
        m = candidate.metadata
        try:
            source = self.resolver.resolve_source(
                tenant_id=m.tenant_id, source_object_id=m.source_object_id, source_version_id=m.source_version_id
            )
        except KeyError:
            return None
        if not source.text.strip():
            return None
        text = PlainTextExtractor().extract_text(source).text
        for chunk in FixedSizeTextChunker().chunk(source=source, text=text):
            if (
                chunk.chunk_id == m.chunk_id
                and chunk.content_hash == m.content_hash
                and self.allowed(user_context, candidate)
            ):
                return SourceChunk(metadata=m, text=chunk.text, title=source.title)
        return None


class PgRagPipeline(RagPipeline):
    def __init__(self, source: PgSourceObjectRepository, gateway: LocalLLMGateway, audit: InMemoryAuditLogger) -> None:
        self.store = PgvectorVectorStore(
            database_dsn=source.database_dsn,
            embedding_model_id=os.environ["SUITE_RAG_EMBEDDING_MODEL_ID"],
            embedding_model_version=os.environ["SUITE_RAG_EMBEDDING_MODEL_VERSION"],
        )
        self.versions = PgvectorEmbeddingModelVersionRegistry(database_dsn=source.database_dsn)
        chunks = PgAuthorizedChunks(source)
        super().__init__(
            vector_store=self.store,
            chunk_repository=chunks,
            revalidate=chunks.require_access,
            llm_gateway=gateway,
            audit_logger=audit,
            model_id=os.environ["SUITE_RAG_ANSWER_MODEL_ID"],
        )

    def candidates(
        self, query: RagQuery, user_context: UserContext, tenant_policy: TenantPolicy
    ) -> list[VectorCandidate]:
        model = self.llm_gateway.policy_engine.authorize_inference(
            request=InferenceRequest(
                model_id=self.model_id,
                purpose=Purpose.RAG,
                input_text=query.question,
                data_classes={DataClass.AI_PROMPT},
                prompt_template_id="rag_answer_v1",
            ),
            prompt_template=self.llm_gateway.prompt_registry.get("rag_answer_v1"),
            user_context=user_context,
            tenant_policy=tenant_policy,
        )
        if model.provider != "ollama" or model.deployment != "local":
            raise PolicyViolation("Persistent RAG requires a registered local Ollama answer model")
        version = self.versions.get(
            embedding_model_id=self.store.embedding_model_id, embedding_model_version=self.store.embedding_model_version
        )
        embedding = self.llm_gateway.embed_rag_query(query.question, version, user_context, tenant_policy)
        with psycopg.connect(self.store.database_dsn) as conn:
            conn.execute("SELECT set_config('app.tenant_id', %s, true)", (user_context.tenant_id,))
            rows = conn.execute(
                "WITH readable AS ("
                + _READABLE_SOURCE
                + """
                ) SELECT v.chunk_id, 1 - (v.embedding <=> %(vector)s::vector), v.tenant_id, v.source_object_id,
                  v.source_object_type, v.source_version_id, v.classification, v.retention_policy_id,
                  v.legal_hold_state, v.acl_hash, v.acl_version, v.created_at_utc,
                  v.embedding_model_id, v.embedding_model_version,
                  v.content_hash
                FROM readable s JOIN collabio.vector_embedding_chunks v ON v.tenant_id=s.tenant_id
                  AND v.source_object_id=s.object_id AND v.source_version_id=s.version_id
                  AND v.source_object_type=s.object_type
                  AND v.acl_hash=s.acl_hash AND v.acl_version=s.acl_version AND v.classification=s.classification
                  AND v.retention_policy_id=s.retention_policy_id AND v.legal_hold_state=s.legal_hold_state
                WHERE v.embedding_model_id=%(embedding_model_id)s
                  AND v.embedding_model_version=%(embedding_model_version)s
                  AND v.lifecycle_state='active' AND (v.expires_at_utc IS NULL OR v.expires_at_utc>now())
                  AND v.embedding_dimensions=%(dimensions)s
                ORDER BY v.embedding <=> %(vector)s::vector, v.source_object_id, v.chunk_id LIMIT %(limit)s
                """,
                {
                    "tenant_id": user_context.tenant_id,
                    "object_ids": sorted(user_context.readable_object_ids),
                    "user_id": user_context.user_id,
                    "roles": sorted(user_context.role_ids),
                    "embedding_model_id": version.embedding_model_id,
                    "embedding_model_version": version.embedding_model_version,
                    "vector": vector_literal(embedding),
                    "dimensions": len(embedding),
                    "limit": query.top_k,
                },
            ).fetchall()
        return [vector_candidate(row) for row in rows]


def build_rag_pipeline(
    source: SourceObjectRepository, gateway: LocalLLMGateway, audit: InMemoryAuditLogger
) -> RagPipeline | None:
    backend = os.getenv("SUITE_RAG_BACKEND", "disabled" if is_production_environment() else "demo")
    if backend == "disabled":
        return None
    if backend == "demo" and not is_production_environment():
        return RagPipeline(
            vector_store=InMemoryVectorStore.demo(),
            chunk_repository=AuthorizedChunkRepository(
                chunk_repository=InMemorySourceChunkRepository.demo(), acl_authorizer=InMemoryAclAuthorizer.demo()
            ),
            llm_gateway=gateway,
            audit_logger=audit,
        )
    if backend != "pgvector":
        raise ValueError("Unsupported RAG backend for this environment")
    if not isinstance(source, PgSourceObjectRepository) or not isinstance(
        source.content_store, S3CompatibleSourceObjectContentStore
    ):
        raise ValueError("Persistent RAG requires PostgreSQL source metadata and an S3-compatible content store")
    if (
        suite_auth_mode() not in {"jwt", "oidc"}
        or os.getenv("SUITE_PRINCIPAL_DIRECTORY_BACKEND", "").lower() not in {"postgres", "postgresql", "pg"}
        or not isinstance(audit, PgAuditLogger)
    ):
        raise ValueError("Persistent RAG requires signed authentication, PostgreSQL principals and PostgreSQL audit")
    if suite_auth_mode() == "jwt" and os.getenv("SUITE_JWT_HS256_SECRET", "").strip() in {"", DEFAULT_DEV_JWT_SECRET}:
        raise ValueError("Persistent RAG requires an explicitly configured JWT signing key")
    principal_dsn = os.getenv("SUITE_PRINCIPAL_DIRECTORY_DSN") or os.getenv("SUITE_DATABASE_DSN")
    if principal_dsn != source.database_dsn:
        raise ValueError("Persistent RAG requires a shared source and principal database connection configuration")
    return PgRagPipeline(source, gateway, audit)
