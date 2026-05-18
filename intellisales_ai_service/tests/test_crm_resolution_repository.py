from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.repositories.crm_resolution_repository import CrmResolutionRepository


def create_test_session():
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE TABLE sys_customer (
                    id TEXT PRIMARY KEY,
                    name TEXT
                )
                """
            )
        )
        connection.execute(
            text(
                """
                CREATE TABLE sys_customer_contacts (
                    id TEXT PRIMARY KEY,
                    name TEXT,
                    customer_id TEXT,
                    position TEXT,
                    cellphone_no TEXT,
                    telephone TEXT,
                    latest_followup_time TEXT,
                    create_time TEXT
                )
                """
            )
        )
        connection.execute(
            text(
                """
                INSERT INTO sys_customer (id, name)
                VALUES ('customer-001', '正西智能'), ('customer-002', '四平软件')
                """
            )
        )
        connection.execute(
            text(
                """
                INSERT INTO sys_customer_contacts (
                    id, name, customer_id, position, cellphone_no, telephone,
                    latest_followup_time, create_time
                )
                VALUES
                (
                    'contact-001', '陈总', 'customer-001', '采购负责人',
                    '13800138000', '', '2026-05-15 10:00:00', '2026-05-15 09:00:00'
                ),
                (
                    'contact-002', '王经理', 'customer-001', '项目经理',
                    '13900139000', '', '2026-05-14 10:00:00', '2026-05-14 09:00:00'
                ),
                (
                    'contact-003', '李总', 'customer-002', '负责人',
                    '13700137000', '', '2026-05-13 10:00:00', '2026-05-13 09:00:00'
                )
                """
            )
        )
    return sessionmaker(bind=engine, future=True)()


def test_resolve_contact_lists_contacts_by_customer_id_without_name_or_phone() -> None:
    session = create_test_session()
    repository = CrmResolutionRepository(session)

    contacts = repository.resolve_contact(None, customer_id="customer-001", limit=10)

    assert [contact["id"] for contact in contacts] == ["contact-001", "contact-002"]
    assert contacts[0]["customer_name"] == "正西智能"

