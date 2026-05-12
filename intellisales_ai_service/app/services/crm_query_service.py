import json
import logging
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.ai.base import LLMClient, LLMCompletionRequest, LLMMessage
from app.repositories.crm_query_repository import CrmQueryRepository
from app.repositories.crm_resolution_repository import CrmResolutionRepository, CustomerSearchHint
from app.schemas.crm_query import CrmQueryResponse
from app.schemas.crm_workflow import MissingField

logger = logging.getLogger("intellisales.crm_query")

QueryAction = Literal["query_customer", "query_contacts", "query_followups", "unknown"]


class ExtractedCrmQueryIntent(BaseModel):
    """大模型从自然语言中抽取出的 CRM 查询意图。"""

    action: QueryAction = "unknown"
    customer_name: str | None = None
    phone: str | None = None
    contact_name: str | None = None
    limit: int = Field(default=5, ge=1, le=20)

    model_config = ConfigDict(extra="ignore")


class CrmQueryService:
    """CRM 自然语言查询 workflow。

    模型只负责识别查询类型和线索；后端负责解析客户、处理多候选、执行固定 SELECT。
    """

    def __init__(
        self,
        llm_client: LLMClient,
        resolution_repository: CrmResolutionRepository,
        query_repository: CrmQueryRepository,
    ) -> None:
        self.llm_client = llm_client
        self.resolution_repository = resolution_repository
        self.query_repository = query_repository

    async def query(self, user_text: str) -> CrmQueryResponse:
        """执行 CRM 查询，不写业务表。"""
        intent = await self._extract_intent(user_text)
        logger.info("CRM 查询意图解析完成 text=%s intent=%s", user_text, intent.model_dump())

        if intent.action == "unknown":
            return CrmQueryResponse(
                state="unsupported",
                intent="unknown",
                reply="我还不能确定你要查询客户资料、联系人还是跟进记录，请换一种说法。",
            )
        if not intent.customer_name and not intent.phone:
            return CrmQueryResponse(
                state="need_more_info",
                intent=intent.action,
                reply="查询前还需要客户名称或客户电话，请补充后我再查。",
                missingFields=[
                    MissingField(
                        field="customer_name",
                        label="客户名称",
                        question="你想查询哪个客户？",
                    )
                ],
            )

        candidates = self.resolution_repository.resolve_customer(
            CustomerSearchHint(name=intent.customer_name, phone=intent.phone),
        )
        if not candidates:
            return CrmQueryResponse(
                state="not_found",
                intent=intent.action,
                reply=f"没有找到匹配“{intent.customer_name or intent.phone}”的客户。",
                targetName=intent.customer_name,
            )
        if len(candidates) > 1 or candidates[0].confidence < 0.85:
            return CrmQueryResponse(
                state="needs_target_selection",
                intent=intent.action,
                reply="找到多个可能客户，请先选择要查询的目标客户。",
                targetName=intent.customer_name,
                candidates=candidates,
            )

        candidate = candidates[0]
        if intent.action == "query_customer":
            return self._query_customer_profile(candidate.id, candidate.name)
        if intent.action == "query_contacts":
            return self._query_contacts(candidate.id, candidate.name, intent.limit)
        if intent.action == "query_followups":
            return self._query_followups(candidate.id, candidate.name, intent.limit)

        return CrmQueryResponse(
            state="unsupported",
            intent="unknown",
            reply="暂不支持这个查询类型。",
        )

    async def _extract_intent(self, user_text: str) -> ExtractedCrmQueryIntent:
        """调用大模型抽取查询意图，失败时使用规则兜底。"""
        request = LLMCompletionRequest(
            messages=[
                LLMMessage(
                    role="system",
                    content=(
                        "你是 CRM 查询助手的意图抽取器，只输出 JSON，不要解释，不要 Markdown。"
                        "字段：action、customer_name、phone、contact_name、limit。"
                        "action 只能是 query_customer、query_contacts、query_followups、unknown。"
                        "用户问客户资料/负责人/等级/电话时用 query_customer；"
                        "用户问联系人/联系方式/某某电话时用 query_contacts；"
                        "用户问最近跟进/沟通记录/拜访记录时用 query_followups。"
                    ),
                ),
                LLMMessage(role="user", content=user_text),
            ],
            temperature=0,
            response_format={"type": "json_object"},
        )
        try:
            response = await self.llm_client.complete(request)
            return self._parse_intent_json(response.content)
        except Exception as exc:
            logger.warning("CRM 查询大模型意图解析失败，使用规则兜底 error=%s", exc)
            return self._fallback_extract(user_text)

    def _parse_intent_json(self, content: str) -> ExtractedCrmQueryIntent:
        """把大模型 JSON 文本转换成查询意图对象。"""
        try:
            payload = json.loads(content)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", content, flags=re.S)
            if not match:
                raise
            payload = json.loads(match.group(0))
        if payload.get("limit") is None:
            payload.pop("limit", None)
        return ExtractedCrmQueryIntent.model_validate(payload)

    def _fallback_extract(self, user_text: str) -> ExtractedCrmQueryIntent:
        """大模型不可用时的保守兜底解析，保证查询接口仍能基本工作。"""
        action: QueryAction = "unknown"
        if any(word in user_text for word in ["跟进", "沟通记录", "拜访记录", "最近联系"]):
            action = "query_followups"
        elif any(word in user_text for word in ["联系人", "联系方式", "电话", "手机"]):
            action = "query_contacts"
        elif any(word in user_text for word in ["客户", "资料", "信息", "负责人", "等级"]):
            action = "query_customer"

        phone_match = re.search(r"1[3-9]\d{9}", user_text)
        return ExtractedCrmQueryIntent(
            action=action,
            customer_name=self._guess_customer_name(user_text),
            phone=phone_match.group(0) if phone_match else None,
            limit=self._guess_limit(user_text),
        )

    def _guess_customer_name(self, user_text: str) -> str | None:
        """从常见查询表达里粗略提取客户名称。"""
        cleaned = user_text.strip()
        patterns = [
            r"查(?:一下|询)?(.+?)(?:的)?(?:客户信息|客户资料|资料|信息|负责人|等级)",
            r"查(?:一下|询)?(.+?)(?:的)?(?:最近跟进|跟进记录|沟通记录|拜访记录|最近联系)",
            r"查(?:一下|询)?(.+?)(?:的)?(?:联系人|联系方式|电话|手机)",
            r"(.+?)(?:最近跟进|跟进记录|联系人|客户信息|客户资料)",
        ]
        for pattern in patterns:
            match = re.search(pattern, cleaned)
            if match:
                return match.group(1).strip(" ，,。？?")
        return None

    def _guess_limit(self, user_text: str) -> int:
        """从用户说法里提取最近 N 条，默认 5 条。"""
        match = re.search(r"最近\s*(\d+)\s*条", user_text)
        if not match:
            return 5
        return min(max(int(match.group(1)), 1), 20)

    def _query_customer_profile(self, customer_id: str, customer_name: str) -> CrmQueryResponse:
        profile = self.query_repository.get_customer_profile(customer_id)
        if not profile:
            return CrmQueryResponse(
                state="not_found",
                intent="query_customer",
                reply=f"客户“{customer_name}”已匹配，但没有查询到客户资料。",
                targetId=customer_id,
                targetName=customer_name,
            )
        return CrmQueryResponse(
            state="completed",
            intent="query_customer",
            reply=f"已查询到{customer_name}的客户资料。",
            targetId=customer_id,
            targetName=customer_name,
            result=profile.model_dump(by_alias=True),
        )

    def _query_contacts(self, customer_id: str, customer_name: str, limit: int) -> CrmQueryResponse:
        items = self.query_repository.list_customer_contacts(customer_id, limit=limit)
        return CrmQueryResponse(
            state="completed",
            intent="query_contacts",
            reply=f"已查询到{customer_name}的联系人信息。",
            targetId=customer_id,
            targetName=customer_name,
            result={"items": items, "count": len(items)},
        )

    def _query_followups(
        self,
        customer_id: str,
        customer_name: str,
        limit: int,
    ) -> CrmQueryResponse:
        items = self.query_repository.list_customer_followups(customer_id, limit=limit)
        return CrmQueryResponse(
            state="completed",
            intent="query_followups",
            reply=f"已查询到{customer_name}最近 {len(items)} 条跟进记录。",
            targetId=customer_id,
            targetName=customer_name,
            result={"items": items, "count": len(items)},
        )
