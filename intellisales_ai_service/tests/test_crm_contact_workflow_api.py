from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.api.v1.crm_contact_workflow import get_crm_contact_workflow_service
from app.main import create_app
from app.schemas.crm_contact_workflow import CrmContactCreateConfirmResponse


class FakeCrmContactWorkflowService:
    """API route test double for contact creation."""

    async def confirm_create_contact(self, payload) -> CrmContactCreateConfirmResponse:
        assert payload.fields["name"] == "Contact A"
        assert payload.conversation_id == "conversation-1"
        return CrmContactCreateConfirmResponse(
            contactId="contact-001",
            customerId="customer-001",
            customerName="Customer A",
            contactName="Contact A",
            javaResponse={"meta": {"success": True}},
        )


def test_confirm_contact_create_endpoint() -> None:
    app = create_app()
    app.dependency_overrides[get_crm_contact_workflow_service] = (
        lambda: FakeCrmContactWorkflowService()
    )
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/workflow/contact/create/confirm",
        json={
            "conversationId": "conversation-1",
            "fields": {
                "customerId": "customer-001",
                "customerName": "Customer A",
                "type": "type-main",
                "name": "Contact A",
                "phone": "13800138000",
                "role": "role-member",
                "userId": "user-dengyuan",
                "deptId": "dept-sw",
                "orgId": "org-main",
            },
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["contactId"] == "contact-001"
    assert body["data"]["customerName"] == "Customer A"
    assert body["data"]["contactName"] == "Contact A"


def test_contact_workflow_dependency_injects_current_user_service(monkeypatch) -> None:
    import app.api.v1.crm_contact_workflow as module

    class FakeRedisTokenStore:
        def __init__(self, settings) -> None:
            self.settings = settings

    class FakeJavaCrmClient:
        def __init__(self, settings, token_store) -> None:
            self.settings = settings
            self.token_store = token_store

    class FakeRedisMetadataCache:
        def __init__(self, settings) -> None:
            self.settings = settings

    class FakeMetadataService:
        def __init__(self, **kwargs) -> None:
            self.kwargs = kwargs

    class FakeRepository:
        def __init__(self, session) -> None:
            self.session = session

    class FakePermissionCustomerResolver:
        def __init__(self, java_crm_client) -> None:
            self.java_crm_client = java_crm_client

    class FakeIdempotencyStore:
        def __init__(self, settings) -> None:
            self.settings = settings

    monkeypatch.setattr(
        module,
        "get_settings",
        lambda: SimpleNamespace(
            redis=SimpleNamespace(),
            java_crm=SimpleNamespace(metadata_ttl_seconds=60, token_ttl_seconds=1800),
        ),
    )
    monkeypatch.setattr(module, "RedisTokenStore", FakeRedisTokenStore)
    monkeypatch.setattr(module, "JavaCrmClient", FakeJavaCrmClient)
    monkeypatch.setattr(module, "RedisMetadataCache", FakeRedisMetadataCache)
    monkeypatch.setattr(module, "JavaCrmMetadataCacheService", FakeMetadataService)
    monkeypatch.setattr(module, "CrmMetadataRepository", FakeRepository)
    monkeypatch.setattr(module, "CrmResolutionRepository", FakeRepository)
    monkeypatch.setattr(module, "JavaCrmPermissionCustomerResolver", FakePermissionCustomerResolver)
    monkeypatch.setattr(module, "RedisWorkflowIdempotencyStore", FakeIdempotencyStore)

    service = module.get_crm_contact_workflow_service(session=object())

    assert service.current_user_service is not None
