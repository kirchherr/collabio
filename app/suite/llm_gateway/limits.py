"""One shared admission counter per tenant in this worker, across all gateway instances."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from threading import Lock
from time import monotonic

from suite.ai_control_plane.models import TenantPolicy
from suite.llm_gateway.errors import ModelCapacityError

_active: dict[str, int] = {}
_lock = Lock()
_deadline: ContextVar[float | None] = ContextVar("model_deadline", default=None)


def model_deadline(timeout: float) -> float:
    deadline = monotonic() + timeout
    outer = _deadline.get()
    return deadline if outer is None else min(outer, deadline)


@contextmanager
def model_slot(policy: TenantPolicy) -> Iterator[None]:
    tenant = policy.tenant_id
    with _lock:
        used = _active.get(tenant, 0)
        if used >= policy.max_parallel_model_calls:
            raise ModelCapacityError("Model capacity reached")
        _active[tenant] = used + 1
    token = _deadline.set(model_deadline(policy.model_timeout_seconds))
    try:
        yield
    finally:
        _deadline.reset(token)
        with _lock:
            _active[tenant] -= 1
            if not _active[tenant]:
                del _active[tenant]
