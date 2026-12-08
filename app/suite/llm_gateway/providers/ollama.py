import math
from collections.abc import Callable

import httpx


class OllamaProvider:
    def __init__(self, *, base_url: str, timeout_seconds: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def complete(self, *, model_id: str, prompt: str) -> str:
        response = httpx.post(
            f"{self.base_url}/api/generate",
            json={"model": model_id, "prompt": prompt, "stream": False},
            timeout=self.timeout_seconds,
        )
        response.raise_for_status()
        payload = response.json()
        return str(payload.get("response", ""))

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
        with httpx.Client(base_url=self.base_url, timeout=self.timeout_seconds, trust_env=False) as client:
            inventory = client.get("/api/tags")
            inventory.raise_for_status()
            tags = inventory.json()
            installed = tags.get("models") if isinstance(tags, dict) else None
            if not isinstance(installed, list) or not any(
                isinstance(m, dict)
                and m.get("name") == model_id
                and isinstance(m.get("digest"), str)
                and "sha256:" + m["digest"].removeprefix("sha256:") == checksum
                for m in installed
            ):
                raise ValueError("Approved local model is unavailable")
            if authorize is not None:
                authorize()
            response = client.post(path, json={"model": model_id, **fields})
            response.raise_for_status()
            payload = response.json()
        if not isinstance(payload, dict) or payload.get("model") != model_id:
            raise ValueError("Unexpected local model response")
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
        if not all(type(v) in (float, int) and math.isfinite(v) for v in vectors[0]) or not any(vectors[0]):
            raise ValueError("Invalid embedding")
        return [float(v) for v in vectors[0]]
