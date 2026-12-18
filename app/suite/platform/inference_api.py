"""HTTP boundary for direct model requests and source-authorized retrieval."""

from collections.abc import Callable, Coroutine
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from httpx import HTTPError
from psycopg import Error as PsycopgError

from suite.ai_control_plane.models import InferenceRequest, InferenceResponse, Purpose
from suite.ai_control_plane.policy import PolicyViolation
from suite.llm_gateway.errors import ModelCapacityError, ModelServiceError
from suite.llm_gateway.gateway import LocalLLMGateway
from suite.platform.context import TenantRequestContext
from suite.rag.models import RagQuery, RagResponse
from suite.rag.pipeline import RagPipeline
from suite.storage.source_access import SourceBindings, direct_source_bindings
from suite.storage.source_object_storage import PgSourceObjectRepository, SourceObjectStorageError
from suite.storage.source_objects import LegalHoldState, SourceLifecycleState, SourceObjectRepository


def _source_classes(
    context: TenantRequestContext, repository: SourceObjectRepository, ids: list[str]
) -> SourceBindings:
    user = context.user_context
    denied = "User cannot read one or more requested sources"
    if len(ids) > 16 or len(set(ids)) != len(ids) or not set(ids) <= user.readable_object_ids:
        raise PolicyViolation(denied)
    if ids and isinstance(repository, PgSourceObjectRepository):
        return direct_source_bindings(repository.database_dsn, user, ids)
    bindings = {}
    for object_id in ids:
        meta = repository.latest(tenant_id=user.tenant_id, object_id=object_id).metadata
        if (
            meta.tenant_id != user.tenant_id
            or meta.object_id != object_id
            or meta.lifecycle_state not in {SourceLifecycleState.WORKING, SourceLifecycleState.SAVED_VERSION}
            or meta.legal_hold_state != LegalHoldState.NONE
        ):
            raise PolicyViolation(denied)
        bindings[object_id] = (meta.version_id, meta.acl_version, meta.manifest_hash, meta.classification)
    return bindings


class InferenceRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def guarded(request: Request) -> Response:
            try:
                return await handler(request)
            except RequestValidationError:
                # FastAPI validation details can contain the original question or prompt.
                return JSONResponse({"detail": "Invalid AI request"}, status_code=422)
            except PolicyViolation as exc:
                return JSONResponse({"detail": str(exc)}, status_code=403)

        return guarded


def inference_router(
    gateway: LocalLLMGateway,
    pipeline: RagPipeline | None,
    tenant_context: Callable[..., TenantRequestContext],
) -> APIRouter:
    router = APIRouter(route_class=InferenceRoute)

    @router.post("/v1/ai/inference", response_model=InferenceResponse)
    def infer(
        request: Request,
        inference_request: InferenceRequest,
        context: Annotated[TenantRequestContext, Depends(tenant_context)],
    ) -> InferenceResponse:
        try:
            template = gateway.prompt_registry.get(inference_request.prompt_template_id)
            if template.required_sources or inference_request.purpose == Purpose.RAG:
                raise PolicyViolation("This request requires an authorized source workflow")
            if not inference_request.data_classes:
                raise PolicyViolation("Classification is required")
            repo = request.app.state.workspace_source_object_repository
            ids = inference_request.source_object_ids
            bindings = _source_classes(context, repo, ids)
            classes = inference_request.data_classes | {binding[3] for binding in bindings.values()}

            def revalidate() -> None:
                if bindings != _source_classes(context, repo, ids):
                    raise PolicyViolation("Requested sources changed")

            return gateway.infer(
                request=inference_request.model_copy(update={"data_classes": classes}),
                revalidate_sources=revalidate if ids else None,
                user_context=context.user_context,
                tenant_policy=context.tenant_policy,
            )
        except (PsycopgError, SourceObjectStorageError) as exc:
            raise HTTPException(status_code=503, detail="Source metadata unavailable") from exc
        except LookupError as exc:
            raise HTTPException(status_code=403, detail="Model, template or source is unavailable") from exc
        except ModelCapacityError as exc:
            raise HTTPException(status_code=429, detail="Model capacity reached", headers={"Retry-After": "1"}) from exc
        except ModelServiceError as exc:
            raise HTTPException(status_code=502, detail="Model service unavailable") from exc

    @router.post("/v1/rag/query", response_model=RagResponse)
    def rag_query(
        query: RagQuery,
        context: Annotated[TenantRequestContext, Depends(tenant_context)],
    ) -> RagResponse:
        if pipeline is None:
            raise HTTPException(status_code=503, detail="RAG retrieval is disabled")
        try:
            return pipeline.answer(
                query=query,
                user_context=context.user_context,
                tenant_policy=context.tenant_policy,
            )
        except ModelCapacityError as exc:
            raise HTTPException(status_code=429, detail="Model capacity reached", headers={"Retry-After": "1"}) from exc
        except (PsycopgError, SourceObjectStorageError, LookupError, ValueError, HTTPError) as exc:
            raise HTTPException(status_code=503, detail="RAG retrieval is unavailable") from exc

    return router
