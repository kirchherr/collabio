"""Loopback-only read retry experiment for the offline runtime image, via python -."""

import json
import os
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

from suite.storage.s3_sdk_client import build_boto3_s3_compatible_client
from suite.storage.source_object_storage import SourceObjectStorageError


def exercise(permanent: bool) -> None:
    attempts = 0

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            pass

        def do_GET(self) -> None:
            nonlocal attempts
            attempts += 1
            unavailable = permanent or attempts == 1
            body = b"<Error><Code>ServiceUnavailable</Code></Error>" if unavailable else b"recovered"
            self.send_response(503 if unavailable else 200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            client = build_boto3_s3_compatible_client(
                endpoint_url=f"http://127.0.0.1:{server.server_port}",
                access_key_id="synthetic",
                secret_access_key="synthetic",
            )
            start = time.perf_counter()
            try:
                body = client.get_object(bucket_id="drill", object_key="probe", object_version_id="v1")
            except SourceObjectStorageError:
                success = False
            else:
                assert body == b"recovered"
                success = True
            duration = round((time.perf_counter() - start) * 1000, 2)
        finally:
            server.shutdown()
            thread.join(timeout=5)

    limit = os.environ.get("AWS_MAX_ATTEMPTS")
    assert attempts >= 1 and not thread.is_alive()
    if limit is not None:
        assert attempts == (int(limit) if permanent else min(2, int(limit)))
    assert success == (not permanent and limit != "1")
    print(
        json.dumps(
            {
                "mode": os.environ.get("AWS_RETRY_MODE", "default"),
                "limit": limit,
                "permanent": permanent,
                "attempts": attempts,
                "success": success,
                "elapsed_ms": duration,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    if not __debug__ or os.environ.get("AWS_MAX_ATTEMPTS") not in {None, "1", "2"}:
        raise RuntimeError("Unexpected rehearsal configuration")
    exercise(permanent=True)
    exercise(permanent=False)
