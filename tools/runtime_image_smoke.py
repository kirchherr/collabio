"""Run with the runtime image's Python, from /workspace, without repository mounts."""

import asyncio
import hashlib
import json
import os
from html.parser import HTMLParser
from pathlib import Path

import httpx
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


class OfficeLinks(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.licenses = False
        self.editor = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "a" and attributes.get("href") == "/office/licenses":
            self.licenses = True
        if tag == "script" and attributes.get("type") == "module":
            src = attributes.get("src") or ""
            if src.partition("?")[0] == "/office/editor.js":
                self.editor = src


async def check_office(client: httpx.AsyncClient, page: Path, assets: Path) -> dict[str, str]:
    """Verify what a signed-out browser receives without logging the response bodies."""
    hashes = {}

    async def verify(path: str, source: Path, media_type: str) -> bytes:
        response = await client.get(path)
        if response.status_code != 200 or response.headers.get("content-type", "").split(";")[0] != media_type:
            raise ValueError(f"Unexpected Office response for {source.name}")
        if not response.content.strip() or response.content != source.read_bytes():
            raise ValueError(f"Office response differs from {source.name}")
        hashes[path.partition("?")[0]] = hashlib.sha256(response.content).hexdigest()
        return response.content

    links = OfficeLinks()
    links.feed((await verify("/office", page, "text/html")).decode())
    links.close()
    if not links.licenses or not links.editor:
        raise ValueError("Missing Office editor or license link")
    await verify(links.editor, assets / "office.bundle.js", "text/javascript")
    await verify("/office/licenses", assets / "THIRD_PARTY_NOTICES.txt", "text/plain")
    for path in ("/office/package-lock.json", "/office/build-inputs.json"):
        if (await client.get(path)).status_code != 404:
            raise ValueError("Office build metadata exposed")
    if (await client.get("/v1/office/documents")).status_code != 401:
        raise ValueError("Unexpected anonymous Office document response")
    return hashes


async def check_runtime() -> None:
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
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://localhost") as client:
        hashes = await check_office(client, Path("app/suite/ui/office/index.html"), Path("/opt/collabio-office"))
    print(json.dumps({"office_sha256": hashes}, sort_keys=True))


if __name__ == "__main__":
    asyncio.run(check_runtime())
