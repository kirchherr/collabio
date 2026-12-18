"""Authoritative latest-version ACL checks shared by direct inference and persistent RAG."""

import psycopg

from suite.ai_control_plane.models import DataClass, UserContext
from suite.ai_control_plane.policy import PolicyViolation

READABLE_LATEST = """
WITH latest AS (
    SELECT DISTINCT ON (object_id) * FROM collabio.source_object_metadata
    WHERE tenant_id = %(tenant_id)s AND object_id = ANY(%(object_ids)s::text[])
    ORDER BY object_id, persisted_at_utc DESC, version_id DESC
)
SELECT DISTINCT ON (s.object_id) s.* FROM latest AS s
JOIN collabio.tenant_principals AS p ON p.tenant_id=s.tenant_id AND p.user_id=%(user_id)s
JOIN collabio.tenant_principal_memberships AS tm ON tm.tenant_id=p.tenant_id
  AND tm.issuer=p.issuer AND tm.subject=p.subject
JOIN collabio.object_acl_entries AS a ON a.tenant_id=s.tenant_id AND a.object_id=s.object_id
  AND a.object_type=s.object_type AND a.acl_version=s.acl_version
WHERE p.status='active' AND tm.status='active' AND a.status='active'
  AND a.permission IN ('read','write','admin') AND (a.expires_at_utc IS NULL OR a.expires_at_utc>now())
  AND NOT EXISTS (SELECT 1 FROM collabio.object_acl_entries newer WHERE newer.tenant_id=s.tenant_id
    AND newer.object_id=s.object_id AND newer.object_type=s.object_type
    AND newer.acl_version>s.acl_version)
  AND NOT EXISTS (SELECT 1 FROM collabio.abac_policy_bindings b
    WHERE b.tenant_id=s.tenant_id AND b.status='active')
  AND (
    (a.acl_subject_type='user' AND a.acl_subject_id=p.user_id)
    OR (a.acl_subject_type='role' AND a.acl_subject_id=ANY(%(roles)s::text[]) AND EXISTS (
      SELECT 1 FROM collabio.tenant_principal_role_assignments r
      JOIN collabio.tenant_roles tr USING (tenant_id,role_id)
      WHERE r.tenant_id=p.tenant_id AND r.issuer=p.issuer AND r.subject=p.subject
        AND r.role_id=a.acl_subject_id AND r.status='active' AND tr.status='active'))
    OR (a.acl_subject_type='group' AND EXISTS (
      SELECT 1 FROM collabio.tenant_principal_group_memberships g
      JOIN collabio.tenant_groups tg USING (tenant_id,group_id)
      WHERE g.tenant_id=p.tenant_id AND g.issuer=p.issuer AND g.subject=p.subject
        AND g.group_id=a.acl_subject_id AND g.status='active' AND tg.status='active'))
  )
"""

SourceBindings = dict[str, tuple[str, int, str, DataClass]]


def direct_source_bindings(dsn: str, user: UserContext, ids: list[str]) -> SourceBindings:
    with psycopg.connect(dsn) as conn:
        conn.execute("SELECT set_config('app.tenant_id', %s, true)", (user.tenant_id,))
        rows = conn.execute(
            "SELECT object_id, version_id, acl_version, manifest_hash, classification FROM ("
            + READABLE_LATEST
            + ") readable WHERE lifecycle_state IN ('working','saved_version') AND legal_hold_state='none'",
            {"tenant_id": user.tenant_id, "user_id": user.user_id, "roles": sorted(user.role_ids), "object_ids": ids},
        ).fetchall()
    if len(rows) != len(ids) or set(ids) != {row[0] for row in rows} or not set(ids) <= user.readable_object_ids:
        raise PolicyViolation("User cannot read one or more requested sources")
    return {oid: (version, acl, manifest, DataClass(cls)) for oid, version, acl, manifest, cls in rows}
