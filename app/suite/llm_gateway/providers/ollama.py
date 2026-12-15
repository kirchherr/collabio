import re
from collections.abc import Callable

import httpx

from suite.llm_gateway.errors import ModelServiceError
from suite.llm_gateway.providers.transport import answer_text, request_json

FLOAT32_MAX = 3.4028234663852886e38


class OllamaProvider:
    def __init__(self, *, base_url: str, timeout_seconds: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def complete(
        self, *, model_id: str, prompt: str, checksum: str = "", authorize: Callable[[], None] | None = None
    ) -> str:
        payload = self.verified_post(
            "/api/generate",
            model_id=model_id,
            checksum=checksum,
            fields={"prompt": prompt, "stream": False},
            authorize=authorize,
        )
        if payload.get("done") is not True or payload.get("done_reason", "stop") != "stop":
            raise ModelServiceError("Incomplete local model response")
        return answer_text(payload.get("response"))

    def verified_post(
        self,
        path: str,
        *,
        model_id: str,
        checksum: str,
        fields: dict[str, object],
        authorize: Callable[[], None] | None = None,
    ) -> dict[str, object]:
        # Local Ollama tags are mutable. Check the installed digest before sending user data.
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", checksum):
            raise ModelServiceError("Missing local model digest")
        with httpx.Client(base_url=self.base_url, timeout=self.timeout_seconds, trust_env=False) as client:
            installed = request_json(client, "/api/tags").get("models")
            if not isinstance(installed, list):
                raise ModelServiceError("Invalid local model inventory")
            digests = [m.get("digest") for m in installed if isinstance(m, dict) and m.get("name") == model_id]
            if digests not in ([checksum], [checksum.removeprefix("sha256:")]):
                raise ModelServiceError("Approved local model is unavailable")
            if authorize is not None:
                authorize()
            payload = request_json(client, path, body={**fields, "model": model_id})
        if payload.get("model") != model_id:
            raise ModelServiceError("Unexpected local model response")
        return payload

    def embed(
        self, *, model_id: str, checksum: str, dimensions: int, text: str, authorize: Callable[[], None] | None = None
    ) -> list[float]:
        payload = self.verified_post(
            "/api/embed",
            model_id=model_id,
            checksum=checksum,
            fields={"input": text, "truncate": False},
            authorize=authorize,
        )
        vectors = payload.get("embeddings")
        if (
            not isinstance(vectors, list)
            or len(vectors) != 1
            or not isinstance(vectors[0], list)
            or len(vectors[0]) != dimensions
        ):
            raise ValueError("Unexpected embedding model or dimensions")
        if not all(type(v) in (float, int) and abs(v) <= FLOAT32_MAX for v in vectors[0]) or not any(vectors[0]):
            raise ValueError("Invalid embedding")
        return [float(v) for v in vectors[0]]
