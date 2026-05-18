from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session


@dataclass(slots=True)
class CustomerCreateCommand:
    """新增客户写库命令。

    这里的字段已经经过前置预览、用户确认和后端默认值补齐。
    仓储层只负责把明确的数据写入 CRM 业务表，不再做大模型推理。
    """

    customer_id: str
    unique_code: str
    customer_name: str
    customer_type_id: str
    category_id: str
    owner_id: str
    org_id: str
    dept_id: str
    group_customer_id: str
    create_by: str
    state: str
    audit_state: int
    phone: str | None = None
    tel: str | None = None
    email: str | None = None
    uniform_credit_code: str | None = None
    customer_level: str | None = None
    customer_area: str | None = None
    industry: str | None = None
    positioning: str | None = None
    customer_rating: str | None = None
    property: str | None = None
    remark: str | None = None
    intention_product: str | None = None
    brief_introduction: str | None = None


@dataclass(slots=True)
class CustomerCreateResult:
    """新增客户后的关键业务 ID。"""

    customer_id: str
    sys_customer_id: str
    crm_customer_id: str
    customer_name: str
    created: bool


class CrmCustomerMutationRepository:
    """CRM 客户写库仓储。

    当前新增客户需要同步写入 sys_customer 和 crm_customer：
    - sys_customer 保存客户基础资料。
    - crm_customer 保存 CRM 维度的扩展信息和归属信息。
    """

    def __init__(self, session: Session) -> None:
        self.session = session

    def create_customer(self, command: CustomerCreateCommand) -> CustomerCreateResult:
        """写入一条新客户，并复用同一个雪花 ID 关联两张表。"""
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        params = {
            "id": command.customer_id,
            "type": command.customer_type_id,
            "unique_code": command.unique_code,
            "name": command.customer_name,
            "category_id": command.category_id,
            "cellphone_no": command.phone,
            "tel_no": command.tel,
            "email_addr": command.email,
            "uniform_credit_code": command.uniform_credit_code,
            "customer_level": command.customer_level,
            "customer_area": command.customer_area,
            "industry": command.industry,
            "positioning": command.positioning,
            "customer_rating": command.customer_rating,
            "remark": command.remark,
            "org_id": command.org_id,
            "owner": command.owner_id,
            "dept_id": command.dept_id,
            "customer_org": command.org_id,
            "group_customer_id": command.group_customer_id,
            "is_enabled": 1,
            "audit_state": command.audit_state,
            "state": command.state,
            "create_by": command.create_by,
            "create_time": now,
            "update_by": command.create_by,
            "update_time": now,
            "property": command.property,
            "intention_product": command.intention_product,
            "brief_introduction": command.brief_introduction,
            "superior_customer_id": "-1",
            "is_transfer": 0,
        }
        self.session.execute(
            text(
                """
                INSERT INTO sys_customer (
                    id, type, unique_code, name, category_id, cellphone_no, tel_no,
                    email_addr, uniform_credit_code, customer_level, customer_area, industry,
                    positioning, customer_rating, remark, org_id,
                    owner, dept_id, customer_org, group_customer_id, is_enabled,
                    audit_state, state, create_by, create_time,
                    update_by, update_time
                ) VALUES (
                    :id, :type, :unique_code, :name, :category_id, :cellphone_no, :tel_no,
                    :email_addr, :uniform_credit_code, :customer_level, :customer_area, :industry,
                    :positioning, :customer_rating, :remark, :org_id,
                    :owner, :dept_id, :customer_org, :group_customer_id, :is_enabled,
                    :audit_state, :state, :create_by, :create_time,
                    :update_by, :update_time
                )
                """
            ),
            params,
        )
        self.session.execute(
            text(
                """
                INSERT INTO crm_customer (
                    id, sys_customer_id, user_id, dept_id, org_id, group_customer_id,
                    customer_level, property,
                    intention_product, brief_introduction, uniform_credit_code,
                    superior_customer_id, is_transfer, state, create_by, create_time,
                    update_by, update_time
                ) VALUES (
                    :id, :id, :owner, :dept_id, :org_id, :group_customer_id,
                    :customer_level, :property,
                    :intention_product, :brief_introduction, :uniform_credit_code,
                    :superior_customer_id, :is_transfer, :state, :create_by, :create_time,
                    :update_by, :update_time
                )
                """
            ),
            params,
        )
        return CustomerCreateResult(
            customer_id=command.customer_id,
            sys_customer_id=command.customer_id,
            crm_customer_id=command.customer_id,
            customer_name=command.customer_name,
            created=True,
        )
