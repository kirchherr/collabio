"""Bound and validate the JSON envelope before handing model data to an adapter."""

import json

import httpx

from suite.llm_gateway.errors import ModelServiceError

MAX_RESPONSE_BYTES = 2 * 1024 * 1024


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate response field")
    return result


def request_json(client: httpx.Client, path: str, *, body: dict[str, object] | None = None) -> dict[str, object]:
    data = bytearray()
    try:
        with client.stream(
            "GET" if body is None else "POST",
            path,
            json=body,
            headers={"Accept-Encoding": "identity"},
            follow_redirects=False,
        ) as response:
            response.raise_for_status()
            if response.headers.get("content-encoding", "identity").lower() != "identity":
                raise ValueError("Encoded model response")
            length = response.headers.get("content-length")
            if length is not None and not 0 <= int(length) <= MAX_RESPONSE_BYTES:
                raise ValueError("Invalid response size")
            for chunk in response.iter_raw():
                if len(data) + len(chunk) > MAX_RESPONSE_BYTES:
                    raise ValueError("Response too large")
                data.extend(chunk)
        payload = json.loads(data.decode("utf-8"), object_pairs_hook=_unique_fields)
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, RecursionError):
        raise ModelServiceError("Model service response unavailable") from None
    if not isinstance(payload, dict) or "error" in payload:
        raise ModelServiceError("Invalid model service response")
    return payload


def answer_text(value: object) -> str:
    if not isinstance(value, str) or not value.strip() or any(0xD800 <= ord(c) <= 0xDFFF for c in value):
        raise ModelServiceError("Invalid model answer")
    return value
