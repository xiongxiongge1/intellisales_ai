from dataclasses import dataclass
from typing import Protocol

from sqlalchemy.orm import Session

from app.db.transaction import transactional
from app.repositories.crm_customer_mutation_repository import (
    CrmCustomerMutationRepository,
    CustomerCreateCommand,
)
from app.repositories.crm_metadata_repository import CrmMetadataRepository
from app.schemas.crm_customer_write import CrmCustomerCreateConfirmRequest, CrmCustomerCreateResult
from app.utils.snowflake_id import SnowflakeIdGenerator


class CustomerIdGenerator(Protocol):
    """客户业务主键生成器协议，便于测试替换。"""

    def next_id(self) -> str:
        """生成下一个可写入 CRM 业务表的主键。"""


@dataclass(slots=True)
class CrmCustomerWriteDefaults:
    """CRM 新增客户写库默认值。"""

    owner_id: str
    org_id: str
    dept_id: str
    group_customer_id: str
    create_by: str
    state: str
    audit_state: int


class CrmCustomerWriteService:
    """CRM 客户写库服务。

    服务层负责校验、补齐默认归属信息和生成主键；
    仓储层只负责执行明确 SQL，避免业务判断散落在接口层。
    """

    def __init__(
        self,
        repository: CrmCustomerMutationRepository,
        metadata_repository: CrmMetadataRepository,
        id_generator: CustomerIdGenerator,
        defaults: CrmCustomerWriteDefaults,
        transaction_session: Session | None = None,
    ) -> None:
        self.repository = repository
        self.metadata_repository = metadata_repository
        self.id_generator = id_generator
        self.defaults = defaults
        self.transaction_session = transaction_session

    def confirm_customer_create(
        self,
        request: CrmCustomerCreateConfirmRequest,
    ) -> CrmCustomerCreateResult:
        """确认新增客户。

        注意：这里假设前端已经展示过预览信息，且用户点击了确认。
        """
        fields = request.fields
        customer_name = (fields.customer_name or "").strip()
        if not customer_name:
            raise ValueError("客户名称不能为空，请先补充客户名称后再确认新增。")
        customer_type_id = fields.customer_type_id
        if not customer_type_id:
            raise ValueError("客户类型不能为空，请先选择客户类型后再确认新增。")
        category_id = fields.category_id
        if not category_id:
            raise ValueError("客户分类不能为空，请先选择客户分类后再确认新增。")

        customer_id = self.id_generator.next_id()
        command = CustomerCreateCommand(
            customer_id=customer_id,
            unique_code=self.metadata_repository.next_customer_unique_code(),
            customer_name=customer_name,
            customer_type_id=customer_type_id,
            category_id=category_id,
            phone=fields.phone,
            tel=fields.tel,
            email=fields.email,
            uniform_credit_code=fields.uniform_credit_code,
            customer_level=fields.customer_level,
            property=fields.property,
            remark=fields.remark,
            intention_product=fields.intention_product,
            brief_introduction=fields.brief_introduction,
            owner_id=request.owner_id or self.defaults.owner_id,
            org_id=request.org_id or self.defaults.org_id,
            dept_id=request.dept_id or self.defaults.dept_id,
            group_customer_id=request.group_customer_id or self.defaults.group_customer_id,
            create_by=request.operator_id or self.defaults.create_by,
            state=self.defaults.state,
            audit_state=self.defaults.audit_state,
        )
        if self.transaction_session is None:
            result = self.repository.create_customer(command)
        else:
            with transactional(self.transaction_session):
                result = self.repository.create_customer(command)
        return CrmCustomerCreateResult(
            customerId=result.customer_id,
            sysCustomerId=result.sys_customer_id,
            crmCustomerId=result.crm_customer_id,
            customerName=result.customer_name,
            created=result.created,
        )


def create_crm_customer_write_service(
    repository: CrmCustomerMutationRepository,
    metadata_repository: CrmMetadataRepository,
    *,
    worker_id: int,
    defaults: CrmCustomerWriteDefaults,
) -> CrmCustomerWriteService:
    """构建客户写库服务，统一封装默认雪花 ID 生成器。"""
    return CrmCustomerWriteService(
        repository=repository,
        metadata_repository=metadata_repository,
        id_generator=SnowflakeIdGenerator(worker_id=worker_id),
        defaults=defaults,
        transaction_session=repository.session,
    )
