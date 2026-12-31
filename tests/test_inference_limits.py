from contextlib import ExitStack
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from main import app
from suite.ai_control_plane.models import DataClass, TenantPolicy
from suite.llm_gateway.errors import ModelCapacityError
from suite.llm_gateway.limits import model_slot
from suite.platform.tenant_policies import InMemoryTenantPolicyRepository
from suite.storage.source_objects import SourceLifecycleState

HEADERS = {
    "X-Tenant-Id": "tenant-demo",
    "X-User-Id": "user-demo",
    "X-Role-Ids": "knowledge-worker",
    "X-Readable-Object-Ids": "doc-1,mail-1",
}
URL = "/v1/ai/inference"
BODY = {"input_text": "private", "source_object_ids": ["mail-1"], "data_classes": ["internal"]}


def test_direct_prompt_cannot_downgrade_mail(monkeypatch: pytest.MonkeyPatch) -> None:
    repository = InMemoryTenantPolicyRepository.default()
    repository.get("tenant-demo").allowed_data_classes = {DataClass.INTERNAL}
    monkeypatch.setattr(app.state, "tenant_policy_repository", repository)
    with TestClient(app) as client:
        assert client.post(URL, headers=HEADERS, json={**BODY, "source_object_ids": ["doc-1"]}).status_code == 200
        assert client.post(URL, headers=HEADERS, json=BODY).status_code == 403
        assert client.post(URL, headers=HEADERS, json={**BODY, "source_object_ids": ["doc-other"]}).status_code == 403


def test_direct_prompt_rechecks_lifecycle_before_dispatch() -> None:
    repo = app.state.workspace_source_object_repository
    record = repo.latest(tenant_id="tenant-demo", object_id="mail-1")
    changed = record.model_copy(deep=True)
    changed.metadata.lifecycle_state = SourceLifecycleState.RESTRICTED
    with TestClient(app) as client, patch.object(repo, "latest", side_effect=[record, changed]) as latest:
        result = client.post(URL, headers=HEADERS, json=BODY)
        assert result.status_code == 403
        assert latest.call_count == 2


def test_model_admission_crosses_threads_and_recovers_after_exception() -> None:
    policy = InMemoryTenantPolicyRepository.default().get("tenant-demo")
    with TestClient(app) as client:
        with ExitStack() as stack:
            for _ in range(policy.max_parallel_model_calls):
                stack.enter_context(model_slot(policy))
            response = client.post(URL, headers=HEADERS, json=BODY)
            assert response.status_code == 429
            assert response.headers["retry-after"] == "1"
            with model_slot(TenantPolicy(tenant_id="other")), pytest.raises(ModelCapacityError), model_slot(policy):
                pytest.fail("over-capacity request entered")
        assert client.post(URL, headers=HEADERS, json=BODY).status_code == 200
    single = TenantPolicy(tenant_id="single", max_parallel_model_calls=1)
    with pytest.raises(RuntimeError), model_slot(single):
        raise RuntimeError
    with model_slot(single):
        pass
