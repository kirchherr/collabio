import json
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from time import monotonic, sleep

import pytest

from suite.ai_control_plane.models import TenantPolicy
from suite.llm_gateway.errors import ModelServiceError
from suite.llm_gateway.limits import model_slot
from suite.llm_gateway.providers.ollama import OllamaProvider
from suite.llm_gateway.providers.openai_compatible import OpenAICompatibleProvider
from suite.llm_gateway.providers.transport import MAX_RESPONSE_BYTES

DIGEST = "1" * 64
MODEL = {"name": "local:v1", "digest": DIGEST}


@pytest.fixture
def endpoint(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[str, list[str], dict[str, bytes]]]:
    requests: list[str] = []
    responses = {
        "/api/tags": json.dumps({"models": [MODEL]}).encode(),
        "/api/generate": b'{"model":"local:v1","done":true,"response":"answer"}',
        "/v1/chat/completions": (
            b'{"model":"local:v1","choices":[{"finish_reason":"stop","message":{"role":"assistant","content":"ok"}}]}'
        ),
    }

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            requests.append(self.path)
            self.send_response(200)
            self.end_headers()
            if self.path.startswith("/slow/"):
                try:
                    for _ in range(60):
                        self.wfile.write(b" ")
                        self.wfile.flush()
                        sleep(0.04)
                    self.wfile.write(responses["/v1/chat/completions"])
                except ConnectionError:
                    return
            else:
                self.wfile.write(responses[self.path])

        def do_POST(self) -> None:
            self.rfile.read(int(self.headers["Content-Length"]))
            self.do_GET()

    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:1")
    monkeypatch.delenv("NO_PROXY", raising=False)
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}", requests, responses
        finally:
            server.shutdown()
            thread.join()


Endpoint = tuple[str, list[str], dict[str, bytes]]


def test_dispatch_checks_model_and_authorization_before_prompt(endpoint: Endpoint) -> None:
    url, requests, responses = endpoint
    provider = OllamaProvider(base_url=url)
    answer = provider.complete(
        model_id="local:v1", prompt="private", checksum="sha256:" + DIGEST, authorize=lambda: requests.append("acl")
    )
    assert answer == "answer"
    assert requests == ["/api/tags", "acl", "/api/generate"]
    responses["/api/tags"] = json.dumps({"models": [MODEL, {**MODEL, "digest": "2" * 64}]}).encode()
    with pytest.raises(ModelServiceError):
        provider.complete(model_id="local:v1", prompt="private", checksum="sha256:" + DIGEST)
    assert requests[3:] == ["/api/tags"]


@pytest.mark.parametrize(
    "reply",
    [
        b'{"model":"local:v1","done":true,"response":123}',
        b'{"model":"local:v1","done":false,"done":true,"response":"private"}',
        b'{"model":"local:v1","done":true,"done_reason":"length","response":"private"}',
        b'{"model":"local:v1","done":true,"error":"private","response":"private"}',
        b'{"model":"other","done":true,"response":"private"}',
        b'{"model":"local:v1","done":true,"response":"\\ud800"}',
        b'{"model":"local:v1","done":true,"response":"private"}' + b" " * MAX_RESPONSE_BYTES,
        b"private invalid JSON",
    ],
    ids=["type", "duplicate", "truncated", "provider-error", "model", "unicode", "stream-limit", "json"],
)
def test_invalid_generation_is_rejected_without_response_body(endpoint: Endpoint, reply: bytes) -> None:
    url, _, responses = endpoint
    responses["/api/generate"] = reply
    with pytest.raises(ModelServiceError) as error:
        OllamaProvider(base_url=url).complete(model_id="local:v1", prompt="private", checksum="sha256:" + DIGEST)
    assert "private" not in str(error.value)


def test_chat_preserves_base_path_and_rejects_non_text(endpoint: Endpoint) -> None:
    url, requests, responses = endpoint
    provider = OpenAICompatibleProvider(base_url=url + "/v1")
    assert provider.complete(model_id="local:v1", prompt="private") == "ok"
    assert requests == ["/v1/chat/completions"]
    responses[requests[0]] = responses[requests[0]].replace(b'"ok"', b"null")
    with pytest.raises(ModelServiceError):
        provider.complete(model_id="local:v1", prompt="private")


def test_embedding_rejects_values_outside_storage_range(endpoint: Endpoint) -> None:
    url, _, responses = endpoint
    responses["/api/embed"] = json.dumps({"model": "local:v1", "embeddings": [[10**400]]}).encode()
    with pytest.raises(ValueError, match="Invalid embedding"):
        OllamaProvider(base_url=url).embed(
            model_id="local:v1", text="private", dimensions=1, checksum="sha256:" + DIGEST
        )


def test_trickling_chat_cannot_extend_tenant_deadline(endpoint: Endpoint) -> None:
    url, requests, _ = endpoint
    provider = OpenAICompatibleProvider(base_url=url + "/slow")
    start = monotonic()
    with model_slot(TenantPolicy(tenant_id="slow", model_timeout_seconds=0.5)), pytest.raises(ModelServiceError):
        provider.complete(model_id="local:v1", prompt="private")
    assert requests == ["/slow/chat/completions"]
    assert monotonic() - start < 2


def test_inventory_and_authorization_share_generation_deadline(endpoint: Endpoint) -> None:
    url, requests, _ = endpoint
    provider = OllamaProvider(base_url=url, timeout_seconds=0.5)
    with pytest.raises(ModelServiceError):
        provider.complete(
            model_id="local:v1", prompt="private", checksum="sha256:" + DIGEST, authorize=lambda: sleep(0.55)
        )
    assert requests == ["/api/tags"]
