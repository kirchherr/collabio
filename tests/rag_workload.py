"""Opt-in dev001 measurements using the signed, synthetic persistent RAG fixture."""

import json
import math
import socket
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from threading import Thread

import httpx
import uvicorn
from fastapi import FastAPI

from suite.rag.models import RagQuery


def measure(operation: Callable[[], None], samples: int, concurrency: int) -> dict[str, int | float]:
    def run(_: int) -> float:
        start = time.perf_counter()
        operation()
        return (time.perf_counter() - start) * 1000

    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        timings = sorted(pool.map(run, range(samples)))
    return {
        "samples": samples,
        "concurrency": concurrency,
        "errors": 0,
        "p50_ms": round(timings[math.ceil(samples * 0.50) - 1], 2),
        "p95_ms": round(timings[math.ceil(samples * 0.95) - 1], 2),
        "p99_ms": round(timings[math.ceil(samples * 0.99) - 1], 2),
    }


def run_workload(
    app: FastAPI, headers: dict[str, str], question: str, expected_source: dict[str, object], tenant: str
) -> None:
    config = uvicorn.Config(app, lifespan="off", ws="none", log_level="error", access_log=False)
    server = uvicorn.Server(config)
    pipeline = app.state.rag_pipeline
    principal = app.state.principal_resolver.resolve_authorization_header(headers["Authorization"])
    policy = app.state.tenant_policy_repository.get(tenant)
    query = RagQuery(question=question, top_k=1)

    def search() -> None:
        candidates = pipeline.candidates(query, principal, policy)
        assert len(candidates) == 1
        chunk = pipeline.chunk_repository.get_authorized_chunk(user_context=principal, candidate=candidates[0])
        assert chunk and (
            chunk.metadata.source_object_id,
            chunk.metadata.source_version_id,
            chunk.metadata.chunk_id,
        ) == (expected_source["object_id"], expected_source["version_id"], expected_source["chunk_id"])

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 15
            while not server.started and thread.is_alive() and time.monotonic() < deadline:
                time.sleep(0.02)
            assert server.started
            with httpx.Client(
                base_url=f"http://127.0.0.1:{sock.getsockname()[1]}", headers=headers, timeout=30, trust_env=False
            ) as client:

                def modules() -> None:
                    response = client.get("/v1/platform/modules")
                    response.raise_for_status()
                    assert response.json()["tenant_id"] == tenant

                def answer() -> None:
                    response = client.post("/v1/rag/query", json=query.model_dump())
                    response.raise_for_status()
                    assert response.json()["sources"] == [expected_source]

                for name, operation in (
                    ("module_discovery_http", modules),
                    ("authorized_search", search),
                    ("rag_http_synthetic_models", answer),
                ):
                    operation()
                    print("RAG_WORKLOAD", json.dumps({"operation": name, **measure(operation, 100, 4)}))
                begin = time.perf_counter()
                chain = app.state.audit_logger.verify_tenant(tenant)
                assert chain.ok
                print(
                    "RAG_WORKLOAD",
                    json.dumps(
                        {
                            "operation": "tenant_audit_chain",
                            "events": chain.verified_events,
                            "elapsed_ms": round((time.perf_counter() - begin) * 1000, 2),
                        }
                    ),
                )
        finally:
            server.should_exit = True
            thread.join(timeout=30)
            assert not thread.is_alive()
