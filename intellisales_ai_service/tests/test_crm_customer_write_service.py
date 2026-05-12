import pytest

from app.repositories.crm_customer_mutation_repository import (
    CustomerCreateCommand,
    CustomerCreateResult,
)
from app.schemas.crm_customer_write import CrmCustomerCreateConfirmRequest
from app.services.crm_customer_write_service import (
    CrmCustomerWriteDefaults,
    CrmCustomerWriteService,
)


class FixedSnowflakeGenerator:
    """固定返回主键，方便测试服务层是否正确组装写库命令。"""

    def next_id(self) -> str:
        return "2029000000000000002"


class FakeCustomerMutationRepository:
    """记录服务层传入的写库命令，不连接真实数据库。"""

    def __init__(self) -> None:
        self.last_command: CustomerCreateCommand | None = None

    def create_customer(self, command: CustomerCreateCommand) -> CustomerCreateResult:
        self.last_command = command
        return CustomerCreateResult(
            customer_id=command.customer_id,
            sys_customer_id=command.customer_id,
            crm_customer_id=command.customer_id,
            customer_name=command.customer_name,
            created=True,
        )


class FakeMetadataRepository:
    """固定返回客户编码，避免单元测试连接真实 CRM 元数据表。"""

    def next_customer_unique_code(self) -> str:
        return "20260509-000725"


def make_service(repository: FakeCustomerMutationRepository) -> CrmCustomerWriteService:
    return CrmCustomerWriteService(
        repository=repository,
        metadata_repository=FakeMetadataRepository(),
        id_generator=FixedSnowflakeGenerator(),
        defaults=CrmCustomerWriteDefaults(
            owner_id="owner-default",
            org_id="org-default",
            dept_id="dept-default",
            group_customer_id="group-default",
            create_by="system-default",
            state="state-default",
            audit_state=1,
        ),
    )


def test_confirm_customer_create_fills_defaults_and_returns_created_result() -> None:
    repository = FakeCustomerMutationRepository()
    service = make_service(repository)
    request = CrmCustomerCreateConfirmRequest.model_validate(
        {
            "fields": {
                "customerName": "测试智能科技有限公司",
                "customerTypeId": "type-1",
                "categoryId": "category-1",
                "phone": "13800138000",
                "customerLevel": "A",
                "property": "重点客户",
            },
            "operatorId": "dev-sales-user",
        }
    )

    result = service.confirm_customer_create(request)

    assert result.customer_id == "2029000000000000002"
    assert result.crm_customer_id == "2029000000000000002"
    assert repository.last_command is not None
    assert repository.last_command.customer_name == "测试智能科技有限公司"
    assert repository.last_command.unique_code == "20260509-000725"
    assert repository.last_command.customer_type_id == "type-1"
    assert repository.last_command.category_id == "category-1"
    assert repository.last_command.owner_id == "owner-default"
    assert repository.last_command.create_by == "dev-sales-user"
    assert repository.last_command.customer_level == "A"


def test_confirm_customer_create_requires_customer_name() -> None:
    repository = FakeCustomerMutationRepository()
    service = make_service(repository)
    request = CrmCustomerCreateConfirmRequest.model_validate({"fields": {"phone": "13800138000"}})

    with pytest.raises(ValueError, match="客户名称"):
        service.confirm_customer_create(request)


def test_confirm_customer_create_requires_customer_type_and_category() -> None:
    repository = FakeCustomerMutationRepository()
    service = make_service(repository)
    request = CrmCustomerCreateConfirmRequest.model_validate(
        {"fields": {"customerName": "测试智能科技有限公司"}}
    )

    with pytest.raises(ValueError, match="客户类型"):
        service.confirm_customer_create(request)
