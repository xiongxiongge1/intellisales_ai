from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class CrmOption:
    """CRM 下拉选项。"""

    id: str
    name: str


class CrmMetadataRepository:
    """CRM 元数据只读仓储。

    用于查询客户类型、客户分类和客户编码规则，避免新增客户时硬编码或漏字段。
    """

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_customer_type(self, type_id: str) -> CrmOption | None:
        row = self.session.execute(
            text(
                """
                SELECT id, type_name AS name
                FROM sys_busi_type
                WHERE id = :type_id
                """
            ),
            {"type_id": type_id},
        ).mappings().first()
        return CrmOption(id=str(row["id"]), name=str(row["name"])) if row else None

    def get_customer_category(self, category_id: str) -> CrmOption | None:
        row = self.session.execute(
            text(
                """
                SELECT id, name
                FROM sys_customer_category
                WHERE id = :category_id
                """
            ),
            {"category_id": category_id},
        ).mappings().first()
        return CrmOption(id=str(row["id"]), name=str(row["name"])) if row else None

    def list_customer_types(self, limit: int = 10) -> list[CrmOption]:
        rows = self.session.execute(
            text(
                """
                SELECT id, type_name AS name
                FROM sys_busi_type
                WHERE busi_func_id = '0fcedf3bf6f899a3bec8dd1b5ed3b47c'
                  AND is_enabled = 1
                ORDER BY sort ASC, create_time DESC
                LIMIT :limit
                """
            ),
            {"limit": limit},
        ).mappings().all()
        return [CrmOption(id=str(row["id"]), name=str(row["name"])) for row in rows]

    def list_customer_categories(self, limit: int = 10) -> list[CrmOption]:
        rows = self.session.execute(
            text(
                """
                SELECT id, name
                FROM sys_customer_category
                WHERE is_enabled = 1
                ORDER BY create_time ASC
                LIMIT :limit
                """
            ),
            {"limit": limit},
        ).mappings().all()
        return [CrmOption(id=str(row["id"]), name=str(row["name"])) for row in rows]

    def next_customer_unique_code(self, now: datetime | None = None) -> str:
        """生成类似 Java 端的客户编码：YYYYMMDD-000001。"""
        current = now or datetime.now()
        prefix = current.strftime("%Y%m%d")
        row = self.session.execute(
            text(
                """
                SELECT MAX(CAST(SUBSTRING(unique_code, 10) AS UNSIGNED)) AS max_no
                FROM sys_customer
                WHERE unique_code REGEXP '^[0-9]{8}-[0-9]{6}$'
                """
            )
        ).mappings().first()
        next_no = int(row["max_no"] or 0) + 1
        return f"{prefix}-{next_no:06d}"
