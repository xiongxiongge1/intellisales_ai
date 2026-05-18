from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.repositories.crm_customer_mutation_repository import (
    CrmCustomerMutationRepository,
    CustomerCreateCommand,
)


def create_test_session():
    """创建只包含本次写库所需字段的内存数据库，避免单元测试连接真实 CRM。"""
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE TABLE sys_customer (
                    id TEXT PRIMARY KEY,
                    type TEXT,
                    unique_code TEXT,
                    name TEXT,
                    category_id TEXT,
                    cellphone_no TEXT,
                    tel_no TEXT,
                    email_addr TEXT,
                    uniform_credit_code TEXT,
                    customer_level TEXT,
                    customer_area TEXT,
                    industry TEXT,
                    positioning TEXT,
                    customer_rating TEXT,
                    remark TEXT,
                    org_id TEXT,
                    owner TEXT,
                    dept_id TEXT,
                    customer_org TEXT,
                    group_customer_id TEXT,
                    is_enabled INTEGER,
                    audit_state INTEGER,
                    state TEXT,
                    create_by TEXT,
                    create_time TEXT,
                    update_by TEXT,
                    update_time TEXT
                )
                """
            )
        )
        connection.execute(
            text(
                """
                CREATE TABLE crm_customer (
                    id TEXT PRIMARY KEY,
                    sys_customer_id TEXT,
                    type TEXT,
                    unique_code TEXT,
                    category_id TEXT,
                    user_id TEXT,
                    dept_id TEXT,
                    org_id TEXT,
                    group_customer_id TEXT,
                    customer_level TEXT,
                    property TEXT,
                    intention_product TEXT,
                    brief_introduction TEXT,
                    uniform_credit_code TEXT,
                    superior_customer_id TEXT,
                    is_transfer INTEGER,
                    audit_state INTEGER,
                    state TEXT,
                    create_by TEXT,
                    create_time TEXT,
                    update_by TEXT,
                    update_time TEXT
                )
                """
            )
        )
    return sessionmaker(bind=engine, future=True)()


def test_create_customer_writes_sys_customer_and_crm_customer_with_same_id() -> None:
    session = create_test_session()
    repository = CrmCustomerMutationRepository(session)
    command = CustomerCreateCommand(
        customer_id="2029000000000000001",
        unique_code="20260509-000725",
        customer_name="测试智能科技有限公司",
        customer_type_id="type-1",
        category_id="category-1",
        phone="13800138000",
        owner_id="owner-1",
        org_id="org-1",
        dept_id="dept-1",
        group_customer_id="group-1",
        create_by="dev-sales-user",
        state="state-1",
        audit_state=1,
        customer_level="A",
        property="重点客户",
        intention_product="项目管理系统",
        brief_introduction="由 AI 助手录入的测试客户",
    )

    result = repository.create_customer(command)

    session.commit()
    sys_customer = (
        session.execute(
            text("SELECT * FROM sys_customer WHERE id = :id"),
            {"id": result.customer_id},
        )
        .mappings()
        .one()
    )
    crm_customer = (
        session.execute(
            text("SELECT * FROM crm_customer WHERE id = :id"),
            {"id": result.customer_id},
        )
        .mappings()
        .one()
    )

    assert result.created is True
    assert result.customer_id == "2029000000000000001"
    assert sys_customer["name"] == "测试智能科技有限公司"
    assert sys_customer["type"] == "type-1"
    assert sys_customer["unique_code"] == "20260509-000725"
    assert sys_customer["category_id"] == "category-1"
    assert sys_customer["cellphone_no"] == "13800138000"
    assert crm_customer["sys_customer_id"] == "2029000000000000001"
    assert crm_customer["customer_level"] == "A"
    assert crm_customer["property"] == "重点客户"
