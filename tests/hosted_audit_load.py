"""Opt-in two-tenant audit load for a disposable Compose postgres-test only."""

import json
import os
import time
from itertools import count
from uuid import uuid4

from rag_workload import measure
from suite.ai_control_plane.audit import PgAuditLogger, verify_audit_chain
from suite.ai_control_plane.models import UserContext
from suite.persistence.migrator import apply_migrations


def test_concurrent_audit_chains() -> None:
    owner = os.environ["SUITE_MIGRATION_DATABASE_DSN"]
    writer = os.environ["SUITE_AUDIT_DATABASE_DSN"]
    if (
        owner != "postgresql://collabio_owner:collabio_owner@postgres-test:5432/collabio_test"
        or writer != "postgresql://collabio_audit_writer:collabio_audit_writer@postgres-test:5432/collabio_test"
    ):
        raise RuntimeError("Only the disposable Compose test database is supported")
    apply_migrations(owner)
    tenants = [f"drill-{uuid4().hex}" for _ in range(2)]
    tickets = count()
    samples = 2000

    def append() -> None:
        ticket = next(tickets)
        actor = UserContext(tenant_id=tenants[ticket % 2], user_id="synthetic-writer")
        PgAuditLogger(database_dsn=writer).record(
            user_context=actor, event_type="drill.write", metadata={"ticket": ticket}
        )

    start = time.perf_counter()
    result = measure(append, samples, 8)
    result["total_ms"] = round((time.perf_counter() - start) * 1000, 2)
    print("AUDIT_APPEND", json.dumps(result))
    for index, tenant in enumerate(tenants):
        reader = PgAuditLogger(database_dsn=writer)
        start = time.perf_counter()
        chain = reader.verify_tenant(tenant)
        elapsed = round((time.perf_counter() - start) * 1000, 2)
        assert chain.ok and chain.verified_events == samples // 2
        events = reader.events_for_tenant(tenant)
        assert all(event.tenant_id == tenant for event in events)
        assert sorted(event.metadata["ticket"] for event in events) == list(range(index, samples, 2))
        gap = len(events) // 2
        broken = verify_audit_chain(events[:gap] + events[gap + 1 :])
        assert not broken.ok and broken.verified_events == gap
        print("AUDIT_VERIFY", json.dumps({"events": len(events), "elapsed_ms": elapsed, "gap_detected": True}))
