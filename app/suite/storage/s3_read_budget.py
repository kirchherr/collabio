"""Caller deadline for optional interactive workspace reads, including DNS and SDK backoff."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar
from threading import BoundedSemaphore
from time import monotonic

from suite.storage.source_object_storage import SourceObjectStorageError

READ_SECONDS = 5.0
MAX_IN_FLIGHT = 16
_workers = ThreadPoolExecutor(max_workers=MAX_IN_FLIGHT, thread_name_prefix="s3-read")
_slots = BoundedSemaphore(MAX_IN_FLIGHT)
_deadline: ContextVar[float | None] = ContextVar("s3_read_deadline", default=None)


def has_read_deadline() -> bool:
    return _deadline.get() is not None


def check_read_deadline(**_kwargs: object) -> None:
    deadline = _deadline.get()
    if deadline is not None and monotonic() >= deadline:
        raise SourceObjectStorageError("S3 read deadline exceeded")


def bounded_read(read: Callable[[], bytes]) -> bytes:
    deadline = monotonic() + READ_SECONDS

    def run() -> bytes:
        token = _deadline.set(deadline)
        try:
            check_read_deadline()
            result = read()
            check_read_deadline()
            return result
        finally:
            _deadline.reset(token)

    # A running DNS lookup or socket read cannot be cancelled by Future.cancel().
    # Retain its slot until the worker actually exits. Never queue more work on overload.
    if not _slots.acquire(blocking=False):
        raise SourceObjectStorageError("S3 read capacity exhausted")
    try:
        future = _workers.submit(run)
    except RuntimeError as exc:
        _slots.release()
        raise SourceObjectStorageError("S3 read worker unavailable") from exc
    future.add_done_callback(lambda _: _slots.release())
    try:
        return future.result(timeout=max(0.0, deadline - monotonic()))
    except TimeoutError:
        raise SourceObjectStorageError("S3 read deadline exceeded") from None
