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
from suite.llm_gateway.errors import ModelServiceError
from suite.llm_gateway.gateway import LocalLLMGateway
from suite.platform.context import TenantRequestContext
from suite.rag.models import RagQuery, RagResponse
from suite.rag.pipeline import RagPipeline
from suite.storage.source_object_storage import SourceObjectStorageError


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
        inference_request: InferenceRequest,
        context: Annotated[TenantRequestContext, Depends(tenant_context)],
    ) -> InferenceResponse:
        try:
            template = gateway.prompt_registry.get(inference_request.prompt_template_id)
            if template.required_sources or inference_request.purpose == Purpose.RAG:
                raise PolicyViolation("This request requires an authorized source workflow")
            return gateway.infer(
                request=inference_request,
                user_context=context.user_context,
                tenant_policy=context.tenant_policy,
            )
        except LookupError as exc:
            raise HTTPException(status_code=403, detail="Model or template is unavailable") from exc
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
        except (PsycopgError, SourceObjectStorageError, LookupError, ValueError, HTTPError) as exc:
            raise HTTPException(status_code=503, detail="RAG retrieval is unavailable") from exc

    return router
