from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

LEAD_STATE_LABELS = {
    "0": "草稿",
    "1": "已提交",
    "2": "待分配",
    "3": "跟进中",
    "4": "废弃",
    "5": "转换",
}

LEAD_STATE_ID_TO_CODE = {
    "415efbcc2caf4bbbb10ba38747e86f93": "0",
    "e00976925eb7402490abf09b4b0f20b3": "1",
    "a684869f36e2454b90b1fdc99f6ab817": "2",
    "a485d6fdf5ee4203bac2c8566587a56f": "3",
    "5639a6d7f75b433a9506b8f38a429d88": "4",
    "b024a83edf254dfe9f09710d145574d5": "5",
}


@dataclass(frozen=True)
class LeadConversionGuardResult:
    lead_id: str
    state_code: str
    state_name: str
    can_convert: bool
    reason_code: str
    reason: str
    next_actions: list[str] = field(default_factory=list)


class CrmLeadConversionGuard:
    """Central state and permission rules for lead conversion."""

    def evaluate(
        self,
        lead_detail: dict[str, Any],
        current_user: dict[str, Any] | None = None,
        operator_id: str | None = None,
    ) -> LeadConversionGuardResult:
        lead_id = str(lead_detail.get("id") or lead_detail.get("leadId") or "")
        state_code = self.normalize_state_code(lead_detail)
        state_name = self.normalize_state_name(lead_detail, state_code)
        if state_code == "2":
            return LeadConversionGuardResult(
                lead_id=lead_id,
                state_code=state_code,
                state_name=state_name,
                can_convert=False,
                reason_code="need_claim_or_assign",
                reason="线索已审核但还未进入跟进中，需要先领取/分配后才能转化。",
                next_actions=["claim_or_assign"],
            )
        if state_code != "3":
            reason_code, reason, next_actions = self._blocked_state_reason(state_code, state_name)
            return LeadConversionGuardResult(
                lead_id=lead_id,
                state_code=state_code,
                state_name=state_name,
                can_convert=False,
                reason_code=reason_code,
                reason=reason,
                next_actions=next_actions,
            )

        user_id = self._current_user_id(current_user) or operator_id or ""
        if not self._is_owner_or_manager(lead_detail, current_user, user_id):
            return LeadConversionGuardResult(
                lead_id=lead_id,
                state_code=state_code,
                state_name=state_name,
                can_convert=False,
                reason_code="no_conversion_permission",
                reason="当前账号不是该线索负责人或管理员，不能执行转化。",
                next_actions=["contact_owner_or_manager"],
            )

        return LeadConversionGuardResult(
            lead_id=lead_id,
            state_code=state_code,
            state_name=state_name,
            can_convert=True,
            reason_code="ready",
            reason="线索已进入跟进中，可以转化为客户和联系人。",
        )

    def normalize_state_code(self, lead_detail: dict[str, Any]) -> str:
        raw_state = (
            lead_detail.get("stateCode")
            or lead_detail.get("state_code")
            or lead_detail.get("state")
            or lead_detail.get("stateId")
            or ""
        )
        state = str(raw_state).strip()
        if state in LEAD_STATE_LABELS:
            return state
        return LEAD_STATE_ID_TO_CODE.get(state, state)

    def normalize_state_name(self, lead_detail: dict[str, Any], state_code: str) -> str:
        raw_name = lead_detail.get("stateName") or lead_detail.get("state_name")
        if raw_name:
            return str(raw_name)
        return LEAD_STATE_LABELS.get(state_code, "")

    def _blocked_state_reason(self, state_code: str, state_name: str) -> tuple[str, str, list[str]]:
        display_state = state_name or state_code or "未知"
        if state_code == "0":
            return (
                "draft_not_submitted",
                "线索仍是草稿，需系统审核并进入跟进中后才能转化。",
                ["wait_for_system_audit"],
            )
        if state_code == "1":
            return (
                "submitted_waiting_audit",
                "线索已提交但尚未完成审核，需等待系统审核后再转化。",
                ["wait_for_system_audit"],
            )
        if state_code == "4":
            return (
                "discarded",
                "线索已废弃，需恢复并进入跟进中后才能转化。",
                ["recover_lead"],
            )
        if state_code == "5":
            return ("already_converted", "线索已转化，无需重复转化。", [])
        return (
            "state_not_convertible",
            f"线索当前状态为{display_state}，只有跟进中的线索才能转化。",
            ["refresh_lead_status"],
        )

    def _current_user_id(self, current_user: dict[str, Any] | None) -> str:
        if not current_user:
            return ""
        return str(
            current_user.get("id")
            or current_user.get("userId")
            or current_user.get("user_id")
            or current_user.get("principalId")
            or ""
        )

    def _is_owner_or_manager(
        self,
        lead_detail: dict[str, Any],
        current_user: dict[str, Any] | None,
        user_id: str,
    ) -> bool:
        if self._truthy(lead_detail.get("isManager")) or self._truthy(
            (current_user or {}).get("isManager")
        ):
            return True
        owner_id = str(
            lead_detail.get("owner")
            or lead_detail.get("ownerId")
            or lead_detail.get("userId")
            or ""
        )
        return bool(user_id and owner_id and user_id == owner_id)

    def _truthy(self, value: Any) -> bool:
        return value in (True, 1, "1", "true", "True", "yes", "YES")
