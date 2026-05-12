import re
from datetime import date, datetime
from html import unescape
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.schemas.crm_query import CrmCustomerProfile


class CrmQueryRepository:
    """CRM 只读查询仓储。

    这个仓储只做 SELECT，不包含任何写库逻辑。
    """

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_customer_profile(self, customer_id: str) -> CrmCustomerProfile | None:
        """按客户 ID 查询客户基础资料和统计信息。"""
        row = self.session.execute(
            text(
                """
                SELECT
                    sc.id AS customer_id,
                    sc.name AS customer_name,
                    sc.owner AS owner_id,
                    su.username AS owner_name,
                    sc.dept_id,
                    sc.cellphone_no AS phone,
                    sc.tel_no AS tel,
                    sc.email_addr AS email,
                    sc.full_address,
                    sc.customer_level,
                    sc.property,
                    sc.intention_product,
                    sc.brief_introduction,
                    sc.latest_followup_time,
                    COUNT(DISTINCT scc.id) AS contact_count,
                    COUNT(DISTINCT cfr.id) AS followup_count
                FROM sys_customer sc
                LEFT JOIN sys_user su ON su.id = sc.owner
                LEFT JOIN sys_customer_contacts scc ON scc.customer_id = sc.id
                LEFT JOIN crm_followup_records cfr ON cfr.customer_id = sc.id
                WHERE sc.id = :customer_id
                GROUP BY
                    sc.id, sc.name, sc.owner, su.username, sc.dept_id,
                    sc.cellphone_no, sc.tel_no, sc.email_addr, sc.full_address,
                    sc.customer_level, sc.property, sc.intention_product,
                    sc.brief_introduction, sc.latest_followup_time
                """
            ),
            {"customer_id": customer_id},
        ).mappings().first()
        if not row:
            return None
        return CrmCustomerProfile(
            customerId=str(row["customer_id"]),
            customerName=row["customer_name"],
            ownerId=row["owner_id"],
            ownerName=row["owner_name"],
            deptId=row["dept_id"],
            phone=row["phone"],
            tel=row["tel"],
            email=row["email"],
            fullAddress=row["full_address"],
            customerLevel=row["customer_level"],
            property=row["property"],
            intentionProduct=row["intention_product"],
            briefIntroduction=row["brief_introduction"],
            latestFollowupTime=self._format_datetime(row["latest_followup_time"]),
            contactCount=int(row["contact_count"] or 0),
            followupCount=int(row["followup_count"] or 0),
        )

    def list_customer_contacts(self, customer_id: str, limit: int = 5) -> list[dict[str, Any]]:
        """按客户 ID 查询联系人列表。"""
        rows = self.session.execute(
            text(
                """
                SELECT
                    scc.id,
                    scc.name AS contact_name,
                    scc.position,
                    scc.title,
                    scc.department,
                    scc.cellphone_no AS phone,
                    scc.telephone AS tel,
                    scc.email_addr AS email,
                    scc.we_chat,
                    scc.latest_followup_time
                FROM sys_customer_contacts scc
                WHERE scc.customer_id = :customer_id
                ORDER BY scc.latest_followup_time DESC, scc.create_time DESC
                LIMIT :limit
                """
            ),
            {"customer_id": customer_id, "limit": limit},
        ).mappings().all()
        return [
            {
                "contactId": str(row["id"]),
                "contactName": row["contact_name"],
                "position": row["position"],
                "title": row["title"],
                "department": row["department"],
                "phone": row["phone"],
                "tel": row["tel"],
                "email": row["email"],
                "weChat": row["we_chat"],
                "latestFollowupTime": self._format_datetime(row["latest_followup_time"]),
            }
            for row in rows
        ]

    def list_customer_followups(self, customer_id: str, limit: int = 5) -> list[dict[str, Any]]:
        """按客户 ID 查询最近跟进记录。"""
        rows = self.session.execute(
            text(
                """
                SELECT
                    cfr.id,
                    cfr.followup_time,
                    cfr.followup_way,
                    cfr.followup_content,
                    cfr.location,
                    cfr.relation_name,
                    cfr.business_type_name,
                    cfr.create_time
                FROM crm_followup_records cfr
                WHERE cfr.customer_id = :customer_id
                ORDER BY cfr.followup_time DESC, cfr.create_time DESC
                LIMIT :limit
                """
            ),
            {"customer_id": customer_id, "limit": limit},
        ).mappings().all()
        return [
            {
                "followupId": str(row["id"]),
                "followupTime": self._format_datetime(row["followup_time"]),
                "followupWay": row["followup_way"],
                "content": self._clean_html(row["followup_content"]),
                "location": row["location"],
                "relationName": row["relation_name"],
                "businessTypeName": row["business_type_name"],
                "createTime": self._format_datetime(row["create_time"]),
            }
            for row in rows
        ]

    def _format_datetime(self, value: object) -> str | None:
        if isinstance(value, datetime):
            return value.strftime("%Y-%m-%d %H:%M:%S")
        if isinstance(value, date):
            return value.isoformat()
        return str(value) if value else None

    def _clean_html(self, value: object) -> str:
        """把富文本跟进内容转成适合小程序聊天气泡展示的纯文本。"""
        text_value = str(value or "")
        text_value = re.sub(r"<br\s*/?>", "\n", text_value, flags=re.I)
        text_value = re.sub(r"<[^>]+>", "", text_value)
        text_value = unescape(text_value)
        return re.sub(r"\s+", " ", text_value).strip()
