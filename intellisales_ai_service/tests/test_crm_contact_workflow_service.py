import asyncio

import pytest

from app.schemas.crm_contact_workflow import CrmContactCreateConfirmRequest
from app.schemas.crm_workflow import CrmCandidate
from app.services.crm_contact_workflow_service import CrmContactWorkflowService


class FakeJavaCrmContactClient:
    """Test double for Java CRM contact writes."""

    def __init__(self) -> None:
        self.payloads: list[dict] = []

    async def create_contact(self, payload: dict) -> dict:
        self.payloads.append(payload)
        return {"code": 0, "data": {"id": "contact-001"}, "meta": {"success": True}}


class FakeContactMetadataService:
    """Metadata cache used to validate frontend option IDs."""

    def get_all(self) -> dict:
        return {
            "refreshedAt": "2026-05-15T10:00:00",
            "groups": {
                "contact_type": {"items": [{"id": "type-main", "label": "主要联系人"}]},
                "contact_org_role": {"items": [{"id": "role-member", "label": "公司成员"}]},
                "owners": {"items": [{"id": "user-dengyuan", "label": "邓媛"}]},
                "title": {"items": [{"id": "title-mr", "label": "先生"}]},
                "region_tree": {"items": [{"id": "region-cd", "label": "成都"}]},
                "org_departments": {"items": [{"id": "dept-sw", "label": "西南片区"}]},
                "lead_orgs": {"items": [{"id": "org-main", "label": "绵阳中创慧科科技有限公司"}]},
            },
        }


class FakeStaleOwnerMetadataService:
    """Metadata cache whose owner option still contains an old short user ID."""

    def get_all(self) -> dict:
        return {
            "refreshedAt": "2026-05-15T10:00:00",
            "groups": {
                "contact_type": {"items": [{"id": "type-main", "label": "Main"}]},
                "contact_org_role": {"items": [{"id": "role-member", "label": "Member"}]},
                "owners": {"items": [{"id": "307", "label": "Deng Yuan"}]},
                "org_departments": {"items": [{"id": "old-dept", "label": "Old Dept"}]},
                "lead_orgs": {"items": [{"id": "old-org", "label": "Old Org"}]},
            },
        }


class FakeCurrentUserService:
    async def get_current_user(self) -> dict:
        return {
            "userId": "1923203345848819712",
            "userName": "Deng Yuan",
            "deptId": "1924355654312026112",
            "deptName": "Southwest",
            "orgId": "1111ok5499d5403f924249dbf035b188",
            "orgName": "Main Org",
        }


class FakeCustomerResolutionRepository:
    """Test double for resolving customer names to CRM customer records."""

    def __init__(self, candidates: list[CrmCandidate]) -> None:
        self.candidates = candidates
        self.names: list[str | None] = []

    def resolve_customer(self, hint, limit: int = 10) -> list[CrmCandidate]:
        self.names.append(hint.name)
        return self.candidates[:limit]


class FakePermissionCustomerResolver:
    """Test double for Java CRM permission-scoped customer resolution."""

    def __init__(self, candidates: list[CrmCandidate]) -> None:
        self.candidates = candidates
        self.names: list[str | None] = []

    async def resolve_customer(self, hint, limit: int = 10) -> list[CrmCandidate]:
        self.names.append(hint.name)
        return self.candidates[:limit]


