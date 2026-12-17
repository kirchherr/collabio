"""Run with the runtime image's Python, from /workspace, without repository mounts."""

import os
from pathlib import Path

import psycopg

import main
from suite.ai_control_plane.models import UserContext
from suite.kms.adapter import load_kms_adapter_policy
from suite.platform.legacy_sql_server_metadata import DEFAULT_CONNECTOR_POLICY_PATH, load_legacy_sql_connector_policy
from suite.platform.module_family_backlog import load_module_implementation_contract
from suite.platform.production_continuity_read_model import (
    ProductionContinuityGateState,
    build_production_continuity_gate_status_from_environment,
)
from suite.storage.adapter_policy import load_storage_adapter_policy
from suite.storage.retention import load_retention_manifest_policy

assert os.geteuid() == 10001
assert psycopg.pq.__impl__ == "python"
assert psycopg.pq.version() == 180007
loaded = Path("/proc/self/maps").read_text()
assert "/usr/lib/libpq.so." in loaded and "psycopg_binary.libs/" not in loaded
assert main.app is not None
load_kms_adapter_policy(Path("docs/kms_adapter_policy.json"))
load_storage_adapter_policy(Path("docs/storage_adapter_policy.json"))
load_retention_manifest_policy(Path("docs/retention_manifest_policy.json"))
load_legacy_sql_connector_policy(DEFAULT_CONNECTOR_POLICY_PATH)
load_module_implementation_contract()
status = build_production_continuity_gate_status_from_environment(
    user_context=UserContext(tenant_id="smoke", user_id="smoke", role_ids={"security-admin"}),
)
assert status.state == ProductionContinuityGateState.MISSING
assert not status.runtime_enablement_allowed
assert not status.pilot_traffic_allowed
