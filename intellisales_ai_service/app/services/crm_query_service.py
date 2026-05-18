import json
import logging
import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

from app.ai.base import LLMClient, LLMCompletionRequest, LLMMessage
from app.repositories.crm_query_repository import CrmQueryRepository
from app.repositories.crm_resolution_repository import CrmResolutionRepository, CustomerSearchHint
from app.schemas.crm_query import CrmQueryResponse
from app.schemas.crm_workflow import CrmCandidate, MissingField

logger = logging.getLogger("intellisales.crm_query")

QueryAction = Literal[
    "query_customer",
    "query_contacts",
    "query_followups",
    "query_leads_pool",
    "unknown",
]


@dataclass(frozen=True)
class CustomerResolutionResult:
    """Customer candidates plus normalized Java CRM rows when available."""

    candidates: list[CrmCandidate]
    java_items: list[dict[str, Any]] | None = None
    source: Literal["java", "local"] = "local"


class LeadPoolQueryTool(Protocol):
    """Minimal Java CRM lead pool query contract used by natural-language queries."""

    async def list_leads_pool_page(self, current: int = 1, size: int = 50) -> dict[str, Any]:
        """Return the Java CRM lead pool list response."""


class JavaCrmQueryTool(Protocol):
    """Original Java CRM query APIs used by customer/contact natural-language queries."""

    async def list_permission_customers(
        self,
        *,
        keyword: str | None = None,
        current: int = 1,
        size: int = 20,
        customer_type: str | None = None,
        category_id: str | None = None,
        org_id: str | None = None,
        data_permission: str | None = None,
    ) -> dict[str, Any]:
        """Return customers visible to the current Java CRM account."""

    async def list_contacts_page(
        self,
        *,
        customer_id: str | None = None,
        keyword: str | None = None,
        name: str | None = None,
        cellphone_no: str | None = None,
        telephone: str | None = None,
        email_addr: str | None = None,
        current: int = 1,
        size: int = 20,
    ) -> dict[str, Any]:
        """Return CRM contacts visible to the current Java CRM account."""


