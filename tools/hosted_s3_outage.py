"""Loopback-only read retry experiment for the offline runtime image, via python -."""

import json
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from suite.storage.s3_read_budget import bounded_read
from suite.storage.s3_sdk_client import build_boto3_s3_compatible_client
from suite.storage.source_object_storage import SourceObjectStorageError


def exercise(scenario: str, *, interactive: bool) -> None:
    attempts = 0
    requested_versions = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            pass

        def do_GET(self) -> None:
            nonlocal attempts
            attempts += 1
            requested_versions.append(parse_qs(urlsplit(self.path).query).get("versionId"))
            if scenario == "headers":
                time.sleep(3)
                return
            unavailable = scenario == "permanent" or (scenario == "transient" and attempts == 1)
            body = b"<Error><Code>ServiceUnavailable</Code></Error>" if unavailable else b"recovered"
            self.send_response(403 if scenario == "denied" else 503 if unavailable else 200)
            self.send_header("x-amz-version-id", "v1")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if scenario == "body":
                self.wfile.write(body[:1])
                time.sleep(3)
                return
            if scenario == "truncated":
                self.wfile.write(body[:1])
                return
            if scenario == "trickle":
                for byte in body:
                    self.wfile.write(bytes([byte]))
                    time.sleep(0.75)
                return
            self.wfile.write(body)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            client = build_boto3_s3_compatible_client(
                endpoint_url=f"http://127.0.0.1:{server.server_port}",
                access_key_id="synthetic",
                secret_access_key="synthetic",
                interactive_reads=interactive,
            )

            def read() -> bytes:
                return client.get_object(bucket_id="drill", object_key="probe", object_version_id="v1")

            start = time.perf_counter()
            try:
                body = bounded_read(read) if interactive else read()
            except SourceObjectStorageError:
                success = False
            else:
                assert body == b"recovered"
                success = True
            duration = round((time.perf_counter() - start) * 1000, 2)
        finally:
            server.shutdown()
            thread.join(timeout=5)

    limit = "2" if interactive else os.environ.get("AWS_MAX_ATTEMPTS")
    assert attempts >= 1 and not thread.is_alive()
    assert requested_versions == [["v1"]] * attempts
    if scenario in {"denied", "body", "truncated", "trickle"}:
        assert attempts == 1
    elif limit is not None:
        assert attempts == int(limit)
    if interactive:
        assert duration < 5500
    if scenario == "trickle":
        assert duration >= 4900
    assert success == (scenario == "transient" and limit != "1")
    print(
        json.dumps(
            {
                "mode": "interactive" if interactive else os.environ.get("AWS_RETRY_MODE", "default"),
                "limit": limit,
                "scenario": scenario,
                "attempts": attempts,
                "success": success,
                "elapsed_ms": duration,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in ([], ["--interactive"]):
        raise RuntimeError("Unexpected rehearsal configuration")
    enabled = "--interactive" in sys.argv
    if not enabled and os.environ.get("AWS_MAX_ATTEMPTS") not in {None, "1", "2"}:
        raise RuntimeError("Unexpected SDK configuration")
    extra = ["headers", "body", "truncated", "denied", "trickle"] if enabled else []
    for case in ["permanent", "transient", *extra]:
        exercise(case, interactive=enabled)
