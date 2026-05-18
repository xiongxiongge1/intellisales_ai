from dataclasses import dataclass
from typing import Any, Callable, Protocol

from sqlalchemy.orm import Session

from app.repositories.crm_customer_mutation_repository import CrmCustomerMutationRepository
from app.repositories.crm_metadata_repository import CrmMetadataRepository
from app.schemas.crm_customer_write import CrmCustomerCreateConfirmRequest, CrmCustomerCreateResult
from app.utils.snowflake_id import SnowflakeIdGenerator


class CustomerIdGenerator(Protocol):
    """ID generator protocol for testability."""

    def next_id(self) -> str:
        ...


class JavaCrmCustomerClient(Protocol):
    """Java CRM customer write client protocol."""

    async def create_customer(self, payload: dict[str, Any]) -> dict[str, Any]:
        ...


@dataclass(slots=True)
class CrmCustomerWriteDefaults:
    owner_id: str
    org_id: str
    dept_id: str
    group_customer_id: str
    create_by: str
    state: str
    audit_state: int


class CrmCustomerWriteService:
    """Confirm and create customers through the original Java CRM API."""

    def __init__(
        self,
        repository: CrmCustomerMutationRepository,
        metadata_repository: CrmMetadataRepository,
        id_generator: CustomerIdGenerator,
        defaults: CrmCustomerWriteDefaults,
        transaction_session: Session | None = None,
        lead_metadata_service: Any | None = None,
        java_crm_client: JavaCrmCustomerClient | None = None,
    ) -> None:
        self.repository = repository
        self.metadata_repository = metadata_repository
        self.id_generator = id_generator
        self.defaults = defaults
        self.transaction_session = transaction_session
        self.lead_metadata_service = lead_metadata_service
        self.java_crm_client = java_crm_client

    async def confirm_customer_create(
        self,
        request: CrmCustomerCreateConfirmRequest,
    ) -> CrmCustomerCreateResult:
        fields = request.fields
        customer_name = (fields.customer_name or "").strip()
        if not customer_name:
            raise ValueError("客户名称不能为空，请先补全客户名称后再确认新增。")

        customer_type_id = self._require_valid_frontend_option(
            fields.customer_type_id,
            "客户类型",
            ("customer_type",),
            fallback=self.metadata_repository.get_customer_type,
        )
        category_id = self._require_valid_frontend_option(
            fields.category_id,
            "客户分类",
            ("customer_category",),
            fallback=self.metadata_repository.get_customer_category,
        )
        customer_area = self._require_valid_frontend_option(
            fields.customer_area,
            "客户区域",
            ("customer_area", "region_tree", "area"),
        )
        industry = self._require_valid_frontend_option(fields.industry, "行业", ("industry",))
        property_value = self._require_valid_frontend_option(
            fields.property,
            "客户性质",
            ("customer_property", "customer_prop", "property"),
        )
        group_customer_id = self._require_valid_frontend_option(
            fields.group_customer_id or request.group_customer_id,
            "所属公海/客户组",
            ("customer_groups",),
            fallback=lambda value: self.metadata_repository.customer_group_exists(value),
        )
        dept_id = self._require_valid_frontend_option(
            fields.dept_id or request.dept_id,
            "客户所属部门",
            ("org_departments",),
        )
        customer_org = self._require_valid_frontend_option(
            fields.customer_org or request.org_id,
            "客户所属组织",
            ("lead_orgs", "orgs"),
        )
        positioning = self._require_valid_frontend_option(
            fields.positioning,
            "客户定位",
            ("customer_positioning", "positioning"),
        )
        customer_rating = self._require_field(
            fields.customer_rating or fields.customer_level,
            "客户评级",
        )

        if self.java_crm_client is None:
            raise ValueError("Java CRM 客户新增接口未配置，不能返回本地假成功。")

        java_payload = self._build_java_customer_payload(
            request=request,
            customer_name=customer_name,
            customer_type_id=customer_type_id,
            category_id=category_id,
            customer_area=customer_area,
            industry=industry,
            property_value=property_value,
            group_customer_id=group_customer_id,
            dept_id=dept_id,
            customer_org=customer_org,
            positioning=positioning,
            customer_rating=customer_rating,
        )
        java_response = await self.java_crm_client.create_customer(java_payload)
        customer_id = self._extract_created_customer_id(java_response)
        if not customer_id:
            raise ValueError("Java CRM 已返回但未包含客户ID，无法确认客户已创建。")

        return CrmCustomerCreateResult(
            customerId=customer_id,
            sysCustomerId=customer_id,
            crmCustomerId=customer_id,
            customerName=customer_name,
            created=True,
        )

    def _build_java_customer_payload(
        self,
        *,
        request: CrmCustomerCreateConfirmRequest,
        customer_name: str,
        customer_type_id: str,
        category_id: str,
        customer_area: str,
        industry: str,
        property_value: str,
        group_customer_id: str,
        dept_id: str,
        customer_org: str,
        positioning: str,
        customer_rating: str,
    ) -> dict[str, Any]:
        fields = request.fields
        return {
            "name": customer_name,
            "type": customer_type_id,
            "categoryId": category_id,
            "customerArea": customer_area,
            "industry": industry,
            "property": property_value,
            "groupCustomerId": group_customer_id,
            "deptId": dept_id,
            "customerOrg": customer_org,
            "positioning": positioning,
            "customerRating": customer_rating,
            "customerLevel": fields.customer_level or "",
            "uniqueCode": self.metadata_repository.next_customer_unique_code(),
            "userId": request.owner_id or self.defaults.owner_id or "",
            "uniformCreditCode": fields.uniform_credit_code or "",
            "cellphoneNo": fields.phone or "",
            "telNo": fields.tel or "",
            "emailAddr": fields.email or "",
            "remark": fields.remark or "",
            "intentionProduct": fields.intention_product or "",
            "briefIntroduction": fields.brief_introduction or "",
        }

    @staticmethod
    def _require_field(value: object, label: str) -> str:
        if value is None:
            raise ValueError(f"{label}不能为空，请先按前端表单补齐后再确认新增。")
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                raise ValueError(f"{label}不能为空，请先按前端表单补齐后再确认新增。")
            return stripped
        return str(value)

    def _require_valid_frontend_option(
        self,
        value: object,
        label: str,
        group_keys: tuple[str, ...],
        *,
        fallback: Callable[[str], object] | None = None,
    ) -> str:
        option_id = self._require_field(value, label)
        cache_result = self._frontend_option_exists(option_id, group_keys)
        if cache_result is True:
            return option_id
        if cache_result is False:
            raise ValueError(f"{label}必须从前端下拉选择，当前值不是有效选项。")
        if fallback:
            if fallback(option_id):
                return option_id
            raise ValueError(f"{label}必须从前端下拉选择，当前值不是有效选项。")
        return option_id

    def _frontend_option_exists(self, option_id: str, group_keys: tuple[str, ...]) -> bool | None:
        metadata = self.lead_metadata_service.get_all() if self.lead_metadata_service else None
        groups = metadata.get("groups") if isinstance(metadata, dict) else None
        if not isinstance(groups, dict):
            return None
        saw_options = False
        for key in group_keys:
            group = groups.get(key)
            items = group.get("items") if isinstance(group, dict) else []
            if not isinstance(items, list) or not items:
                continue
            saw_options = True
            for item in items:
                if not isinstance(item, dict):
                    continue
                item_id = str(item.get("id") or item.get("value") or "").strip()
                if item_id == option_id:
                    return True
        return False if saw_options else None

    def _extract_created_customer_id(self, java_response: dict[str, Any]) -> str | None:
        for key in ("id", "customerId", "sysCustomerId", "crmCustomerId"):
            value = java_response.get(key)
            if value:
                return str(value)
        data = java_response.get("data")
        if isinstance(data, dict):
            for key in ("id", "customerId", "sysCustomerId", "crmCustomerId"):
                value = data.get(key)
                if value:
                    return str(value)
        return None


def create_crm_customer_write_service(
    repository: CrmCustomerMutationRepository,
    metadata_repository: CrmMetadataRepository,
    *,
    worker_id: int,
    defaults: CrmCustomerWriteDefaults,
    lead_metadata_service: Any | None = None,
    java_crm_client: JavaCrmCustomerClient | None = None,
) -> CrmCustomerWriteService:
    return CrmCustomerWriteService(
        repository=repository,
        metadata_repository=metadata_repository,
        id_generator=SnowflakeIdGenerator(worker_id=worker_id),
        defaults=defaults,
        transaction_session=repository.session,
        lead_metadata_service=lead_metadata_service,
        java_crm_client=java_crm_client,
    )