@pytest.mark.asyncio
async def test_confirm_create_contact_posts_validated_payload_to_java_crm() -> None:
    java_client = FakeJavaCrmContactClient()
    service = CrmContactWorkflowService(
        java_client,
        metadata_service=FakeContactMetadataService(),
    )

    result = await service.confirm_create_contact(
        CrmContactCreateConfirmRequest(
            workflowId="wf-contact-1",
            idempotencyKey="idem-contact-1",
            metadataVersion="2026-05-15T10:00:00",
            fields={
                "customerId": "customer-001",
                "customerName": "正西智能",
                "type": "type-main",
                "name": "陈总",
                "phone": "13800138000",
                "role": "role-member",
                "userId": "user-dengyuan",
                "userName": "邓媛",
                "deptId": "dept-sw",
                "deptName": "西南片区",
                "orgId": "org-main",
                "orgName": "绵阳中创慧科科技有限公司",
                "tel": "028-12345678",
                "email": "chen@example.com",
                "department": "采购部",
                "job": "采购负责人",
                "title": "title-mr",
                "area": "region-cd",
                "address": "高新区天府大道",
                "remark": "负责 ERP 采购",
            },
        )
    )

    assert result.contact_id == "contact-001"
    assert result.customer_id == "customer-001"
    assert result.contact_name == "陈总"
    assert len(java_client.payloads) == 1
    java_payload = java_client.payloads[0]
    assert java_payload["customerId"] == "customer-001"
    assert java_payload["customerName"] == "正西智能"
    assert java_payload["type"] == "type-main"
    assert java_payload["name"] == "陈总"
    assert java_payload["cellphoneNo"] == "13800138000"
    assert java_payload["companyOrgRole"] == "role-member"
    assert java_payload["owner"] == "user-dengyuan"
    assert java_payload["ownerName"] == "邓媛"
    assert java_payload["deptId"] == "dept-sw"
    assert java_payload["deptName"] == "西南片区"
    assert java_payload["contactOrgId"] == "org-main"
    assert java_payload["contactOrgName"] == "绵阳中创慧科科技有限公司"
    assert java_payload["telephone"] == "028-12345678"
    assert java_payload["emailAddr"] == "chen@example.com"
    assert java_payload["department"] == "采购部"
    assert java_payload["position"] == "采购负责人"
    assert java_payload["title"] == "title-mr"
    assert java_payload["area"] == "region-cd"
    assert java_payload["detailAddress"] == "高新区天府大道"
    assert java_payload["postalCode"] is None
    assert java_payload["remark"] == "负责 ERP 采购"


def test_build_contact_payload_posts_original_crm_field_names() -> None:
    service = CrmContactWorkflowService(
        FakeJavaCrmContactClient(),
        metadata_service=FakeContactMetadataService(),
    )

    payload = service._build_java_payload(
        {
            "customerId": "customer-001",
            "customerName": "Visible Customer",
            "type": "type-main",
            "name": "Contact A",
            "phone": "13800138000",
            "role": "role-member",
            "userId": "user-dengyuan",
            "userName": "Deng Yuan",
            "deptId": "dept-sw",
            "deptName": "Sales Dept",
            "orgId": "org-main",
            "orgName": "Main Org",
            "tel": "028-12345678",
            "email": "contact@example.com",
            "job": "Purchasing Manager",
            "address": "No. 1 Road",
        }
    )
    assert payload["companyOrgRole"] == "role-member"
    assert payload["contactOrgId"] == "org-main"
    assert payload["contactOrgName"] == "Main Org"
    assert payload["position"] == "Purchasing Manager"
    assert payload["telephone"] == "028-12345678"
    assert payload["emailAddr"] == "contact@example.com"
    assert payload["detailAddress"] == "No. 1 Road"
    expected_frontend_keys = {
        "area",
        "birthday",
        "cellphoneNo",
        "companyName",
        "companyOrgRole",
        "contactOrgId",
        "contactOrgName",
        "customerId",
        "customerName",
        "department",
        "deptId",
        "deptName",
        "detailAddress",
        "directSupervisor",
        "education",
        "emailAddr",
        "expertiseArea",
        "familySituation",
        "graduationDate",
        "hobby",
        "implicitDemand",
        "invisibleDemand",
        "marriage",
        "name",
        "nativePlace",
        "owner",
        "ownerName",
        "position",
        "postalCode",
        "previousResume",
        "remark",
        "school",
        "smoke",
        "socialRelation",
        "talkStyle",
        "telephone",
        "title",
        "type",
        "uniqueCode",
        "wine",
    }
    assert expected_frontend_keys <= payload.keys()
    assert payload["uniqueCode"] is None
    assert payload["birthday"] is None