class ExtractedCrmQueryIntent(BaseModel):
    """大模型从自然语言中抽取出的 CRM 查询意图。"""

    action: QueryAction = "unknown"
    customer_name: str | None = None
    phone: str | None = None
    contact_name: str | None = None
    keyword: str | None = None
    scope: str = "all"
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
        lead_pool_service: LeadPoolQueryTool | None = None,
        java_crm_query_service: JavaCrmQueryTool | None = None,
    ) -> None:
        self.llm_client = llm_client
        self.resolution_repository = resolution_repository
        self.query_repository = query_repository
        self.lead_pool_service = lead_pool_service
        self.java_crm_query_service = java_crm_query_service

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
        if intent.action == "query_leads_pool":
            return await self._query_leads_pool(
                limit=intent.limit,
                keyword=intent.keyword,
                scope=intent.scope,
            )
        if intent.action == "query_contacts" and not intent.customer_name and (
            intent.phone or intent.contact_name or intent.keyword
        ):
            return await self._query_contacts_without_customer(intent)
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

        resolution = await self._resolve_customer_candidates(intent)
        candidates = resolution.candidates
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
            if resolution.java_items is not None:
                return self._build_java_customer_profile_response(
                    customer_id=candidate.id,
                    customer_name=candidate.name,
                    limit=intent.limit,
                    items=resolution.java_items,
                )
            return await self._query_customer_profile(
                candidate.id,
                candidate.name,
                intent.limit,
                prefer_java=False,
            )
        if intent.action == "query_contacts":
            return await self._query_contacts(
                customer_id=candidate.id,
                customer_name=candidate.name,
                limit=intent.limit,
                contact_name=intent.contact_name,
                phone=intent.phone,
                keyword=intent.keyword,
            )
        if intent.action == "query_followups":
            return self._query_followups(candidate.id, candidate.name, intent.limit)

        return CrmQueryResponse(
            state="unsupported",
            intent="unknown",
            reply="暂不支持这个查询类型。",
        )

    async def query_selected_customer(
        self,
        *,
        intent: str,
        customer_id: str,
        customer_name: str,
        limit: int = 5,
    ) -> CrmQueryResponse:
        """Run a query after the user selected a concrete customer candidate.

        This bypasses fuzzy customer resolution. It is used after the assistant
        has already shown a permission-scoped customer list and the user replies
        with an ordinal such as "2" or "2.四平".
        """
        normalized_limit = min(max(limit, 1), 20)
        if intent == "query_customer":
            return await self._query_customer_profile(
                customer_id,
                customer_name,
                normalized_limit,
            )
        if intent == "query_contacts":
            return await self._query_contacts(
                customer_id=customer_id,
                customer_name=customer_name,
                limit=normalized_limit,
            )
        if intent == "query_followups":
            return self._query_followups(customer_id, customer_name, normalized_limit)
        return CrmQueryResponse(
            state="unsupported",
            intent=intent or "unknown",
            reply="暂不支持这个查询类型。",
        )

    async def _resolve_customer_candidates(
        self,
        intent: ExtractedCrmQueryIntent,
    ) -> CustomerResolutionResult:
        """Resolve customers with Java CRM permission scope before local fallback."""
        keyword = (intent.customer_name or intent.phone or "").strip()
        if self.java_crm_query_service and keyword:
            try:
                java_response = await self.java_crm_query_service.list_permission_customers(
                    keyword=keyword,
                    current=1,
                    size=min(max(intent.limit, 10), 20),
                )
                items = [
                    self._normalize_customer_record(record)
                    for record in self._extract_java_records(java_response)
                    if isinstance(record, dict)
                ]
                candidates = [
                    self._java_customer_item_to_candidate(item, intent)
                    for item in items
                    if item.get("customerId") and item.get("customerName")
                ]
                return CustomerResolutionResult(
                    candidates=candidates,
                    java_items=items,
                    source="java",
                )
            except Exception as exc:
                logger.warning(
                    "Java CRM 权限客户解析失败，回落本地客户解析 keyword=%s error=%s",
                    keyword,
                    exc,
                )

        return CustomerResolutionResult(
            candidates=self.resolution_repository.resolve_customer(
                CustomerSearchHint(name=intent.customer_name, phone=intent.phone),
            ),
            source="local",
        )

    async def _extract_intent(self, user_text: str) -> ExtractedCrmQueryIntent:
        """调用大模型抽取查询意图，失败时使用规则兜底。"""
        request = LLMCompletionRequest(
            messages=[
                LLMMessage(
                    role="system",
                    content=(
                        "你是 CRM 查询助手的意图抽取器，只输出 JSON，不要解释，不要 Markdown。"
                        "字段：action、customer_name、phone、contact_name、keyword、scope、limit。"
                        "action 只能是 query_customer、query_contacts、"
                        "query_followups、query_leads_pool、unknown。"
                        "用户问客户资料/负责人/等级/电话时用 query_customer；"
                        "用户问联系人/联系方式/某某电话时用 query_contacts；"
                        "用户问最近跟进/沟通记录/拜访记录时用 query_followups。"
                        "用户问线索池、线索列表、最新线索时用 query_leads_pool。"
                        "查询某个线索时把公司名、联系人名等查询词放入 keyword。"
                        "用户说我新增的、我新建的、我录入的线索时 scope 输出 created_by_me。"
                    ),
                ),
                LLMMessage(role="user", content=user_text),
            ],
            temperature=0,
            response_format={"type": "json_object"},
        )
        try:
            response = await self.llm_client.complete(request)
            intent = self._parse_intent_json(response.content)
            if intent.action != "unknown":
                return self._refine_extracted_intent(user_text, intent)
            fallback_intent = self._fallback_extract(user_text)
            return fallback_intent if fallback_intent.action != "unknown" else intent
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

    def _refine_extracted_intent(
        self,
        user_text: str,
        intent: ExtractedCrmQueryIntent,
    ) -> ExtractedCrmQueryIntent:
        """修正大模型抽取出的泛化线索关键词，避免把“新增/线索池”等词当查询实体。"""
        fallback_intent = self._fallback_extract(user_text)
        if intent.action != "query_leads_pool":
            update: dict[str, Any] = {}
            for field_name in ("customer_name", "phone", "contact_name", "keyword"):
                if (
                    field_name == "customer_name"
                    and intent.action == "query_contacts"
                    and (intent.phone or intent.contact_name or intent.keyword)
                ):
                    continue
                if not getattr(intent, field_name) and getattr(fallback_intent, field_name):
                    update[field_name] = getattr(fallback_intent, field_name)
            if not intent.limit and fallback_intent.limit:
                update["limit"] = fallback_intent.limit
            return intent.model_copy(update=update) if update else intent

        llm_keyword = self._clean_lead_keyword(intent.keyword or "")
        fallback_keyword = fallback_intent.keyword
        if fallback_keyword and (
            not llm_keyword
            or self._is_generic_lead_keyword(llm_keyword)
            or len(fallback_keyword) > len(llm_keyword)
        ):
            llm_keyword = fallback_keyword
        if llm_keyword and self._is_generic_lead_keyword(llm_keyword):
            llm_keyword = None

        scope = intent.scope
        if fallback_intent.scope != "all":
            scope = fallback_intent.scope
        elif scope not in {"all", "created_by_me", "owned_by_me"}:
            scope = "all"

        return intent.model_copy(
            update={
                "keyword": llm_keyword,
                "scope": scope,
                "limit": intent.limit or fallback_intent.limit,
            }
        )

    def _fallback_extract(self, user_text: str) -> ExtractedCrmQueryIntent:
        """大模型不可用时的保守兜底解析，保证查询接口仍能基本工作。"""
        action: QueryAction = "unknown"
        lead_query_words = ["线索池", "线索列表", "最新线索", "查线索", "查询线索", "找线索"]
        query_verbs = ["查", "查询", "查看", "看看", "找", "搜索"]
        if any(word in user_text for word in lead_query_words) or (
            "线索" in user_text and any(word in user_text for word in query_verbs)
        ):
            action = "query_leads_pool"
        elif any(word in user_text for word in ["跟进", "沟通记录", "拜访记录", "最近联系"]):
            action = "query_followups"
        elif any(word in user_text for word in ["联系人", "联系方式", "电话", "手机"]):
            action = "query_contacts"
        elif any(word in user_text for word in ["客户", "资料", "信息", "负责人", "等级"]):
            action = "query_customer"

        phone_match = re.search(r"1[3-9]\d{9}", user_text)
        phone_prefix_match = re.search(
            r"(?:手机号码|手机号|手机|电话号码|电话|号码)\s*(\d{3,10})\s*(?:开头|起头|号段)?",
            user_text,
        )
        phone = phone_match.group(0) if phone_match else None
        if not phone and action == "query_contacts" and phone_prefix_match:
            phone = phone_prefix_match.group(1)
        customer_name = self._guess_customer_name(user_text)
        if action == "query_contacts" and phone and self._looks_like_phone_only_contact_query(
            user_text
        ):
            customer_name = None
        return ExtractedCrmQueryIntent(
            action=action,
            customer_name=customer_name,
            phone=phone,
            keyword=self._guess_lead_keyword(user_text) if action == "query_leads_pool" else None,
            scope=self._guess_lead_scope(user_text) if action == "query_leads_pool" else "all",
            limit=self._guess_limit(user_text),
        )

    def _looks_like_phone_only_contact_query(self, user_text: str) -> bool:
        """Detect contact searches by phone number/prefix without a named customer."""
        return bool(
            re.search(
                r"(?:查|查询|找|搜索|看看|查看)?.*"
                r"(?:手机号码|手机号|手机|电话号码|电话|号码)\s*\d{3,11}\s*"
                r"(?:开头|起头|号段)?(?:的)?联系人",
                user_text,
            )
        )

    def _guess_customer_name(self, user_text: str) -> str | None:
        """从常见查询表达里粗略提取客户名称。"""
        cleaned = user_text.strip()
        patterns = [
            r"查(?:一下|询|查看)?(.+?)(?:这个|该|这个)?客户(?:$|[，,。？?\s])",
            r"查询(.+?)(?:这个|该|这个)?客户(?:$|[，,。？?\s])",
            r"查(?:一下|询)?(.+?)(?:的)?(?:客户信息|客户资料|资料|信息|负责人|等级)",
            r"查(?:一下|询)?(.+?)(?:的)?(?:最近跟进|跟进记录|沟通记录|拜访记录|最近联系)",
            r"查(?:一下|询)?(.+?)(?:的)?(?:联系人|联系方式|电话|手机)",
            r"(.+?)(?:最近跟进|跟进记录|联系人|客户信息|客户资料)",
        ]
        for pattern in patterns:
            match = re.search(pattern, cleaned)
            if match:
                value = self._clean_customer_query_name(match.group(1))
                if value:
                    return value
        return None

    def _clean_customer_query_name(self, value: str) -> str | None:
        """Clean spoken query particles around a customer name."""
        cleaned = value.strip(" ，,。？?")
        cleaned = re.sub(r"^(帮我|麻烦|请|给我|查一下|查询|查|看一下|看看|查看)", "", cleaned)
        cleaned = re.sub(r"(的|这个|该)$", "", cleaned)
        cleaned = cleaned.strip(" ，,。？?")
        return cleaned or None

    def _guess_limit(self, user_text: str) -> int:
        """从用户说法里提取最近 N 条，默认 5 条。"""
        number_matches = re.findall(r"(?:最近|最新)?\s*(\d+)\s*条?", user_text)
        if number_matches:
            return min(max(int(number_matches[-1]), 1), 20)
        chinese_number_map = {
            "一": 1,
            "二": 2,
            "两": 2,
            "三": 3,
            "四": 4,
            "五": 5,
            "六": 6,
            "七": 7,
            "八": 8,
            "九": 9,
            "十": 10,
        }
        chinese_matches = re.findall(
            r"(?:最近|最新)?\s*([一二两三四五六七八九十])\s*条?",
            user_text,
        )
        if chinese_matches:
            return chinese_number_map[chinese_matches[-1]]
        return 5

    def _guess_lead_scope(self, user_text: str) -> str:
        """Extract the lead query scope from first-person wording."""
        created_words = ["新建", "新增", "录入", "创建"]
        if "我" in user_text and any(word in user_text for word in created_words):
            return "created_by_me"
        if "我" in user_text and any(word in user_text for word in ["负责", "跟进"]):
            return "owned_by_me"
        return "all"

    def _guess_lead_keyword(self, user_text: str) -> str | None:
        """Extract a lead keyword such as company or contact name from the query text."""
        for marker in ["就是", "是"]:
            if marker in user_text:
                keyword = self._clean_lead_keyword(user_text.rsplit(marker, 1)[-1])
                if keyword and not self._is_generic_lead_keyword(keyword):
                    return keyword
        patterns = [
            r"(?:有关|关于)(?:那个|那条)?(.+?)(?:的)?(?:那一个|那个|那条|这条)?线索",
            r"(?:查询|查一下|查|查看|看看|找|搜索)(?:一下)?(?:最近|最新)?(?:的)?"
            r"(?:有关|关于)?(?:那个|那条)?(.+?)(?:的)?(?:那一个|那个|那条|这条)?线索",
            r"(?:就是|是)(?:那个|那条)?(.+?)(?:的)?(?:那一个|那个|那条)",
            r"(?:就是|是)(?:那个|那条)?(.+?)(?:的)?(?:线索池|线索)",
            r"线索(?:里|中)?(?:有没有|是否有)?(.+)",
        ]
        for pattern in patterns:
            match = re.search(pattern, user_text)
            if match:
                keyword = self._clean_lead_keyword(match.group(1))
                if keyword:
                    return keyword
        return None

    def _clean_lead_keyword(self, value: str) -> str | None:
        """Remove generic query words and return a meaningful lead keyword."""
        keyword = value.strip(" ，。？！?呢啊")
        for token in [
            "我新建的",
            "我新增的",
            "我录入的",
            "我创建的",
            "新增",
            "新建",
            "最近",
            "最新的",
            "最新",
            "有关",
            "关于",
            "那个",
            "那条",
            "线索池",
            "线索列表",
            "线索",
            "词",
            "一条",
            "两条",
            "二条",
            "三条",
            "四条",
            "五条",
            "六条",
            "七条",
            "八条",
            "九条",
            "十条",
        ]:
            keyword = keyword.replace(token, "")
        keyword = re.sub(r"\d+\s*条?", "", keyword).strip(" ，。？！?呢啊")
        keyword = re.sub(r"(的|那个|那一个|那条|这一条|这条)+$", "", keyword).strip(
            " ，。？！?呢啊"
        )
        return keyword or None

    def _is_generic_lead_keyword(self, keyword: str) -> bool:
        """判断关键词是否只是查询泛词，不能直接作为线索搜索条件。"""
        normalized = keyword.strip(" ，。？！?呢啊")
        generic_words = {
            "",
            "新增",
            "新建",
            "录入",
            "创建",
            "最近新增",
            "最近新建",
            "最近录入",
            "线索",
            "线索池",
            "池",
            "池啊",
            "一下",
            "查一下",
            "查询",
            "查",
            "那个",
            "那一个",
        }
        return normalized in generic_words

    async def _query_leads_pool(
        self,
        limit: int,
        keyword: str | None = None,
        scope: str = "all",
    ) -> CrmQueryResponse:
        """Query Java CRM lead pool records and normalize DDP fields for the mini app."""
        if not self.lead_pool_service:
            return CrmQueryResponse(
                state="unsupported",
                intent="query_leads_pool",
                reply="线索池查询还没有配置 Java CRM 查询服务，请先检查后端依赖装配。",
            )

        normalized_keyword = (keyword or "").strip()
        normalized_scope = scope if scope in {"all", "created_by_me", "owned_by_me"} else "all"
        page_size = (
            50
            if normalized_keyword or normalized_scope != "all"
            else min(max(limit, 1), 20)
        )
        java_response = await self.lead_pool_service.list_leads_pool_page(
            current=1,
            size=page_size,
        )
        data = java_response.get("data") if isinstance(java_response, dict) else {}
        data = data if isinstance(data, dict) else {}
        raw_records = data.get("records") if isinstance(data.get("records"), list) else []
        normalized_items = [
            self._normalize_lead_pool_record(record)
            for record in raw_records[:page_size]
            if isinstance(record, dict)
        ]
        filtered_items = self._filter_lead_pool_items(
            normalized_items,
            keyword=normalized_keyword,
            scope=normalized_scope,
        )
        items = filtered_items[: min(max(limit, 1), 20)]
        total = data.get("total")
        return CrmQueryResponse(
            state="completed",
            intent="query_leads_pool",
            reply=self._build_leads_pool_reply_prefix(
                count=len(items),
                keyword=normalized_keyword,
                scope=normalized_scope,
            ),
            result={
                "items": items,
                "count": len(items),
                "total": total if isinstance(total, int) else len(items),
                "current": data.get("current") or 1,
                "size": data.get("size") or page_size,
                "keyword": normalized_keyword,
                "scope": normalized_scope,
                "candidateCount": len(normalized_items),
            },
        )

    def _filter_lead_pool_items(
        self,
        items: list[dict[str, Any]],
        *,
        keyword: str,
        scope: str,
    ) -> list[dict[str, Any]]:
        """Filter Java CRM lead candidates by keyword and lightweight scope."""
        scoped_items = items
        if scope == "created_by_me":
            # Java CRM already applies the current token's permission scope on this list.
            # We keep all rows here until the original API exposes a reliable creator field.
            scoped_items = items
        elif scope == "owned_by_me":
            scoped_items = items
        if not keyword:
            return scoped_items
        scored_items = [
            (self._score_lead_keyword(item, keyword), item)
            for item in scoped_items
        ]
        matched = [(score, item) for score, item in scored_items if score > 0]
        matched.sort(key=lambda pair: pair[0], reverse=True)
        return [item for _, item in matched]

    def _score_lead_keyword(self, item: dict[str, Any], keyword: str) -> int:
        """Score how strongly a normalized lead item matches the user's keyword."""
        fields = [
            "company",
            "contactName",
            "sourceName",
            "levelName",
            "busiTypeName",
            "busiLineName",
            "ownerName",
            "groupName",
            "stateName",
            "typeName",
        ]
        normalized_keyword = self._normalize_match_text(keyword)
        score = 0
        for field in fields:
            value = str(item.get(field) or "")
            normalized_value = self._normalize_match_text(value)
            if not normalized_value or not normalized_keyword:
                continue
            if normalized_value == normalized_keyword:
                score += 20
            elif normalized_keyword in normalized_value:
                score += 10
            elif normalized_value in normalized_keyword:
                score += 5
            elif field in {"company", "contactName"}:
                score += self._score_soft_keyword_match(normalized_value, normalized_keyword)
        return score

    def _score_soft_keyword_match(self, value: str, keyword: str) -> int:
        """处理 ASR 错听后的轻量模糊匹配。

        这里不让大模型在候选列表里自由猜测，而是做受控模糊：
        - 字符相似度足够高时给分。
        - 公司常见业务后缀一致时给少量分，例如“视频软件”命中“四平软件”。
        """
        if len(value) < 2 or len(keyword) < 2:
            return 0
        ratio = SequenceMatcher(None, value, keyword).ratio()
        if ratio >= 0.72:
            return 8
        if self._has_same_business_suffix(value, keyword):
            return 6
        return 0

    def _has_same_business_suffix(self, value: str, keyword: str) -> bool:
        """判断公司关键词是否共享足够明确的业务后缀。"""
        suffixes = [
            "软件",
            "科技",
            "智能",
            "重工",
            "物流",
            "电器",
            "大学",
            "实业",
            "矿业",
            "集团",
            "医院",
            "学校",
        ]
        return any(value.endswith(suffix) and keyword.endswith(suffix) for suffix in suffixes)

    def _normalize_match_text(self, value: str) -> str:
        """归一化查询关键词和候选字段，减少标点、空格造成的漏匹配。"""
        return re.sub(r"[\s，。、“”\"'（）()【】\[\]：:；;_-]", "", value).lower()

    def _build_leads_pool_reply_prefix(self, count: int, keyword: str, scope: str) -> str:
        """Build a friendly lead pool query summary."""
        scope_text = {
            "created_by_me": "我新建的",
            "owned_by_me": "我负责的",
            "all": "",
        }.get(scope, "")
        keyword_text = f"匹配“{keyword}”的" if keyword else "最新"
        prefix = f"{scope_text}{keyword_text}" if scope_text else keyword_text
        return f"已查询到线索池中{prefix} {count} 条线索。"

    def _normalize_lead_pool_record(self, record: dict[str, Any]) -> dict[str, Any]:
        """Normalize known Java CRM DDP lead fields into stable response keys."""
        return {
            "leadId": self._first_text(record, ["id"]),
            "company": self._first_text(
                record,
                [
                    "company",
                    "company#",
                    "60aa03051bddb2c29463e30842776d29",
                ],
            ),
            "contactName": self._first_text(
                record,
                [
                    "name",
                    "name#",
                    "342f5bc84149a168e431cb6d61a4b23c",
                ],
            ),
            "mobilePhone": self._first_text(
                record,
                ["mobilePhone", "mobile_phone", "mobilePhone#"],
            ),
            "phone": self._first_text(record, ["phone", "phone#"]),
            "email": self._first_text(record, ["email", "email#"]),
            "sourceName": self._first_text(record, ["source#", "sourceName"]),
            "marketActivityTypeName": self._first_text(
                record,
                ["marketActivityType#", "marketActivityTypeName"],
            ),
            "marketActivityName": self._first_text(record, ["marketActivityName"]),
            "onlineChannelName": self._first_text(record, ["onlineChannel#", "onlineChannelName"]),
            "levelName": self._first_text(record, ["level#", "levelName"]),
            "busiTypeName": self._first_text(record, ["busiType#", "busiTypeName"]),
            "busiLineName": self._first_text(record, ["busiLine#", "busiLineName"]),
            "businessName": self._first_text(record, ["business#", "businessName"]),
            "classificationName": self._first_text(
                record,
                ["classification#", "classificationName"],
            ),
            "ownerName": self._first_text(record, ["owner#identityName", "ownerName"]),
            "groupName": self._first_text(record, ["leadsTheirGroup#orgName", "groupName"]),
            "leadsOrgName": self._first_text(record, ["leadsOrg#orgName", "leadsOrgName"]),
            "stateName": self._first_text(record, ["state#stateName", "stateName"]),
            "typeName": self._first_text(record, ["type#typeName", "typeName"]),
            "department": self._first_text(record, ["department", "department#"]),
            "job": self._first_text(record, ["job", "job#"]),
            "area": self._first_text(record, ["area", "area#"]),
            "detailedAddress": self._first_text(record, ["detailedAddress", "address"]),
            "remark": self._first_text(record, ["remark"]),
            "createdAt": self._first_text(
                record,
                [
                    "createdAt",
                    "createTime",
                    "06962e4d1e7c44add17eb1904fd51ea3",
                ],
            ),
        }

    def _first_text(self, record: dict[str, Any], keys: list[str]) -> str:
        """Return the first non-empty text value from a Java CRM record."""
        for key in keys:
            value = record.get(key)
            if value not in (None, ""):
                return str(value)
        return ""

    async def _query_customer_profile(
        self,
        customer_id: str,
        customer_name: str,
        limit: int,
        *,
        prefer_java: bool = True,
    ) -> CrmQueryResponse:
        if prefer_java and self.java_crm_query_service:
            java_response = await self.java_crm_query_service.list_permission_customers(
                keyword=customer_name,
                current=1,
                size=min(max(limit, 1), 20),
            )
            records = self._extract_java_records(java_response)
            items = [
                self._normalize_customer_record(record)
                for record in records
                if isinstance(record, dict)
            ]
            if items:
                return self._build_java_customer_profile_response(
                    customer_id=customer_id,
                    customer_name=customer_name,
                    limit=limit,
                    items=items,
                )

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

    async def _query_contacts(
        self,
        customer_id: str,
        customer_name: str,
        limit: int,
        contact_name: str | None = None,
        phone: str | None = None,
        keyword: str | None = None,
    ) -> CrmQueryResponse:
        if self.java_crm_query_service:
            java_response = await self.java_crm_query_service.list_contacts_page(
                customer_id=customer_id,
                keyword=keyword,
                name=contact_name,
                cellphone_no=phone,
                current=1,
                size=min(max(limit, 1), 20),
            )
            items = [
                self._normalize_contact_record(record)
                for record in self._extract_java_records(java_response)
                if isinstance(record, dict)
            ]
            return CrmQueryResponse(
                state="completed",
                intent="query_contacts",
                reply=f"已查询到{customer_name}的联系人信息。",
                targetId=customer_id,
                targetName=customer_name,
                result={"items": items, "count": len(items)},
            )

        items = self.query_repository.list_customer_contacts(customer_id, limit=limit)
        return CrmQueryResponse(
            state="completed",
            intent="query_contacts",
            reply=f"已查询到{customer_name}的联系人信息。",
            targetId=customer_id,
            targetName=customer_name,
            result={"items": items, "count": len(items)},
        )

    async def _query_contacts_without_customer(
        self,
        intent: ExtractedCrmQueryIntent,
    ) -> CrmQueryResponse:
        if not self.java_crm_query_service:
            return CrmQueryResponse(
                state="need_more_info",
                intent=intent.action,
                reply="查询联系人前还需要客户名称，或配置原 CRM 联系人查询接口。",
                missingFields=[
                    MissingField(
                        field="customer_name",
                        label="客户名称",
                        question="你想查询哪个客户下的联系人？",
                    )
                ],
            )

        java_response = await self.java_crm_query_service.list_contacts_page(
            keyword=intent.keyword,
            name=intent.contact_name,
            cellphone_no=intent.phone,
            current=1,
            size=min(max(intent.limit, 1), 20),
        )
        items = [
            self._normalize_contact_record(record)
            for record in self._extract_java_records(java_response)
            if isinstance(record, dict)
        ]
        return CrmQueryResponse(
            state="completed",
            intent="query_contacts",
            reply=f"已查询到匹配条件的 {len(items)} 个联系人。",
            result={"items": items, "count": len(items)},
        )

    def _extract_java_records(self, response: dict[str, Any]) -> list[dict[str, Any]]:
        data = response.get("data") if isinstance(response, dict) else None
        if isinstance(data, dict):
            records = data.get("records") or data.get("list") or data.get("rows") or []
        elif isinstance(data, list):
            records = data
        else:
            records = []
        return [record for record in records if isinstance(record, dict)]

    def _normalize_customer_record(self, record: dict[str, Any]) -> dict[str, Any]:
        return {
            "customerId": self._first_text(record, ["id", "customerId"]),
            "customerName": self._first_text(record, ["name", "customerName", "name#"]),
            "uniqueCode": self._first_text(record, ["uniqueCode", "unique_code"]),
            "ownerId": self._first_text(record, ["owner", "ownerId"]),
            "ownerName": self._first_text(record, ["ownerName", "owner#identityName"]),
            "deptId": self._first_text(record, ["deptId", "dept_id"]),
            "deptName": self._first_text(record, ["deptName", "deptId#orgName"]),
            "customerLevel": self._first_text(
                record,
                ["customerLevel#", "customerLevelName", "customerLevel"],
            ),
            "industry": self._first_text(record, ["industry#", "industryName", "industry"]),
            "phone": self._first_text(record, ["cellphoneNo", "phone", "mobilePhone"]),
            "tel": self._first_text(record, ["telNo", "tel", "telephone"]),
            "email": self._first_text(record, ["emailAddr", "email"]),
            "latestFollowupTime": self._first_text(
                record,
                ["latestFollowupTime", "latest_followup_time"],
            ),
            "contactCount": int(record.get("contactCount") or 0),
            "followupCount": int(record.get("followupCount") or 0),
        }

    def _java_customer_item_to_candidate(
        self,
        item: dict[str, Any],
        intent: ExtractedCrmQueryIntent,
    ) -> CrmCandidate:
        customer_name = str(item.get("customerName") or "")
        query_name = intent.customer_name or ""
        matched_by: list[str] = []
        confidence = 0.92
        if query_name and customer_name == query_name:
            matched_by.append("java_name_exact")
            confidence = 0.96
        elif query_name and self._normalize_match_text(query_name) in self._normalize_match_text(
            customer_name
        ):
            matched_by.append("java_name_contains")
        elif intent.phone and intent.phone in str(item.get("phone") or item.get("tel") or ""):
            matched_by.append("java_phone_contains")
        else:
            matched_by.append("java_permission_result")

        return CrmCandidate(
            id=str(item.get("customerId") or ""),
            name=customer_name,
            ownerId=item.get("ownerId") or None,
            ownerName=item.get("ownerName") or None,
            deptId=item.get("deptId") or None,
            phone=item.get("phone") or None,
            tel=item.get("tel") or None,
            latestFollowupTime=item.get("latestFollowupTime") or None,
            contactCount=int(item.get("contactCount") or 0),
            confidence=confidence,
            matchedBy=matched_by,
        )

    def _build_java_customer_profile_response(
        self,
        *,
        customer_id: str,
        customer_name: str,
        limit: int,
        items: list[dict[str, Any]],
    ) -> CrmQueryResponse:
        limited_items = items[: min(max(limit, 1), 20)]
        first_item = self._select_best_customer_item(
            limited_items or items,
            customer_id=customer_id,
            customer_name=customer_name,
        )
        result = {**first_item, "items": limited_items, "count": len(limited_items)}
        display_name = first_item.get("customerName") or customer_name
        return CrmQueryResponse(
            state="completed",
            intent="query_customer",
            reply=f"已查询到{display_name}的客户资料。",
            targetId=first_item.get("customerId") or customer_id,
            targetName=display_name,
            result=result,
        )

    def _normalize_contact_record(self, record: dict[str, Any]) -> dict[str, Any]:
        return {
            "contactId": self._first_text(record, ["id", "contactId"]),
            "contactName": self._first_text(record, ["name", "contactName", "name#"]),
            "customerId": self._first_text(record, ["customerId", "customer_id"]),
            "customerName": self._first_text(record, ["customerName", "customerId#name"]),
            "position": self._first_text(record, ["position", "position#"]),
            "phone": self._first_text(record, ["cellphoneNo", "phone", "mobilePhone"]),
            "tel": self._first_text(record, ["telephone", "tel", "telNo"]),
            "emailAddr": self._first_text(record, ["emailAddr", "email"]),
            "ownerName": self._first_text(record, ["ownerName", "owner#identityName"]),
        }

    def _select_best_customer_item(
        self,
        items: list[dict[str, Any]],
        *,
        customer_id: str,
        customer_name: str,
    ) -> dict[str, Any]:
        for item in items:
            if item.get("customerId") == customer_id:
                return item
        for item in items:
            if item.get("customerName") == customer_name:
                return item
        return items[0]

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
