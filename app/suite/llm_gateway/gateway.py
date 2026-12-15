import json
import re
from collections.abc import Callable
from datetime import UTC, datetime

from suite.ai_control_plane.audit import InMemoryAuditLogger, stable_hash
from suite.ai_control_plane.models import (
    DataClass,
    InferenceRequest,
    InferenceResponse,
    Purpose,
    TenantPolicy,
    UserContext,
)
from suite.ai_control_plane.policy import PolicyEngine, PolicyViolation
from suite.ai_control_plane.registries import InMemoryModelRegistry, InMemoryPromptRegistry
from suite.llm_gateway.limits import model_slot
from suite.llm_gateway.providers.base import LLMProvider
from suite.llm_gateway.providers.ollama import OllamaProvider
from suite.rag.source_indexing import EmbeddingModelVersion


class LocalLLMGateway:
    def __init__(
        self,
        *,
        providers: dict[str, LLMProvider],
        model_registry: InMemoryModelRegistry,
        prompt_registry: InMemoryPromptRegistry,
        policy_engine: PolicyEngine,
        audit_logger: InMemoryAuditLogger,
    ) -> None:
        self.providers = providers
        self.model_registry = model_registry
        self.prompt_registry = prompt_registry
        self.policy_engine = policy_engine
        self.audit_logger = audit_logger

    def embed_rag_query(
        self, text: str, version: EmbeddingModelVersion, user: UserContext, policy: TenantPolicy
    ) -> list[float]:
        provider = self.approved_embedder(version, user, policy, DataClass.AI_PROMPT)
        with model_slot(policy):
            vector = provider.embed(
                model_id=version.embedding_model_id, checksum=version.checksum, dimensions=version.dimensions, text=text
            )
        self.audit_logger.record(
            user_context=user,
            event_type="rag.query_embedding",
            model_id=version.embedding_model_id,
            input_text=text,
            output_text=json.dumps(vector),
            metadata={"model_version": version.embedding_model_version, "checksum": version.checksum},
        )
        return vector

    def approved_embedder(
        self, version: EmbeddingModelVersion, user: UserContext, policy: TenantPolicy, classification: DataClass
    ) -> OllamaProvider:
        self.policy_engine.authorize_rag(user_context=user, tenant_policy=policy)
        model = self.model_registry.get(version.embedding_model_id)
        if (
            model.model_id not in policy.allowed_model_ids
            or model.provider != version.provider
            or model.provider != "ollama"
            or model.deployment != "local"
            or version.deployment != "local"
            or not model.supports_embeddings
            or Purpose.RAG not in model.approved_for
            or Purpose.RAG in model.blocked_for
            or classification not in policy.allowed_data_classes & model.allowed_data_classes
            or model.checksum != version.checksum
            or not re.fullmatch(r"sha256:[0-9a-f]{64}", version.checksum)
            or not version.approved_at_utc
            or datetime.fromisoformat(version.approved_at_utc) > datetime.now(UTC)
            or version.retired_at_utc is not None
            or version.distance_metric != "cosine"
            or not 1 <= version.dimensions <= 16000
        ):
            raise PolicyViolation("RAG embedding model is not approved")
        provider = self.providers.get(model.provider)
        if not isinstance(provider, OllamaProvider):
            raise PolicyViolation("Local embedding provider is unavailable")
        return provider

    def embed_source_chunk(
        self,
        text: str,
        version: EmbeddingModelVersion,
        user: UserContext,
        policy: TenantPolicy,
        classification: DataClass,
        source_id: str,
        source_version: str,
        authorize: Callable[[], None],
    ) -> list[float]:
        if source_id not in user.readable_object_ids or classification not in version.approved_for_data_classes:
            raise PolicyViolation("Source is unavailable for indexing")
        provider = self.approved_embedder(version, user, policy, classification)
        with model_slot(policy):
            vector = provider.embed(
                model_id=version.embedding_model_id,
                checksum=version.checksum,
                dimensions=version.dimensions,
                text=text,
                authorize=authorize,
            )
        self.audit_logger.record(
            user_context=user,
            event_type="rag.source_embedding",
            model_id=version.embedding_model_id,
            source_object_ids=[source_id],
            input_text=text,
            output_text=json.dumps(vector),
            metadata={
                "model_version": version.embedding_model_version,
                "checksum": version.checksum,
                "source_version_id": source_version,
                "classification": classification.value,
            },
        )
        return vector

    def infer(
        self,
        *,
        request: InferenceRequest,
        user_context: UserContext,
        tenant_policy: TenantPolicy,
        sources_text: str = "",
        authorize_context: Callable[[], None] | None = None,
        revalidate_sources: Callable[[], None] | None = None,
    ) -> InferenceResponse:
        prompt_template = self.prompt_registry.get(request.prompt_template_id)
        model = self.policy_engine.authorize_inference(
            request=request,
            prompt_template=prompt_template,
            user_context=user_context,
            tenant_policy=tenant_policy,
        )
        provider = self.providers[model.provider]
        prompt = prompt_template.template.format(input_text=request.input_text, sources=sources_text)
        if authorize_context is not None and not isinstance(provider, OllamaProvider):
            raise PolicyViolation("Persistent RAG requires a checksum-bound local model")
        with model_slot(tenant_policy):
            if isinstance(provider, OllamaProvider):
                if not re.fullmatch(r"sha256:[0-9a-f]{64}", model.checksum):
                    raise PolicyViolation("Ollama requires a checksum-bound model")
                answer = provider.complete(
                    model_id=model.model_id,
                    prompt=prompt,
                    checksum=model.checksum,
                    authorize=authorize_context or revalidate_sources,
                )
            else:
                if revalidate_sources:
                    revalidate_sources()
                answer = provider.complete(model_id=model.model_id, prompt=prompt)
        audit_event = self.audit_logger.record(
            user_context=user_context,
            event_type="ai.inference",
            model_id=model.model_id,
            prompt_template_id=prompt_template.prompt_template_id,
            source_object_ids=request.source_object_ids,
            input_text=request.input_text,
            output_text=answer,
            metadata={
                "purpose": request.purpose,
                "risk_level": request.risk_level,
                "rendered_prompt_hash": stable_hash(prompt),
                "context_hash": stable_hash(sources_text),
                "model_checksum": model.checksum,
                "data_classes": sorted(c.value for c in request.data_classes),
            },
        )
        return InferenceResponse(
            answer=answer,
            model_id=model.model_id,
            prompt_template_id=prompt_template.prompt_template_id,
            audit_event_id=audit_event.event_id,
            requires_human_approval=self.policy_engine.requires_human_approval(request, tenant_policy),
            source_object_ids=request.source_object_ids,
        )