@pytest.mark.asyncio
async def test_confirm_create_contact_resolves_customer_name_when_id_missing() -> None:
    java_client = FakeJavaCrmContactClient()
    resolution_repository = FakeCustomerResolutionRepository(
        [
            CrmCandidate(
                id="customer-001",
                name="正西智能",
                confidence=0.92,
                matchedBy=["name_exact"],
            )
        ]
    )
    service = CrmContactWorkflowService(
        java_client,
        metadata_service=FakeContactMetadataService(),
        customer_resolution_repository=resolution_repository,
    )

    result = await service.confirm_create_contact(
        CrmContactCreateConfirmRequest(
            metadataVersion="2026-05-15T10:00:00",
            fields={
                "customerName": "正西智能",
                "type": "type-main",
                "name": "李明",
                "phone": "13900001122",
                "role": "role-member",
                "userId": "user-dengyuan",
                "deptId": "dept-sw",
                "orgId": "org-main",
            },
        )
    )

    assert resolution_repository.names == ["正西智能"]
    assert result.customer_id == "customer-001"
    assert result.customer_name == "正西智能"
    assert java_client.payloads[0]["customerId"] == "customer-001"
    assert java_client.payloads[0]["customerName"] == "正西智能"
    assert java_client.payloads[0]["cellphoneNo"] == "13900001122"
    assert java_client.payloads[0]["owner"] == "user-dengyuan"


def test_confirm_create_contact_prefers_permission_customer_resolver() -> None:
    java_client = FakeJavaCrmContactClient()
    database_repository = FakeCustomerResolutionRepository(
        [CrmCandidate(id="db-customer-001", name="正西智能", confidence=0.92)]
    )
    permission_resolver = FakePermissionCustomerResolver(
        [CrmCandidate(id="permission-customer-001", name="权限客户", confidence=0.92)]
    )
    service = CrmContactWorkflowService(
        java_client,
        metadata_service=FakeContactMetadataService(),
        customer_resolution_repository=database_repository,
        permission_customer_resolver=permission_resolver,
    )

    result = asyncio.run(service.confirm_create_contact(
        CrmContactCreateConfirmRequest(
            metadataVersion="2026-05-15T10:00:00",
            fields={
                "customerName": "权限客户",
                "type": "type-main",
                "name": "李明",
                "phone": "13900001122",
                "role": "role-member",
                "userId": "user-dengyuan",
                "deptId": "dept-sw",
                "orgId": "org-main",
            },
        )
    ))

    assert permission_resolver.names == ["权限客户"]
    assert database_repository.names == []
    assert result.customer_id == "permission-customer-001"
    assert java_client.payloads[0]["customerId"] == "permission-customer-001"


@pytest.mark.asyncio
async def test_confirm_create_contact_requires_customer_selection_when_name_not_resolved() -> None:
    java_client = FakeJavaCrmContactClient()
    service = CrmContactWorkflowService(
        java_client,
        metadata_service=FakeContactMetadataService(),
        customer_resolution_repository=FakeCustomerResolutionRepository([]),
    )

    with pytest.raises(ValueError, match="没找到客户"):
        await service.confirm_create_contact(
            CrmContactCreateConfirmRequest(
                metadataVersion="2026-05-15T10:00:00",
                fields={
                    "customerName": "不存在客户",
                    "type": "type-main",
                    "name": "李明",
                    "phone": "13900001122",
                    "role": "role-member",
                    "userId": "user-dengyuan",
                    "deptId": "dept-sw",
                    "orgId": "org-main",
                },
            )
        )

    assert java_client.payloads == []


