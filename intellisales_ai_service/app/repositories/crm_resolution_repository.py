from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.schemas.crm_workflow import CrmCandidate


@dataclass(frozen=True)
class CustomerSearchHint:
    name: str | None = None
    phone: str | None = None
    owner_scope: str | None = None
    org_scope: str | None = None


class CrmResolutionRepository:
    """CRM 只读解析仓储，负责把用户线索解析为候选业务 id。"""

    def __init__(self, session: Session) -> None:
        self.session = session

    def resolve_customer(self, hint: CustomerSearchHint, limit: int = 10) -> list[CrmCandidate]:
        """根据客户名、电话、负责人范围查找候选客户。"""
        if not hint.name and not hint.phone:
            return []

        where_parts = ["sc.name IS NOT NULL", "sc.name <> ''"]
        params: dict[str, object] = {"limit": limit, "name": hint.name}
        if hint.phone:
            where_parts.append("(sc.cellphone_no = :phone OR sc.tel_no = :phone)")
            params["phone"] = hint.phone
        if hint.name:
            where_parts.append(
                "(sc.name = :name OR sc.short_name = :name OR sc.name LIKE :like_name)"
            )
            params["like_name"] = f"%{hint.name}%"
        if hint.owner_scope:
            where_parts.append("sc.owner = :owner_scope")
            params["owner_scope"] = hint.owner_scope
        if hint.org_scope:
            where_parts.append("(sc.org_id LIKE :org_scope OR sc.customer_org = :org_scope_exact)")
            params["org_scope"] = f"%{hint.org_scope}%"
            params["org_scope_exact"] = hint.org_scope

        sql = text(
            f"""
            SELECT
                sc.id,
                sc.name,
                sc.owner AS owner_id,
                su.username AS owner_name,
                sc.dept_id,
                sc.cellphone_no,
                sc.tel_no,
                sc.latest_followup_time,
                COUNT(scc.id) AS contact_count
            FROM sys_customer sc
            LEFT JOIN sys_user su ON su.id = sc.owner
            LEFT JOIN sys_customer_contacts scc ON scc.customer_id = sc.id
            WHERE {" AND ".join(where_parts)}
            GROUP BY
                sc.id, sc.name, sc.owner, su.username, sc.dept_id,
                sc.cellphone_no, sc.tel_no, sc.latest_followup_time
            ORDER BY
                CASE WHEN sc.name = :name THEN 0 ELSE 1 END,
                sc.latest_followup_time DESC,
                sc.create_time DESC
            LIMIT :limit
            """
        )
        rows = self.session.execute(sql, params).mappings().all()
        return [self._customer_row_to_candidate(row, hint) for row in rows]

    def resolve_contact(
        self,
        name: str | None,
        customer_id: str | None = None,
        phone: str | None = None,
        limit: int = 10,
    ) -> list[dict[str, object]]:
        """根据联系人姓名、客户 id、电话查找候选联系人。"""
        if not name and not phone and not customer_id:
            return []

        where_parts = ["1=1"]
        params: dict[str, object] = {"limit": limit}
        if name:
            where_parts.append("scc.name LIKE :name")
            params["name"] = f"%{name}%"
        if customer_id:
            where_parts.append("scc.customer_id = :customer_id")
            params["customer_id"] = customer_id
        if phone:
            where_parts.append("(scc.cellphone_no = :phone OR scc.telephone = :phone)")
            params["phone"] = phone

        sql = text(
            f"""
            SELECT
                scc.id,
                scc.name,
                scc.customer_id,
                sc.name AS customer_name,
                scc.position,
                scc.cellphone_no,
                scc.telephone,
                scc.latest_followup_time
            FROM sys_customer_contacts scc
            LEFT JOIN sys_customer sc ON sc.id = scc.customer_id
            WHERE {" AND ".join(where_parts)}
            ORDER BY scc.latest_followup_time DESC, scc.create_time DESC
            LIMIT :limit
            """
        )
        return [dict(row) for row in self.session.execute(sql, params).mappings().all()]

    def _customer_row_to_candidate(
        self,
        row: object,
        hint: CustomerSearchHint,
    ) -> CrmCandidate:
        matched_by: list[str] = []
        confidence = 0.45
        row_name = str(row["name"] or "")
        if hint.name and row_name == hint.name:
            matched_by.append("name_exact")
            confidence = max(confidence, 0.92)
        elif hint.name and hint.name in row_name:
            matched_by.append("name_like")
            confidence = max(confidence, 0.68)
        if hint.phone and hint.phone in {row["cellphone_no"], row["tel_no"]}:
            matched_by.append("phone")
            confidence = max(confidence, 0.96)
        if hint.owner_scope and row["owner_id"] == hint.owner_scope:
            matched_by.append("owner_scope")
            confidence = min(0.99, confidence + 0.03)

        latest_followup_time = row["latest_followup_time"]
        latest_text = (
            latest_followup_time.isoformat(sep=" ")
            if isinstance(latest_followup_time, datetime)
            else None
        )
        return CrmCandidate(
            id=str(row["id"]),
            name=row_name,
            ownerId=row["owner_id"],
            ownerName=row["owner_name"],
            deptId=row["dept_id"],
            phone=row["cellphone_no"],
            tel=row["tel_no"],
            latestFollowupTime=latest_text,
            contactCount=int(row["contact_count"] or 0),
            confidence=confidence,
            matchedBy=matched_by,
        )