def test_confirm_create_contact_accepts_current_user_when_cached_owner_options_are_stale() -> None:
    java_client = FakeJavaCrmContactClient()
    service = CrmContactWorkflowService(
        java_client,
        metadata_service=FakeStaleOwnerMetadataService(),
        current_user_service=FakeCurrentUserService(),
    )

    result = asyncio.run(
        service.confirm_create_contact(
            CrmContactCreateConfirmRequest(
                metadataVersion="2026-05-15T10:00:00",
                fields={
                    "customerId": "1980099483956252672",
                    "customerName": "Customer A",
                    "type": "type-main",
                    "name": "Contact A",
                    "phone": "12311111111",
                    "role": "role-member",
                    "userId": "1923203345848819712",
                    "userName": "Deng Yuan",
                    "deptId": "1924355654312026112",
                    "deptName": "Southwest",
                    "orgId": "1111ok5499d5403f924249dbf035b188",
                    "orgName": "Main Org",
                },
            )
        )
    )

    assert result.contact_id == "contact-001"
    assert java_client.payloads[0]["owner"] == "1923203345848819712"
    assert java_client.payloads[0]["deptId"] == "1924355654312026112"
    assert java_client.payloads[0]["contactOrgId"] == "1111ok5499d5403f924249dbf035b188"


@pytest.mark.asyncio
async def test_confirm_create_contact_requires_customer_selection_for_ambiguous_name() -> None:
    java_client = FakeJavaCrmContactClient()
    service = CrmContactWorkflowService(
        java_client,
        metadata_service=FakeContactMetadataService(),
        customer_resolution_repository=FakeCustomerResolutionRepository(
            [
                CrmCandidate(id="customer-001", name="正西智能", confidence=0.68),
                CrmCandidate(id="customer-002", name="正西智能科技", confidence=0.68),
            ]
        ),
    )

    with pytest.raises(ValueError, match="找到多个可能客户"):
        await service.confirm_create_contact(
            CrmContactCreateConfirmRequest(
                metadataVersion="2026-05-15T10:00:00",
                fields={
                    "customerName": "正西智能",
                    "type": "type-main",
                    "name": "李明",
                    "phone": "13900001122",
                    "role": "role-member",
                    "userId": "user-dengyuan",
                    "deptId": "dept-sw",
                    "orgId": "org-main",
                },
            )
        )

    assert java_client.payloads == []


@pytest.mark.asyncio
async def test_confirm_create_contact_requires_core_fields() -> None:
    service = CrmContactWorkflowService(
        FakeJavaCrmContactClient(),
        metadata_service=FakeContactMetadataService(),
    )

    with pytest.raises(ValueError, match="客户"):
        await service.confirm_create_contact(
            CrmContactCreateConfirmRequest(
                metadataVersion="2026-05-15T10:00:00",
                fields={
                    "name": "陈总",
                    "phone": "13800138000",
                    "type": "type-main",
                    "role": "role-member",
                },
            )
        )


@pytest.mark.asyncio
async def test_confirm_create_contact_rejects_invalid_option_id() -> None:
    service = CrmContactWorkflowService(
        FakeJavaCrmContactClient(),
        metadata_service=FakeContactMetadataService(),
    )

    with pytest.raises(ValueError, match="联系人类型"):
        await service.confirm_create_contact(
            CrmContactCreateConfirmRequest(
                metadataVersion="2026-05-15T10:00:00",
                fields={
                    "customerId": "customer-001",
                    "customerName": "正西智能",
                    "type": "invalid-type",
                    "name": "陈总",
                    "phone": "13800138000",
                    "role": "role-member",
                    "userId": "user-dengyuan",
                    "deptId": "dept-sw",
                    "orgId": "org-main",
                },
            )
        )


@pytest.mark.asyncio
async def test_confirm_create_contact_rejects_invalid_owner_id() -> None:
    service = CrmContactWorkflowService(
        FakeJavaCrmContactClient(),
        metadata_service=FakeContactMetadataService(),
    )

    with pytest.raises(ValueError, match="所有人"):
        await service.confirm_create_contact(
            CrmContactCreateConfirmRequest(
                metadataVersion="2026-05-15T10:00:00",
                fields={
                    "customerId": "customer-001",
                    "customerName": "正西智能",
                    "type": "type-main",
                    "name": "陈总",
                    "phone": "13800138000",
                    "role": "role-member",
                    "userId": "unknown-user",
                    "deptId": "dept-sw",
                    "orgId": "org-main",
                },
            )
        )
