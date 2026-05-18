import json
import logging
import re
from dataclasses import dataclass
from datetime import datetime
from inspect import isawaitable
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.ai.base import LLMClient, LLMCompletionRequest, LLMMessage
from app.repositories.crm_metadata_repository import CrmMetadataRepository
from app.repositories.crm_resolution_repository import CrmResolutionRepository, CustomerSearchHint
from app.schemas.crm_workflow import (
    CrmCandidate,
    CrmWorkflowPreviewResponse,
    MissingField,
)
from app.utils.id_generator import generate_prefixed_id

logger = logging.getLogger("intellisales.crm_workflow")


@dataclass(frozen=True)
class CrmWorkflowDefaults:
    """CRM workflow 预览阶段使用的默认业务选项。"""

    customer_type_id: str
    customer_category_id: str


IntentAction = Literal[
    "create_customer",
    "create_lead",
    "update_customer",
    "create_contact",
    "create_followup",
    "unknown",
]


class ExtractedCrmIntent(BaseModel):
    """大模型从自然语言中抽取出的 CRM workflow 意图。"""

    action: IntentAction = "unknown"
    customer_name: str | None = None
    contact_name: str | None = None
    phone: str | None = None
    owner_hint: str | None = None
    followup_content: str | None = None
    followup_time: str | None = None
    fields: dict[str, Any] = Field(default_factory=dict)

    model_config = ConfigDict(extra="ignore")


class CrmWorkflowService:
    """CRM 语音/文本助手 workflow。

    这个服务是 workflow，不是 agent：模型只负责抽取意图和线索，
    后端固定执行候选解析、缺字段判断、确认预览，不允许模型直接写库。
    """

    def __init__(
        self,
        llm_client: LLMClient,
        resolution_repository: CrmResolutionRepository,
        metadata_repository: CrmMetadataRepository | None = None,
        defaults: CrmWorkflowDefaults | None = None,
        lead_metadata_service: Any | None = None,
        current_user_service: Any | None = None,
        permission_customer_resolver: Any | None = None,
    ) -> None:
        self.llm_client = llm_client
        self.resolution_repository = resolution_repository
        self.metadata_repository = metadata_repository
        self.defaults = defaults
        self.lead_metadata_service = lead_metadata_service
        self.current_user_service = current_user_service
        self.permission_customer_resolver = permission_customer_resolver

    async def preview(self, user_text: str) -> CrmWorkflowPreviewResponse:
        """根据用户输入生成前端可展示的 workflow 预览。"""
        intent = await self._extract_intent(user_text)
        logger.info("CRM workflow 意图解析完成 text=%s intent=%s", user_text, intent.model_dump())

        if intent.action == "create_lead":
            return await self._preview_lead_create(intent, user_text)
        if intent.action == "create_customer":
            return await self._preview_customer_create(intent, user_text)
        if intent.action == "update_customer":
            return await self._preview_customer_update(intent)
        if intent.action == "create_contact":
            return await self._preview_contact_create(intent, user_text)
        if intent.action == "create_followup":
            return await self._preview_followup_create(intent, user_text)

        return CrmWorkflowPreviewResponse(
            state="unsupported",
            intent="unknown",
            reply="我还不能确定你要新增、修改客户，还是记录跟进。请换一种说法再试一次。",
            action=None,
        )

    async def patch_lead_create(
        self,
        current_fields: dict,
        user_text: str,
    ) -> CrmWorkflowPreviewResponse:
        """补充或修正当前新增线索草稿，并重新生成确认卡。"""
        patch_fields = await self._extract_lead_patch(user_text)
        merged_fields = self._merge_lead_patch_fields(current_fields, patch_fields)
        return await self._preview_lead_create(
            ExtractedCrmIntent(
                action="create_lead",
                customer_name=merged_fields.get("company"),
                contact_name=merged_fields.get("name") or merged_fields.get("contact_name"),
                phone=merged_fields.get("mobile_phone") or merged_fields.get("mobilePhone"),
                fields=merged_fields,
            ),
            user_text,
        )

    async def _extract_lead_patch(self, user_text: str) -> dict[str, Any]:
        """从用户补充语句中抽取要覆盖到当前线索草稿的字段。"""
        request = LLMCompletionRequest(
            messages=[
                LLMMessage(
                    role="system",
                    content=(
                        "你是 CRM 新增线索草稿的字段修正器，只输出 JSON。"
                        "用户正在补充或修改上一张新增线索确认卡，不要重新判断成查询。"
                        "输出格式：{\"fields\": {...}}。"
                        "可用字段包括 name、company、source、level、busi_type、busi_line、"
                        "their_pool、leads_their_group、phone、mobile_phone、remark、"
                        "market_activity_type、market_activity_name、online_channel、title、"
                        "business、classification、department、job、email、area、detailed_address。"
                        "如果用户说网络营销、线上、官网、抖音、百度等渠道，"
                        "source 应抽取为网络营销，渠道写入 online_channel。"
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
            fields = dict(intent.fields or {})
            if intent.contact_name and not fields.get("name"):
                fields["name"] = intent.contact_name
            if intent.phone and not fields.get("mobile_phone"):
                fields["mobile_phone"] = intent.phone
            return fields
        except Exception as exc:
            logger.warning("新增线索草稿补充解析失败，使用规则兜底 error=%s", exc)
            return self._fallback_extract_lead_fields(user_text)

    def _merge_lead_patch_fields(
        self,
        current_fields: dict[str, Any],
        patch_fields: dict[str, Any],
    ) -> dict[str, Any]:
        """合并当前草稿和用户补充字段，补充字段优先。"""
        merged = dict(current_fields)
        normalized_patch = self._normalize_lead_patch_fields(patch_fields)
        for key, value in normalized_patch.items():
            if value is None:
                continue
            if isinstance(value, str) and not value.strip():
                continue
            merged[key] = value
        return merged

    def _normalize_lead_patch_fields(self, fields: dict[str, Any]) -> dict[str, Any]:
        """把大模型可能输出的字段名规整为预览服务可识别的字段名。"""
        alias_map = {
            "busiType": "busi_type",
            "busiTypeName": "busi_type",
            "busiLine": "busi_line",
            "busiLineName": "busi_line",
            "theirPool": "their_pool",
            "theirPoolName": "their_pool",
            "leadsTheirGroup": "leads_their_group",
            "leadsTheirGroupName": "leads_their_group",
            "marketActivityType": "market_activity_type",
            "marketActivityTypeName": "market_activity_type",
            "marketActivityName": "market_activity_name",
            "onlineChannel": "online_channel",
            "onlineChannelName": "online_channel",
            "mobilePhone": "mobile_phone",
            "contactName": "name",
        }
        normalized: dict[str, Any] = {}
        for key, value in fields.items():
            normalized[alias_map.get(key, key)] = value
        return normalized

    async def _extract_intent(self, user_text: str) -> ExtractedCrmIntent:
        """调用大模型抽取结构化意图，失败时用保守规则兜底。"""
        request = LLMCompletionRequest(
            messages=[
                LLMMessage(
                    role="system",
                    content=(
                        "你是 CRM 语音助手的意图抽取器，只输出 JSON。"
                        "不要解释，不要 Markdown。字段："
                        "action 可选 create_customer/update_customer/create_contact/"
                        "create_followup/create_lead/unknown；customer_name、contact_name、phone、"
                        "owner_hint、followup_content、followup_time、fields。"
                        "fields 用于保存要新增或修改的字段。"
                        "如果用户明确说记一条跟进、记录跟进、新增跟进、给客户记跟进，"
                        "或描述已拜访/沟通某个客户并安排下次跟进，action 必须是 create_followup，"
                        "即使句子里出现拜访、采购、报价等线索词。"
                        "如果用户说新增线索、录入线索、线索公海池，action 必须是 create_lead。"
                        "如果用户描述新拜访、新认识、展会认识、客户有采购或购买意向，"
                        "并且没有明确说明这是已存在客户的跟进记录，action 也优先使用 create_lead。"
                        "新增线索的联系人姓名可以放在 contact_name，"
                        "也可以放在 fields.contact_name。"
                        "展会、展销会、博览会这类来源语义应抽取为 source=市场活动；"
                        "如果出现具体活动名，例如西博城展销会，"
                        "可以写入 market_activity_name 或 remark。"
                        "新增线索 fields 尽量包含：name、company、source、level、busi_type、"
                        "busi_line、their_pool、leads_their_group、phone、mobile_phone、remark、"
                        "market_activity_type、market_activity_name、online_channel、title、business、"
                        "classification、department、job、email、area、detailed_address。"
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
            return self._correct_explicit_followup_intent(user_text, intent)
        except Exception as exc:
            logger.warning("CRM workflow 大模型意图解析失败，使用规则兜底 error=%s", exc)
            return self._fallback_extract(user_text)

    def _parse_intent_json(self, content: str) -> ExtractedCrmIntent:
        """把大模型 JSON 文本转换成受控的意图对象。"""
        try:
            payload = json.loads(content)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", content, flags=re.S)
            if not match:
                raise
            payload = json.loads(match.group(0))
        return ExtractedCrmIntent.model_validate(payload)

    def _fallback_extract(self, user_text: str) -> ExtractedCrmIntent:
        """大模型解析失败时的保守兜底，保证 workflow 不会直接写库。"""
        action: IntentAction = "unknown"
        lead_words = [
            "新增线索",
            "新建线索",
            "录入线索",
            "线索公海",
            "展销会",
            "展会",
            "博览会",
            "有意向",
            "意向购买",
            "采购",
            "购买",
        ]
        if self._looks_like_followup_create(user_text):
            action = "create_followup"
        elif any(word in user_text for word in lead_words):
            action = "create_lead"
        elif any(word in user_text for word in ["新增客户", "新建客户", "录入客户"]):
            action = "create_customer"
        elif any(word in user_text for word in ["改", "修改", "更新", "客户等级"]):
            action = "update_customer"
        elif any(word in user_text for word in ["联系人", "陈总", "张总"]):
            action = "create_contact"
        elif any(word in user_text for word in ["跟进", "拜访", "沟通", "聊了"]):
            action = "create_followup"

        phone_match = re.search(r"1[3-9]\d{9}", user_text)
        customer_name = self._guess_customer_name(user_text)
        contact_name = self._guess_contact_name(user_text)
        fields: dict[str, Any] = {}
        if action == "create_lead":
            fields = self._fallback_extract_lead_fields(user_text)
        level_match = re.search(
            r"客户等级(?:改成|修改为|设为|设置为)?\s*([A-Za-z0-9一二三四五六七八九十]+)",
            user_text,
        )
        if level_match:
            fields["customer_level"] = level_match.group(1)

        return ExtractedCrmIntent(
            action=action,
            customer_name=customer_name,
            contact_name=contact_name,
            phone=phone_match.group(0) if phone_match else None,
            followup_content=user_text if action == "create_followup" else None,
            fields=fields,
        )

    def _correct_explicit_followup_intent(
        self,
        user_text: str,
        intent: ExtractedCrmIntent,
    ) -> ExtractedCrmIntent:
        """对显式“记录跟进”语句做后端兜底纠偏，避免大模型被采购、拜访等词带到新增线索。"""
        if not self._looks_like_followup_create(user_text):
            return intent
        if intent.action == "create_followup":
            return intent
        fields = dict(intent.fields or {})
        fallback = self._fallback_extract(user_text)
        customer_name = (
            intent.customer_name
            or fields.get("company")
            or fields.get("customer_name")
            or fallback.customer_name
        )
        contact_name = (
            intent.contact_name
            or fields.get("contact_name")
            or fields.get("name")
            or fallback.contact_name
        )
        return ExtractedCrmIntent(
            action="create_followup",
            customer_name=str(customer_name) if customer_name else None,
            contact_name=str(contact_name) if contact_name else None,
            phone=intent.phone or fallback.phone,
            owner_hint=intent.owner_hint or fallback.owner_hint,
            followup_content=intent.followup_content or fallback.followup_content or user_text,
            followup_time=intent.followup_time or fallback.followup_time,
            fields=fields,
        )

    def _looks_like_followup_create(self, user_text: str) -> bool:
        """判断用户是否明确要求新增/记录一条跟进。"""
        if any(word in user_text for word in ["新增线索", "新建线索", "录入线索", "线索公海"]):
            return False
        explicit_phrases = [
            "记一条跟进",
            "记个跟进",
            "记跟进",
            "记录一条跟进",
            "记录一下跟进",
            "记录下跟进",
            "记录跟进",
            "新增跟进",
            "新建跟进",
            "添加跟进",
            "保存跟进",
            "写一条跟进",
            "补一条跟进",
            "给它记",
            "给这个客户记",
            "帮我记",
        ]
        if any(phrase in user_text for phrase in explicit_phrases):
            return True
        query_words = ["查", "查询", "查看", "看看", "看它", "最近", "几条", "两条", "详情", "明细"]
        if any(word in user_text for word in query_words):
            return False
        if "跟进" in user_text and any(
            word in user_text for word in ["拜访", "沟通", "聊了", "客户说", "下周", "明天", "报价"]
        ):
            return True
        return "跟进" in user_text and any(
            word in user_text for word in ["记", "新增", "新建", "添加", "保存", "写", "补"]
        )

    def _guess_customer_name(self, user_text: str) -> str | None:
        """从常见语音表达中粗略提取客户名称。"""
        patterns = [
            r"把(.+?)的客户等级",
            r"给(.+?)新增",
            r"查一下(.+?)最近",
            r"今天.*?见了(.+?)的",
            r"(?:拜访了|拜访|沟通了|联系了)(.+?)(?:陈总|张总|王总|李总|刘总|赵总|周总|吴总|徐总|孙总|马总|朱总|杨总|黄总|何总|高总|林总|郑总|梁总|谢总|宋总|唐总|许总|韩总|冯总|邓总|曹总|彭总|曾总|肖总|田总|董总|潘总|袁总|先生|女士|经理|主任|，|,|。)",
            r"新增(.+?)(?:客户|公司)",
        ]
        for pattern in patterns:
            match = re.search(pattern, user_text)
            if match:
                return match.group(1).strip(" ，,。")
        return None

    def _guess_contact_name(self, user_text: str) -> str | None:
        """从口语里提取常见联系人称呼，例如“陈总”。"""
        match = re.search(
            r"([\u4e00-\u9fa5]{1,4}(?:总|经理|主任|先生|女士|老师))",
            user_text,
        )
        return match.group(1) if match else None

    def _fallback_extract_lead_fields(self, user_text: str) -> dict[str, Any]:
        """大模型不可用时，从常见线索录入口语里提取基础字段。"""
        fields: dict[str, Any] = {}
        phone_match = re.search(r"1[3-9]\d{9}", user_text)
        if phone_match:
            fields["mobile_phone"] = phone_match.group(0)
        company_match = re.search(
            r"(?:公司|客户|企业)(?:叫|是|为)?([\u4e00-\u9fa5A-Za-z0-9（）()]+)",
            user_text,
        )
        if company_match:
            fields["company"] = company_match.group(1).strip("，。；,; ")
        name_match = re.search(
            r"(?:联系人|姓名|负责人)(?:叫|是|为)?([\u4e00-\u9fa5A-Za-z0-9]{2,12})",
            user_text,
        )
        if name_match:
            fields["name"] = name_match.group(1).strip("，。；,; ")
        for key, words in {
            "source": ["市场活动", "网络营销", "电话营销", "客户介绍", "展会"],
            "level": ["A级", "A", "B级", "B", "C级", "C"],
            "busi_type": ["设备销售", "工程项目", "运维服务"],
            "busi_line": ["设备", "系统"],
            "market_activity_type": ["展会", "会议", "博览会"],
            "online_channel": ["官网", "抖音", "百度", "微信"],
        }.items():
            for word in words:
                if word in user_text:
                    fields[key] = word.replace("级", "")
                    break
        if "备注" in user_text:
            fields["remark"] = user_text.split("备注", 1)[-1].strip("：:，。 ")
        return fields

    async def _preview_lead_create(
        self,
        intent: ExtractedCrmIntent,
        user_text: str,
    ) -> CrmWorkflowPreviewResponse:
        """生成新增线索草稿，并把可选字段匹配到 Java 新增线索接口需要的 ID。"""
        metadata = self.lead_metadata_service.get_all() if self.lead_metadata_service else None
        if not metadata:
            return CrmWorkflowPreviewResponse(
                state="need_more_info",
                intent="create_lead",
                action="prepare_lead_create",
                reply="线索字典缓存还没有准备好，请先刷新线索元数据后再录入。",
                missingFields=[
                    MissingField(
                        field="lead_metadata",
                        label="线索字典缓存",
                        question="请先调用 /api/v1/java-crm/lead-metadata/refresh 刷新字典。",
                    )
                ],
            )

        fields = dict(intent.fields or {})
        current_user = await self._get_current_user_context()
        company = fields.get("company") or fields.get("customer_name") or intent.customer_name
        name = (
            fields.get("name")
            or fields.get("contact_name")
            or fields.get("contactName")
            or intent.contact_name
        )
        mobile_phone = fields.get("mobile_phone") or fields.get("mobilePhone") or intent.phone
        groups = metadata.get("groups", {})

        preview: dict[str, Any] = {
            "area": fields.get("area", ""),
            "business": self._optional_option_id(
                groups, "industry", fields.get("business"), user_text
            ),
            "businessName": self._optional_option_label(
                groups, "industry", fields.get("business"), user_text
            ),
            "classification": self._optional_option_id(
                groups, "classification", fields.get("classification"), user_text
            ),
            "classificationName": self._optional_option_label(
                groups, "classification", fields.get("classification"), user_text
            ),
            "company": company or "",
            "department": fields.get("department", ""),
            "designInstitute": fields.get("design_institute", fields.get("designInstitute", "")),
            "detailedAddress": fields.get("detailed_address", fields.get("detailedAddress", "")),
            "email": fields.get("email", ""),
            "finalProductLevel": fields.get(
                "final_product_level",
                fields.get("finalProductLevel", ""),
            ),
            "isPool": int(fields.get("is_pool", fields.get("isPool", 0)) or 0),
            "job": fields.get("job", ""),
            "marketActivityName": fields.get(
                "market_activity_name",
                fields.get("marketActivityName", ""),
            ),
            "mobilePhone": mobile_phone or "",
            "name": name or "",
            "oreType": fields.get("ore_type", fields.get("oreType", "")),
            "phone": fields.get("phone", ""),
            "postalCode": fields.get("postal_code", fields.get("postalCode", "")),
            "processingYield": int(
                fields.get("processing_yield", fields.get("processingYield", 0)) or 0
            ),
            "remark": fields.get("remark", ""),
            "uniqueCode": fields.get("unique_code", fields.get("uniqueCode", "")),
            "userId": fields.get("user_id", fields.get("userId", current_user.get("userId", ""))),
            "userName": fields.get(
                "user_name",
                fields.get("userName", current_user.get("userName", "")),
            ),
            "whatsapp": fields.get("whatsapp", ""),
        }

        self._set_required_option(
            preview, groups, "lead_type", "type", "typeName", fields.get("type"), user_text
        )
        self._set_required_option(
            preview,
            groups,
            "source",
            "source",
            "sourceName",
            fields.get("source"),
            user_text,
        )
        self._set_required_option(
            preview, groups, "level", "level", "levelName", fields.get("level"), user_text
        )
        self._set_required_option(
            preview,
            groups,
            "busi_type",
            "busiType",
            "busiTypeName",
            fields.get("busi_type", fields.get("busiType")),
            user_text,
        )
        self._set_required_option(
            preview,
            groups,
            "busi_line",
            "busiLine",
            "busiLineName",
            fields.get("busi_line", fields.get("busiLine")),
            user_text,
        )
        self._set_defaultable_required_option(
            preview,
            groups,
            "pools",
            "theirPool",
            "theirPoolName",
            fields.get("their_pool", fields.get("theirPool")),
            user_text,
        )
        self._set_defaultable_required_option(
            preview,
            groups,
            "org_departments",
            "leadsTheirGroup",
            "leadsTheirGroupName",
            fields.get("leads_their_group", fields.get("leadsTheirGroup")),
            user_text,
        )
        existing_org_id = fields.get("leads_org", fields.get("leadsOrg"))
        existing_org_name = fields.get("leads_org_name", fields.get("leadsOrgName"))
        if existing_org_id:
            preview["leadsOrg"] = existing_org_id
            preview["leadsOrgName"] = existing_org_name or ""
        elif current_user.get("orgId"):
            preview["leadsOrg"] = current_user.get("orgId", "")
            preview["leadsOrgName"] = current_user.get("orgName", "")
        else:
            self._set_first_option(preview, groups, "lead_orgs", "leadsOrg", "leadsOrgName")
        self._set_optional_option(
            preview, groups, "title", "title", "titleName", fields.get("title"), user_text
        )

        source_name = str(preview.get("sourceName") or "")
        if source_name == "市场活动":
            self._set_required_option(
                preview,
                groups,
                "market_activity_type",
                "marketActivityType",
                "marketActivityTypeName",
                fields.get("market_activity_type", fields.get("marketActivityType")),
                user_text,
            )
        else:
            preview["marketActivityType"] = ""
            preview["marketActivityTypeName"] = ""
        if source_name == "网络营销":
            self._set_required_option(
                preview,
                groups,
                "online_channel",
                "onlineChannel",
                "onlineChannelName",
                fields.get("online_channel", fields.get("onlineChannel")),
                user_text,
            )
        else:
            preview["onlineChannel"] = ""
            preview["onlineChannelName"] = ""

        options = self._build_lead_options(groups)
        missing_fields = self._collect_lead_missing_fields(preview, source_name)
        state = "need_more_info" if missing_fields else "needs_confirmation"
        reply = (
            "我已整理出新增线索草稿，请确认后提交到 CRM。"
            if not missing_fields
            else "新增线索还缺少必填信息，请继续语音补充，或在确认卡片里从系统选项中选择。"
        )
        metadata_version = str(metadata.get("refreshedAt") or "")
        workflow_id = str(
            fields.get("workflow_id") or fields.get("workflowId") or generate_prefixed_id("wf")
        )
        return CrmWorkflowPreviewResponse(
            state=state,
            intent="create_lead",
            action="prepare_lead_create",
            reply=reply,
            targetName=company,
            preview={**preview, "options": options},
            missingFields=missing_fields,
            confirmPayload={
                "operation": "create_lead",
                "workflowId": workflow_id,
                "metadataVersion": metadata_version,
                "metadataRefreshedAt": metadata_version,
                "fields": preview,
                "options": options,
            },
        )

    async def _get_current_user_context(self) -> dict[str, Any]:
        """读取当前 Java CRM 用户上下文，用于新增线索默认所有人字段。"""
        if not self.current_user_service:
            return {}
        result = self.current_user_service.get_current_user()
        if isawaitable(result):
            result = await result
        return result if isinstance(result, dict) else {}

    def _build_lead_options(self, groups: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
        """整理前端确认卡需要展示的下拉选项。"""
        return {
            "source": self._items(groups, "source"),
            "level": self._items(groups, "level"),
            "busiType": self._items(groups, "busi_type"),
            "busiLine": self._items(groups, "busi_line"),
            "theirPool": self._items(groups, "pools"),
            "leadsTheirGroup": self._items(groups, "org_departments"),
            "leadType": self._items(groups, "lead_type"),
            "marketActivityType": self._items(groups, "market_activity_type"),
            "onlineChannel": self._items(groups, "online_channel"),
            "title": self._items(groups, "title"),
            "business": self._items(groups, "industry"),
            "classification": self._items(groups, "classification"),
        }

    def _collect_lead_missing_fields(
        self,
        preview: dict[str, Any],
        source_name: str,
    ) -> list[MissingField]:
        """检查新增线索 Java 接口必填字段。"""
        required = [
            ("name", "姓名", "请补充线索联系人姓名。"),
            ("company", "公司", "请补充线索公司名称。"),
            ("type", "线索类型", "请选择线索类型。"),
            ("source", "线索来源", "请选择线索来源。"),
            ("level", "线索等级", "请选择线索等级。"),
            ("busiType", "业务类别", "请选择业务类别。"),
            ("busiLine", "业务线", "请选择业务线。"),
            ("theirPool", "所属公海", "请选择所属公海。"),
            ("leadsTheirGroup", "线索所属部门", "请选择线索所属部门。"),
            ("leadsOrg", "线索所属组织", "请选择线索所属组织。"),
        ]
        if source_name == "市场活动":
            required.append(
                ("marketActivityType", "活动类型", "线索来源为市场活动时，请选择活动类型。")
            )
        if source_name == "网络营销":
            required.append(("onlineChannel", "网络渠道", "线索来源为网络营销时，请选择网络渠道。"))
        return [
            MissingField(field=field, label=label, question=question)
            for field, label, question in required
            if not str(preview.get(field) or "").strip()
        ]

    def _set_required_option(
        self,
        preview: dict[str, Any],
        groups: dict[str, Any],
        group_key: str,
        value_key: str,
        label_key: str,
        hint: Any,
        user_text: str,
    ) -> None:
        """匹配必填选项；匹配不到时取第一项默认值，减少语音录入打断。"""
        matched = self._match_option(groups, group_key, hint, user_text, allow_single=True)
        if not matched:
            items = self._items(groups, group_key)
            matched = items[0] if items else None
        preview[value_key] = matched["id"] if matched else ""
        preview[label_key] = matched["label"] if matched else ""

    def _set_defaultable_required_option(
        self,
        preview: dict[str, Any],
        groups: dict[str, Any],
        group_key: str,
        value_key: str,
        label_key: str,
        hint: Any,
        user_text: str,
    ) -> None:
        """匹配可默认的必填选项；保留方法名用于表达归属字段的业务意图。"""
        matched = self._match_option(groups, group_key, hint, user_text, allow_single=True)
        if not matched:
            items = self._items(groups, group_key)
            matched = items[0] if items else None
        preview[value_key] = matched["id"] if matched else ""
        preview[label_key] = matched["label"] if matched else ""

    def _set_optional_option(
        self,
        preview: dict[str, Any],
        groups: dict[str, Any],
        group_key: str,
        value_key: str,
        label_key: str,
        hint: Any,
        user_text: str,
    ) -> None:
        """匹配非必填选项，匹配不到时保留空。"""
        matched = self._match_option(groups, group_key, hint, user_text, allow_single=False)
        preview[value_key] = matched["id"] if matched else ""
        preview[label_key] = matched["label"] if matched else ""

    def _set_first_option(
        self,
        preview: dict[str, Any],
        groups: dict[str, Any],
        group_key: str,
        value_key: str,
        label_key: str,
    ) -> None:
        """使用第一条组织作为默认所属组织。"""
        items = self._items(groups, group_key)
        first = items[0] if items else None
        preview[value_key] = first["id"] if first else ""
        preview[label_key] = first["label"] if first else ""

    def _optional_option_id(
        self,
        groups: dict[str, Any],
        group_key: str,
        hint: Any,
        user_text: str,
    ) -> str:
        """返回非必填选项 ID。"""
        matched = self._match_option(groups, group_key, hint, user_text, allow_single=False)
        return matched["id"] if matched else ""

    def _optional_option_label(
        self,
        groups: dict[str, Any],
        group_key: str,
        hint: Any,
        user_text: str,
    ) -> str:
        """返回非必填选项名称。"""
        matched = self._match_option(groups, group_key, hint, user_text, allow_single=False)
        return matched["label"] if matched else ""

    def _match_option(
        self,
        groups: dict[str, Any],
        group_key: str,
        hint: Any,
        user_text: str,
        *,
        allow_single: bool,
    ) -> dict[str, Any] | None:
        """用用户文本或模型抽取值匹配系统选项。"""
        return self._match_option_items(
            group_key,
            self._items(groups, group_key),
            hint,
            user_text,
            allow_single=allow_single,
        )

    def _match_option_items(
        self,
        group_key: str,
        items: list[dict[str, Any]],
        hint: Any,
        user_text: str,
        *,
        allow_single: bool,
    ) -> dict[str, Any] | None:
        """Match a raw option list with the same rules used for cached metadata groups."""
        if allow_single and len(items) == 1:
            return items[0]
        semantic_match = self._semantic_option_match(group_key, items, hint, user_text)
        if semantic_match:
            return semantic_match
        candidates = [str(hint or "").strip(), user_text]
        for candidate in candidates:
            normalized_candidate = self._normalize_match_text(candidate)
            if not normalized_candidate:
                continue
            for item in items:
                label = self._normalize_match_text(str(item.get("label") or ""))
                item_id = self._normalize_match_text(str(item.get("id") or ""))
                if (
                    normalized_candidate in (label, item_id)
                    or label in normalized_candidate
                    or normalized_candidate in label
                ):
                    return item
        return None

    def _semantic_option_match(
        self,
        group_key: str,
        items: list[dict[str, Any]],
        hint: Any,
        user_text: str,
    ) -> dict[str, Any] | None:
        """处理线索场景里的常见业务同义词。

        例如“西博城展销会”本质是市场活动来源，活动类型应匹配到“展会”。
        """
        combined_text = self._normalize_match_text(f"{hint or ''}{user_text}")
        if group_key == "source" and any(
            word in combined_text for word in ["展会", "展销会", "博览会", "展览会"]
        ):
            return self._find_item_by_label(items, "市场活动")
        if group_key == "source" and any(
            word in combined_text for word in ["网络营销", "线上", "官网", "抖音", "百度", "谷歌"]
        ):
            return self._find_item_by_label(items, "网络营销")
        if group_key == "market_activity_type" and any(
            word in combined_text for word in ["展会", "展销会", "博览会", "展览会"]
        ):
            return self._find_item_by_label(items, "展会")
        if group_key == "online_channel":
            for label_text in ["抖音", "官网", "百度", "谷歌", "facebook", "领英"]:
                if label_text in combined_text:
                    matched = self._find_item_by_label(items, label_text)
                    if matched:
                        return matched
        if group_key == "followupWay":
            for label_text in ["拜访", "电话", "微信", "短信", "会议", "跟进"]:
                if label_text in combined_text:
                    matched = self._find_item_by_label(items, label_text)
                    if matched:
                        return matched
        return None

    def _find_item_by_label(
        self,
        items: list[dict[str, Any]],
        label_text: str,
    ) -> dict[str, Any] | None:
        """按展示名称查找选项。"""
        expected = self._normalize_match_text(label_text)
        for item in items:
            if self._normalize_match_text(str(item.get("label") or "")) == expected:
                return item
        return None

    def _items(self, groups: dict[str, Any], group_key: str) -> list[dict[str, Any]]:
        """读取某个缓存分组的选项列表。"""
        group = groups.get(group_key) if isinstance(groups, dict) else None
        if not isinstance(group, dict) and group_key in {"org_departments", "lead_orgs"}:
            return self._fallback_org_items(groups, root_only=group_key == "lead_orgs")
        items = group.get("items") if isinstance(group, dict) else []
        return [item for item in items if isinstance(item, dict)]

    def _fallback_org_items(
        self,
        groups: dict[str, Any],
        *,
        root_only: bool,
    ) -> list[dict[str, Any]]:
        """兼容旧 Redis 缓存：从混合 orgs 分组里临时拆出组织或部门。"""
        org_group = groups.get("orgs") if isinstance(groups, dict) else None
        org_items = org_group.get("items") if isinstance(org_group, dict) else []
        result: list[dict[str, Any]] = []
        for item in org_items:
            if not isinstance(item, dict):
                continue
            raw = item.get("raw") if isinstance(item.get("raw"), dict) else {}
            parent_id = str(
                raw.get("parentId")
                or raw.get("parent_id")
                or raw.get("pid")
                or raw.get("parentOrgId")
                or ""
            )
            is_root = parent_id in {"", "-1", "0", "None", "null"}
            if is_root is root_only:
                result.append(item)
        return result

    def _normalize_match_text(self, value: str) -> str:
        """把选项和用户文本规整成便于模糊匹配的字符串。"""
        return re.sub(r"[\s，。、“”\"'（）()【】\[\]：:；;_-]", "", value).lower()

    async def _preview_customer_create(self, intent: ExtractedCrmIntent, user_text: str = "") -> CrmWorkflowPreviewResponse:
        if not intent.customer_name:
            return self._need_customer_name("新增客户需要客户名称。请告诉我客户公司名称。")

        await self._ensure_customer_metadata_loaded()
        candidates = self.resolution_repository.resolve_customer(
            CustomerSearchHint(name=intent.customer_name, phone=intent.phone),
        )
        defaults = self._resolve_customer_create_defaults()
        options = self._build_customer_create_options(defaults)
        preview = {
            "customerName": intent.customer_name,
            **defaults,
            "phone": intent.phone,
            **intent.fields,
        }
        self._resolve_customer_create_select_fields(preview, options, user_text)
        preview_with_options = {**preview, "options": options}
        missing_fields = self._find_missing_customer_create_fields(preview)
        if missing_fields:
            return CrmWorkflowPreviewResponse(
                state="need_more_info",
                intent="create_customer",
                action="prepare_customer_create",
                reply="新增客户前还缺少前端表单必填字段，请补充后我再生成确认卡。",
                targetName=intent.customer_name,
                preview=preview_with_options,
                missingFields=missing_fields,
                confirmPayload={
                    "operation": "create_customer",
                    "fields": preview,
                    "options": options,
                },
            )
        if candidates:
            return CrmWorkflowPreviewResponse(
                state="needs_duplicate_decision",
                intent="create_customer",
                action="prepare_customer_create",
                reply="发现疑似重复客户，请选择更新现有客户，或确认新建一条客户。",
                targetName=intent.customer_name,
                candidates=candidates,
                preview=preview_with_options,
                confirmPayload={
                    "operation": "create_customer",
                    "fields": preview,
                    "options": options,
                },
            )
        return CrmWorkflowPreviewResponse(
            state="needs_confirmation",
            intent="create_customer",
            action="prepare_customer_create",
            reply="我已整理出新增客户草稿，请确认后再写入 CRM。",
            targetName=intent.customer_name,
            preview=preview_with_options,
            confirmPayload={
                "operation": "create_customer",
                "fields": preview,
                "options": options,
            },
        )

    def _resolve_customer_create_select_fields(
        self,
        preview: dict[str, Any],
        options: dict[str, list[dict[str, Any]]],
        user_text: str,
    ) -> None:
        """Resolve customer create dropdown labels into frontend option IDs."""
        fields = (
            (
                "customerType",
                "customerTypeId",
                ("customerTypeIdName", "customerTypeName"),
                ("customerTypeId", "type", "customerType", "customerTypeName", "typeName"),
            ),
            (
                "category",
                "categoryId",
                ("categoryIdName", "categoryName"),
                ("categoryId", "category", "customerCategory", "categoryName"),
            ),
            (
                "customerArea",
                "customerArea",
                ("customerAreaName",),
                ("customerArea", "area", "region", "customerAreaName"),
            ),
            (
                "industry",
                "industry",
                ("industryName",),
                ("industry", "business", "industryName", "businessName"),
            ),
            (
                "property",
                "property",
                ("propertyName",),
                ("property", "customerProperty", "customer_prop", "propertyName"),
            ),
            (
                "groupCustomerId",
                "groupCustomerId",
                ("groupCustomerIdName", "groupCustomerName"),
                ("groupCustomerId", "groupCustomerName", "customerGroup", "theirPool"),
            ),
            (
                "deptId",
                "deptId",
                ("deptIdName", "deptName"),
                ("deptId", "deptName", "department", "customerDept", "customerDepartment"),
            ),
            (
                "customerOrg",
                "customerOrg",
                ("customerOrgName",),
                ("customerOrg", "customerOrgName", "org", "orgName"),
            ),
            (
                "positioning",
                "positioning",
                ("positioningName",),
                ("positioning", "customerPositioning", "positioningName"),
            ),
            (
                "customerRating",
                "customerRating",
                ("customerRatingName", "customerLevelName"),
                ("customerRating", "customerLevel", "customerRatingName", "customerLevelName"),
            ),
        )
        for option_key, value_key, label_keys, hint_keys in fields:
            self._set_customer_select_field(
                preview,
                options.get(option_key, []),
                option_key,
                value_key,
                label_keys,
                self._first_present_value(preview, hint_keys),
                user_text,
            )

    def _set_customer_select_field(
        self,
        preview: dict[str, Any],
        items: list[dict[str, Any]],
        option_key: str,
        value_key: str,
        label_keys: tuple[str, ...],
        hint: Any,
        user_text: str,
    ) -> None:
        """Set a customer form select field to an option ID and companion labels."""
        normalized_items = self._normalize_option_items(items)
        matched = self._match_option_items(
            option_key,
            normalized_items,
            hint,
            user_text,
            allow_single=True,
        )
        if not matched and normalized_items:
            matched = normalized_items[0]
        if matched:
            preview[value_key] = matched["id"]
            for label_key in label_keys:
                preview[label_key] = matched["label"]
            return
        preview.setdefault(value_key, "")
        for label_key in label_keys:
            preview.setdefault(label_key, "")

    @staticmethod
    def _first_present_value(fields: dict[str, Any], keys: tuple[str, ...]) -> Any:
        for key in keys:
            value = fields.get(key)
            if value is not None and str(value).strip():
                return value
        return ""

    def _build_customer_create_options(
        self,
        defaults: dict[str, Any],
    ) -> dict[str, list[dict[str, Any]]]:
        """构建新增客户确认卡下拉选项，优先使用前端同源字典缓存。"""
        metadata = self.lead_metadata_service.get_all() if self.lead_metadata_service else None
        groups = metadata.get("groups") if isinstance(metadata, dict) else {}

        return {
            "customerType": self._normalize_option_items(self._items(groups, "customer_type"))
            or self._normalize_option_items(defaults.get("customerTypeOptions")),
            "category": self._normalize_option_items(self._items(groups, "customer_category"))
            or self._normalize_option_items(defaults.get("categoryOptions")),
            "industry": self._normalize_option_items(self._items(groups, "industry")),
            "customerArea": self._normalize_option_items(
                self._first_group_options(groups, ["customer_area", "region_tree", "area"]),
            ),
            "property": self._normalize_option_items(
                self._first_group_options(groups, ["customer_property", "customer_prop", "property"]),
            ),
            "groupCustomerId": self._normalize_option_items(
                self._first_group_options(groups, ["customer_groups", "pools"]),
            ) or self._normalize_option_items(defaults.get("customerGroupOptions")),
            "deptId": self._normalize_option_items(
                self._first_group_options(groups, ["org_departments"]),
            ),
            "customerOrg": self._normalize_option_items(
                self._first_group_options(groups, ["lead_orgs", "orgs"]),
            ),
            "positioning": self._normalize_option_items(
                self._first_group_options(
                    groups,
                    ["customer_positioning", "positioning"],
                ),
            ),
            "customerRating": self._normalize_option_items(
                self._first_group_options(
                    groups,
                    ["customer_rating", "customer_level", "level"],
                ),
            ),
        }

    async def _ensure_customer_metadata_loaded(self) -> None:
        """Load metadata once when cache is empty so customer dropdowns are available."""
        if self.lead_metadata_service is None:
            return
        metadata = self.lead_metadata_service.get_all()
        groups = metadata.get("groups") if isinstance(metadata, dict) else None
        if isinstance(groups, dict) and groups:
            required_group_keys = (
                "customer_type",
                "customer_category",
                "customer_area",
                "customer_property",
                "customer_level",
                "customer_positioning",
                "customer_groups",
                "org_departments",
                "lead_orgs",
            )
            has_required_customer_groups = all(
                isinstance(groups.get(key), dict)
                and isinstance(groups.get(key, {}).get("items"), list)
                and len(groups.get(key, {}).get("items", [])) > 0
                for key in required_group_keys
            )
            if has_required_customer_groups:
                return
        refresh = getattr(self.lead_metadata_service, "refresh_all", None)
        if refresh is None:
            return
        try:
            refreshed = refresh()
            if isawaitable(refreshed):
                await refreshed
        except Exception as exc:  # pragma: no cover - best effort warmup
            logger.warning("加载客户元数据失败，继续返回当前缓存 options: %s", exc)

    def _first_group_options(
        self,
        groups: dict[str, Any],
        group_keys: list[str],
    ) -> list[dict[str, Any]]:
        """按优先级查找第一个非空选项组。"""
        for key in group_keys:
            items = self._items(groups, key)
            if items:
                return items
        return []

    def _normalize_option_items(self, items: Any) -> list[dict[str, Any]]:
        """统一下拉选项格式为 {id,label}。"""
        normalized: list[dict[str, Any]] = []
        if not isinstance(items, list):
            return normalized
        for item in items:
            if not isinstance(item, dict):
                continue
            option_id = str(item.get("id") or item.get("value") or "").strip()
            option_label = str(
                item.get("label")
                or item.get("name")
                or item.get("value")
                or option_id,
            ).strip()
            if not option_id or not option_label:
                continue
            normalized.append({"id": option_id, "label": option_label, "value": option_id})
        return normalized

    def _find_missing_customer_create_fields(self, fields: dict[str, Any]) -> list[MissingField]:
        required_fields = [
            ("customerName", "客户名称", "客户名称是什么？"),
            ("customerTypeId", "客户类型", "请选择客户类型。"),
            ("customerArea", "客户区域", "请选择客户区域。"),
            ("categoryId", "客户分类", "请选择客户分类。"),
            ("industry", "行业", "请选择行业。"),
            ("property", "客户性质", "请选择客户性质。"),
            ("groupCustomerId", "所属公海/客户组", "请选择所属公海或客户组。"),
            ("deptId", "客户所属部门", "请选择客户所属部门。"),
            ("customerOrg", "客户所属组织", "请选择客户所属组织。"),
            ("positioning", "客户定位", "请选择客户定位。"),
            ("customerRating", "客户评级", "请选择客户评级。"),
        ]
        missing = [
            MissingField(field=field, label=label, question=question)
            for field, label, question in required_fields
            if self._is_blank(fields.get(field))
        ]
        return missing

    @staticmethod
    def _is_blank(value: Any) -> bool:
        if value is None:
            return True
        if isinstance(value, str):
            return not value.strip()
        if isinstance(value, (list, tuple, set, dict)):
            return len(value) == 0
        return False

    async def _preview_customer_update(self, intent: ExtractedCrmIntent) -> CrmWorkflowPreviewResponse:
        missing_fields: list[MissingField] = []
        if not intent.customer_name:
            missing_fields.append(
                MissingField(
                    field="customer_name",
                    label="客户名称",
                    question="要修改哪个客户？请提供客户名称或电话。",
                )
            )
        if not intent.fields:
            missing_fields.append(
                MissingField(
                    field="fields",
                    label="修改内容",
                    question="要修改哪些字段？例如客户等级、电话、备注。",
                )
            )
        if missing_fields:
            return CrmWorkflowPreviewResponse(
                state="need_more_info",
                intent="update_customer",
                action="prepare_customer_update",
                reply="修改客户前还缺少必要信息，请补充后我再继续。",
                missingFields=missing_fields,
            )

        return await self._resolve_customer_for_action(
            intent=intent,
            action="prepare_customer_update",
            confirm_operation="update_customer",
            zero_reply=f"没找到名称为“{intent.customer_name}”的客户，要新建客户还是换个名字？",
            one_reply="已找到唯一客户，请确认修改内容后再执行。",
            many_reply="找到多个可能客户，请先选择要修改的目标客户。",
            preview={"fields": intent.fields},
        )

    async def _preview_contact_create(
        self,
        intent: ExtractedCrmIntent,
        user_text: str = "",
    ) -> CrmWorkflowPreviewResponse:
        await self._ensure_contact_metadata_loaded()
        options = self._build_contact_create_options()
        current_user = await self._get_current_user_context()
        self._ensure_current_contact_context_options(options, current_user)
        preview = self._build_contact_create_preview(intent, options, user_text, current_user)
        missing_fields: list[MissingField] = []
        if not intent.customer_name:
            missing_fields.append(
                MissingField(
                    field="customer_name",
                    label="客户名称",
                    question="联系人属于哪个客户？",
                )
            )
        if not intent.contact_name:
            missing_fields.append(
                MissingField(field="contact_name", label="联系人姓名", question="联系人叫什么？")
            )
        if missing_fields:
            customer_options = await self._resolve_contact_customers(CustomerSearchHint(), limit=20)
            if customer_options:
                options["customer"] = self._customer_candidates_to_options(customer_options)
                if not preview.get("customerId"):
                    preview["customerId"] = customer_options[0].id
                    preview["customerName"] = customer_options[0].name
            missing_contact_fields = self._find_missing_contact_create_fields(preview)
            preview_with_options = {**preview, "options": options}
            return CrmWorkflowPreviewResponse(
                state="need_more_info",
                intent="create_contact",
                action="prepare_contact_create",
                reply="新增联系人前还缺少必要信息，请补充。",
                preview=preview_with_options,
                missingFields=missing_contact_fields,
                confirmPayload={
                    "operation": "create_contact",
                    "workflowId": generate_prefixed_id("wf"),
                    "metadataVersion": self._metadata_version(),
                    "fields": preview,
                    "options": options,
                },
            )

        candidates = await self._resolve_contact_customers(
            CustomerSearchHint(name=intent.customer_name, phone=intent.phone),
        )
        if not candidates:
            customer_options = await self._resolve_contact_customers(CustomerSearchHint(), limit=20)
            if customer_options:
                options["customer"] = self._customer_candidates_to_options(customer_options)
                preview["customerId"] = customer_options[0].id
                preview["customerName"] = customer_options[0].name
            preview_with_options = {**preview, "options": options}
            missing_contact_fields = self._find_missing_contact_create_fields(preview)
            return CrmWorkflowPreviewResponse(
                state="need_more_info" if missing_contact_fields else "needs_confirmation",
                intent="create_contact",
                action="prepare_contact_create",
                reply=(
                    f"没找到客户“{intent.customer_name}”，已默认选择一个可见客户，请核对或手动切换。"
                    if customer_options
                    else f"没找到客户“{intent.customer_name}”，请先新建客户或换个名称。"
                ),
                targetName=intent.customer_name,
                preview=preview_with_options,
                missingFields=missing_contact_fields,
                confirmPayload={
                    "operation": "create_contact",
                    "fields": preview,
                    "options": options,
                    "metadataVersion": self._metadata_version(),
                },
            )
        if len(candidates) > 1 or candidates[0].confidence < 0.85:
            options["customer"] = self._customer_candidates_to_options(candidates)
            preview_with_options = {**preview, "options": options}
            return CrmWorkflowPreviewResponse(
                state="needs_target_selection",
                intent="create_contact",
                action="prepare_contact_create",
                reply="找到多个同名客户，请先选择联系人属于哪一个客户。",
                targetName=intent.customer_name,
                candidates=candidates,
                preview=preview_with_options,
                confirmPayload={
                    "operation": "create_contact",
                    "fields": preview,
                    "options": options,
                    "metadataVersion": self._metadata_version(),
                },
            )

        candidate = candidates[0]
        preview["customerId"] = candidate.id
        preview["customerName"] = candidate.name
        options["customer"] = self._customer_candidates_to_options(candidates)
        preview_with_options = {**preview, "options": options}
        missing_contact_fields = self._find_missing_contact_create_fields(preview)
        workflow_state = "need_more_info" if missing_contact_fields else "needs_confirmation"
        reply = (
            "新增联系人前还缺少前端表单必填字段，请补充后我再生成确认卡。"
            if missing_contact_fields
            else "已找到联系人所属客户，请确认联系人信息后再写入。"
        )
        return CrmWorkflowPreviewResponse(
            state=workflow_state,
            intent="create_contact",
            action="prepare_contact_create",
            reply=reply,
            targetId=candidate.id,
            targetName=candidate.name,
            candidates=candidates,
            preview=preview_with_options,
            missingFields=missing_contact_fields,
            confirmPayload={
                "operation": "create_contact",
                "workflowId": generate_prefixed_id("wf"),
                "metadataVersion": self._metadata_version(),
                "fields": preview,
                "options": options,
            },
        )

    def _customer_candidates_to_options(
        self,
        candidates: list[CrmCandidate],
    ) -> list[dict[str, str]]:
        return [
            {"id": candidate.id, "label": candidate.name, "value": candidate.id}
            for candidate in candidates
            if candidate.id and candidate.name
        ]

    async def _resolve_contact_customers(
        self,
        hint: CustomerSearchHint,
        limit: int = 10,
    ) -> list[CrmCandidate]:
        """Resolve contact customer through permission-scoped CRM picker when available."""
        if self.permission_customer_resolver is not None:
            result = self.permission_customer_resolver.resolve_customer(hint, limit=limit)
            if isawaitable(result):
                result = await result
            return list(result or [])
        return self.resolution_repository.resolve_customer(hint, limit=limit)

    async def _ensure_contact_metadata_loaded(self) -> None:
        """Load metadata once when contact dropdown groups are empty."""
        if self.lead_metadata_service is None:
            return
        metadata = self.lead_metadata_service.get_all()
        groups = metadata.get("groups") if isinstance(metadata, dict) else None
        if isinstance(groups, dict):
            required = ("contact_type", "contact_org_role", "org_departments", "lead_orgs")
            if all(
                isinstance(groups.get(key), dict)
                and isinstance(groups.get(key, {}).get("items"), list)
                and groups.get(key, {}).get("items")
                for key in required
            ):
                return
        refresh = getattr(self.lead_metadata_service, "refresh_all", None)
        if refresh is None:
            return
        try:
            refreshed = refresh()
            if isawaitable(refreshed):
                await refreshed
        except Exception as exc:  # pragma: no cover - best effort warmup
            logger.warning("加载联系人元数据失败，继续返回当前缓存 options: %s", exc)

    def _build_contact_create_options(self) -> dict[str, list[dict[str, Any]]]:
        """Build contact confirmation-card option groups from CRM metadata."""
        metadata = self.lead_metadata_service.get_all() if self.lead_metadata_service else None
        groups = metadata.get("groups") if isinstance(metadata, dict) else {}
        owner_options = self._normalize_option_items(
            self._first_group_options(groups, ["owners", "users", "sys_users"]),
        )
        if not owner_options and self.metadata_repository:
            owner_options = self._normalize_option_items(
                [
                    {"id": option.id, "label": option.name, "value": option.id}
                    for option in self.metadata_repository.list_enabled_users(limit=200)
                ]
            )
        return {
            "contactType": self._normalize_option_items(self._items(groups, "contact_type")),
            "role": self._normalize_option_items(self._items(groups, "contact_org_role")),
            "owner": owner_options,
            "title": self._normalize_option_items(self._items(groups, "title")),
            "area": self._normalize_option_items(
                self._first_group_options(groups, ["region_tree", "customer_area", "area"]),
            ),
            "deptId": self._normalize_option_items(self._items(groups, "org_departments")),
            "orgId": self._normalize_option_items(self._first_group_options(groups, ["lead_orgs", "orgs"])),
        }

    def _ensure_current_contact_context_options(
        self,
        options: dict[str, list[dict[str, Any]]],
        current_user: dict[str, Any],
    ) -> None:
        """Ensure frontend select fields can keep current Java CRM user context IDs."""
        if not isinstance(current_user, dict):
            return
        self._prepend_option_if_missing(
            options,
            "owner",
            current_user.get("userId"),
            current_user.get("userName"),
        )
        self._prepend_option_if_missing(
            options,
            "deptId",
            current_user.get("deptId"),
            current_user.get("deptName"),
        )
        self._prepend_option_if_missing(
            options,
            "orgId",
            current_user.get("orgId"),
            current_user.get("orgName"),
        )

    def _prepend_option_if_missing(
        self,
        options: dict[str, list[dict[str, Any]]],
        key: str,
        option_id: Any,
        option_label: Any,
    ) -> None:
        option_id = str(option_id or "").strip()
        option_label = str(option_label or "").strip()
        if not option_id or not option_label:
            return
        items = self._normalize_option_items(options.get(key, []))
        if any(str(item.get("id") or "") == option_id for item in items):
            options[key] = items
            return
        options[key] = [{"id": option_id, "label": option_label, "value": option_id}, *items]

    def _build_contact_create_preview(
        self,
        intent: ExtractedCrmIntent,
        options: dict[str, list[dict[str, Any]]],
        user_text: str,
        current_user: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        current_user = current_user if isinstance(current_user, dict) else {}
        preview = {
            "customerId": "",
            "customerName": intent.customer_name or "",
            "type": "",
            "typeName": "",
            "name": intent.contact_name or "",
            "phone": intent.phone or "",
            "role": "",
            "roleName": "",
            "userId": current_user.get("userId", ""),
            "userName": current_user.get("userName", ""),
            "deptId": "",
            "deptName": "",
            "orgId": current_user.get("orgId", ""),
            "orgName": current_user.get("orgName", ""),
            "tel": "",
            "email": "",
            "department": "",
            "job": "",
            "title": "",
            "titleName": "",
            "area": "",
            "areaName": "",
            "address": "",
            "postalCode": "",
            "remark": "",
            **intent.fields,
        }
        current_dept_id = str(current_user.get("deptId") or "").strip()
        current_dept_name = str(current_user.get("deptName") or "").strip()
        current_org_id = str(current_user.get("orgId") or "").strip()
        current_org_name = str(current_user.get("orgName") or "").strip()
        if current_dept_id:
            preview["deptId"] = current_dept_id
            preview["deptName"] = current_dept_name
        elif current_dept_name:
            preview["deptName"] = current_dept_name
        if intent.contact_name:
            preview["name"] = intent.contact_name
        if intent.phone:
            preview["phone"] = intent.phone

        contact_select_fields = (
            ("contactType", "type", ("typeName",), ("type", "typeName", "contactType")),
            ("role", "role", ("roleName",), ("role", "roleName", "orgRole")),
            ("title", "title", ("titleName",), ("title", "titleName")),
            ("area", "area", ("areaName",), ("area", "areaName", "region")),
            ("deptId", "deptId", ("deptName",), ("deptId", "deptName", "department")),
            ("orgId", "orgId", ("orgName",), ("orgId", "orgName", "org")),
        )
        for option_key, value_key, label_keys, hint_keys in contact_select_fields:
            self._set_customer_select_field(
                preview,
                options.get(option_key, []),
                option_key,
                value_key,
                label_keys,
                self._first_present_value(preview, hint_keys),
                user_text,
            )
        self._set_contact_owner_select_field(preview, options.get("owner", []))
        self._keep_unmatched_current_contact_dept(preview, current_dept_id, current_dept_name)
        self._keep_unmatched_current_contact_org(preview, current_org_id, current_org_name)
        return preview

    def _set_contact_owner_select_field(
        self,
        preview: dict[str, Any],
        items: list[dict[str, Any]],
    ) -> None:
        """Keep the Java CRM current user as owner; never default to another owner."""
        current_owner_id = str(preview.get("userId") or "").strip()
        if not current_owner_id:
            self._set_customer_select_field(
                preview,
                items,
                "owner",
                "userId",
                ("userName",),
                self._first_present_value(preview, ("userName", "owner")),
                "",
            )
            return
        normalized_items = self._normalize_option_items(items)
        matched = next(
            (item for item in normalized_items if str(item.get("id") or "") == current_owner_id),
            None,
        )
        if matched:
            preview["userName"] = matched["label"]

    def _keep_unmatched_current_contact_dept(
        self,
        preview: dict[str, Any],
        current_dept_id: str,
        current_dept_name: str,
    ) -> None:
        """Avoid silently replacing current user's department with the first option."""
        if current_dept_id:
            if str(preview.get("deptId") or "").strip() != current_dept_id:
                preview["deptId"] = current_dept_id
                preview["deptName"] = current_dept_name
            return
        if not current_dept_name:
            return
        if str(preview.get("deptName") or "").strip() != current_dept_name:
            preview["deptId"] = ""
            preview["deptName"] = current_dept_name

    def _keep_unmatched_current_contact_org(
        self,
        preview: dict[str, Any],
        current_org_id: str,
        current_org_name: str,
    ) -> None:
        """Avoid silently replacing current user's organization with the first option."""
        if not current_org_id:
            return
        if str(preview.get("orgId") or "").strip() != current_org_id:
            preview["orgId"] = current_org_id
            preview["orgName"] = current_org_name

    def _current_user_defaults(self) -> dict[str, str]:
        if not self.current_user_service:
            return {}
        try:
            user = self.current_user_service.get_current_user()
        except Exception as exc:  # pragma: no cover - defensive external guard
            logger.warning("读取 Java CRM 当前用户失败，联系人默认值为空: %s", exc)
            return {}
        if not isinstance(user, dict):
            return {}
        return {
            "userId": str(user.get("userId") or user.get("id") or ""),
            "userName": str(user.get("userName") or user.get("name") or ""),
            "orgId": str(user.get("orgId") or ""),
            "orgName": str(user.get("orgName") or ""),
            "deptId": str(user.get("deptId") or ""),
            "deptName": str(user.get("deptName") or ""),
        }

    def _metadata_version(self) -> str:
        metadata = self.lead_metadata_service.get_all() if self.lead_metadata_service else None
        return str(metadata.get("refreshedAt") or "") if isinstance(metadata, dict) else ""

    def _find_missing_contact_create_fields(self, fields: dict[str, Any]) -> list[MissingField]:
        required_fields = [
            ("customerId", "客户", "请选择联系人绑定客户。"),
            ("type", "联系人类型", "请选择联系人类型。"),
            ("name", "姓名", "联系人姓名是什么？"),
            ("phone", "手机", "联系人手机号是什么？"),
            ("role", "企业组织角色", "请选择企业组织角色。"),
            ("userId", "所有人", "请选择所有人。"),
            ("deptId", "联系人所属部门", "请选择联系人所属部门。"),
            ("orgId", "联系人所属组织", "请选择联系人所属组织。"),
        ]
        return [
            MissingField(field=field, label=label, question=question)
            for field, label, question in required_fields
            if self._is_blank(fields.get(field))
        ]

    async def _preview_followup_create(
        self,
        intent: ExtractedCrmIntent,
        user_text: str = "",
    ) -> CrmWorkflowPreviewResponse:
        if not intent.customer_name:
            return self._need_customer_name("记录跟进需要先知道客户名称。")
        if not intent.followup_content:
            return CrmWorkflowPreviewResponse(
                state="need_more_info",
                intent="create_followup",
                action="prepare_followup_create",
                reply="请补充跟进内容，例如沟通了什么、下一步是什么。",
                missingFields=[
                    MissingField(
                        field="followup_content",
                        label="跟进内容",
                        question="这次跟进沟通了什么？",
                    )
                ],
            )
        await self._ensure_followup_metadata_loaded()
        current_user = await self._get_current_user_context()
        options = self._build_followup_create_options(current_user)
        preview = self._build_followup_preview(intent)
        self._resolve_followup_select_fields(preview, options, user_text, current_user)
        candidates = await self._resolve_contact_customers(
            CustomerSearchHint(name=intent.customer_name, phone=intent.phone),
        )
        return await self._resolve_customer_for_action(
            intent=intent,
            action="prepare_followup_create",
            confirm_operation="create_followup",
            zero_reply=f"没找到客户“{intent.customer_name}”，要新建客户还是换个名字？",
            one_reply="已找到唯一客户，请确认跟进内容后再保存。",
            many_reply="找到多个可能客户，请先选择这条跟进属于哪一个客户。",
            preview=preview,
            options=options,
            metadata_version=self._metadata_version(),
            post_resolve_hook=lambda resolved_preview, candidate: self._complete_followup_resolved_preview(
                resolved_preview,
                candidate,
            ),
            candidates=candidates,
        )

    def _build_followup_preview(self, intent: ExtractedCrmIntent) -> dict[str, Any]:
        """整理新增跟进记录确认卡字段，尽量对齐原 CRM 跟进记录列表字段。"""
        content = intent.followup_content or ""
        followup_way_name = self._infer_followup_way_name(content)
        subject = intent.fields.get("name") or f"{followup_way_name}客户"
        location = intent.fields.get("allAddress") or intent.fields.get("location") or ""
        return {
            "name": subject,
            "followupWay": intent.fields.get("followupWay", ""),
            "followupWayName": followup_way_name,
            "followupTime": intent.followup_time or self._current_datetime_text(),
            "relatedType": "1976485249074241536",
            "relatedTypeName": "客户",
            "relationName": intent.customer_name or "",
            "businessType": intent.fields.get("businessType", ""),
            "businessTypeName": intent.fields.get("businessTypeName", "客户"),
            "principal": intent.fields.get("principal", ""),
            "principalName": intent.fields.get("principalName", ""),
            "participant": intent.fields.get("participant", ""),
            "priority": intent.fields.get("priority", ""),
            "priorityName": intent.fields.get("priorityName", ""),
            "allAddress": location,
            "state": intent.fields.get("state", ""),
            "stateName": intent.fields.get("stateName", ""),
            "remark": intent.fields.get("remark") or content,
            "followupContent": content,
            "contactsId": intent.fields.get("contactsId")
            or intent.fields.get("contactId")
            or "",
            "contactsName": intent.fields.get("contactsName")
            or intent.fields.get("contactName")
            or intent.contact_name
            or "",
            "contactName": intent.contact_name or "",
            "phone": intent.phone or "",
            "detailAddress": intent.fields.get("detailAddress")
            or intent.fields.get("detailedAddress")
            or "",
            "displayFields": [
                "contactsId",
                "followupWay",
                "principal",
                "participant",
                "followupTime",
                "state",
                "priority",
                "area",
                "detailAddress",
                "followupContent",
                "remark",
            ],
            "requiredFields": [
                "contactsId",
                "followupWay",
                "principal",
                "followupTime",
                "state",
                "followupContent",
            ],
        }

    async def _ensure_followup_metadata_loaded(self) -> None:
        """Load followup dropdown metadata once when cache is empty."""
        if self.lead_metadata_service is None:
            return
        metadata = self.lead_metadata_service.get_all()
        groups = metadata.get("groups") if isinstance(metadata, dict) else None
        if isinstance(groups, dict):
            required = (
                "followup_way",
                "followup_relation_type",
                "followup_business_type",
                "followup_state",
                "owners",
            )
            has_any_followup_metadata = any(
                isinstance(groups.get(key), dict)
                and isinstance(groups.get(key, {}).get("items"), list)
                and groups.get(key, {}).get("items")
                for key in required
            )
            if has_any_followup_metadata:
                return
        refresh = getattr(self.lead_metadata_service, "refresh_all", None)
        if refresh is None:
            return
        try:
            refreshed = refresh()
            if isawaitable(refreshed):
                await refreshed
        except Exception as exc:  # pragma: no cover - best effort warmup
            logger.warning("加载跟进记录元数据失败，继续返回当前缓存 options: %s", exc)

    def _build_followup_create_options(
        self,
        current_user: dict[str, Any] | None = None,
    ) -> dict[str, list[dict[str, Any]]]:
        """Build followup confirmation-card option groups from CRM metadata."""
        metadata = self.lead_metadata_service.get_all() if self.lead_metadata_service else None
        groups = metadata.get("groups") if isinstance(metadata, dict) else {}
        owner_options = self._normalize_option_items(
            self._first_group_options(groups, ["owners", "users", "sys_users"]),
        )
        if not owner_options and self.metadata_repository:
            owner_options = self._normalize_option_items(
                [
                    {"id": option.id, "label": option.name, "value": option.id}
                    for option in self.metadata_repository.list_enabled_users(limit=200)
                ]
            )
        options = {
            "contact": [],
            "followupWay": self._normalize_option_items(
                self._first_group_options(groups, ["followup_way", "crm_thread_followup_records", "crm_followup_way"]),
            ),
            "relatedType": self._normalize_option_items(
                self._first_group_options(groups, ["followup_relation_type", "relation_type"]),
            ),
            "businessType": self._normalize_option_items(
                self._first_group_options(groups, ["followup_business_type", "business_type"]),
            ),
            "principal": owner_options,
            "participant": list(owner_options),
            "priority": self._normalize_option_items(
                self._first_group_options(groups, ["followup_priority", "priority"]),
            ),
            "state": self._normalize_option_items(
                self._first_group_options(groups, ["followup_state", "state"]),
            ),
            "area": self._normalize_option_items(
                self._first_group_options(groups, ["region_tree", "customer_area", "area"]),
            ),
        }
        self._ensure_current_followup_user_options(options, current_user or {})
        return options

    def _ensure_current_followup_user_options(
        self,
        options: dict[str, list[dict[str, Any]]],
        current_user: dict[str, Any],
    ) -> None:
        """Ensure principal/participant select fields can keep current Java CRM user."""
        if not isinstance(current_user, dict):
            return
        for key in ("principal", "participant"):
            self._prepend_option_if_missing(
                options,
                key,
                current_user.get("userId") or current_user.get("id"),
                current_user.get("userName") or current_user.get("name"),
            )

    def _resolve_followup_select_fields(
        self,
        preview: dict[str, Any],
        options: dict[str, list[dict[str, Any]]],
        user_text: str,
        current_user: dict[str, Any],
    ) -> None:
        """Resolve followup labels into CRM option IDs before the frontend confirms."""
        select_fields = (
            ("followupWay", "followupWay", ("followupWayName",), ("followupWay", "followupWayName")),
            ("relatedType", "relatedType", ("relatedTypeName",), ("relatedType", "relatedTypeName")),
            ("businessType", "businessType", ("businessTypeName",), ("businessType", "businessTypeName")),
            ("priority", "priority", ("priorityName",), ("priority", "priorityName")),
            ("state", "state", ("stateName",), ("state", "stateName")),
            ("area", "area", ("areaName",), ("area", "areaName", "allAddress")),
        )
        for option_key, value_key, label_keys, hint_keys in select_fields:
            self._set_customer_select_field(
                preview,
                options.get(option_key, []),
                option_key,
                value_key,
                label_keys,
                self._first_present_value(preview, hint_keys),
                user_text,
            )
        self._set_current_user_select_field(
            preview,
            options.get("principal", []),
            "principal",
            "principalName",
            current_user,
        )
        if not str(preview.get("participant") or "").strip():
            preview["participant"] = preview.get("principal") or ""
            preview["participantName"] = preview.get("principalName") or ""

    async def _complete_followup_resolved_preview(
        self,
        preview: dict[str, Any],
        candidate: CrmCandidate,
    ) -> tuple[dict[str, Any], list[MissingField]]:
        """Resolve contact binding after the customer has been selected."""
        resolved_preview = dict(preview)
        contact_options = await self._resolve_followup_contact_options(resolved_preview, candidate)
        resolved_preview["contactOptions"] = contact_options
        resolved_preview["contactResolutionState"] = "resolved" if resolved_preview.get("contactsId") else "unresolved"
        missing = self._find_missing_followup_create_fields(resolved_preview)
        return resolved_preview, missing

    async def _resolve_followup_contact_options(
        self,
        preview: dict[str, Any],
        candidate: CrmCandidate,
    ) -> list[dict[str, Any]]:
        contact_name = str(
            preview.get("contactsName")
            or preview.get("contactName")
            or ""
        ).strip()
        phone = str(preview.get("phone") or "").strip() or None
        contacts = await self._resolve_followup_contacts(contact_name or None, candidate.id, phone, limit=10)
        if not contacts and (contact_name or phone):
            contacts = await self._resolve_followup_contacts(None, candidate.id, None, limit=10)
        options: list[dict[str, Any]] = []
        for contact in contacts:
            if not isinstance(contact, dict):
                continue
            contact_id = str(
                contact.get("id")
                or contact.get("contactId")
                or contact.get("contactsId")
                or ""
            ).strip()
            label = str(
                contact.get("name")
                or contact.get("contactName")
                or contact.get("contactsName")
                or ""
            ).strip()
            if not contact_id or not label:
                continue
            option = {"id": contact_id, "label": label, "value": contact_id}
            options.append(option)
        if options and not str(preview.get("contactsId") or "").strip():
            selected = self._select_followup_contact_option(
                contacts,
                options,
                contact_name,
                phone,
            )
            if selected:
                preview["contactsId"] = selected["id"]
                preview["contactsName"] = selected["label"]
                preview["contactName"] = selected["label"]
                matched_contact = selected.get("raw") if isinstance(selected.get("raw"), dict) else {}
                resolved_phone = (
                    matched_contact.get("cellphone_no")
                    or matched_contact.get("cellphoneNo")
                    or matched_contact.get("phone")
                    or matched_contact.get("telephone")
                    or ""
                )
                if resolved_phone and not str(preview.get("phone") or "").strip():
                    preview["phone"] = str(resolved_phone)
        return options

    async def _resolve_followup_contacts(
        self,
        name: str | None,
        customer_id: str,
        phone: str | None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        if self.permission_customer_resolver is not None:
            resolver = getattr(self.permission_customer_resolver, "resolve_contact", None)
            if resolver is not None:
                result = resolver(name, customer_id=customer_id, phone=phone, limit=limit)
                if isawaitable(result):
                    result = await result
                return list(result or [])
        return self.resolution_repository.resolve_contact(
            name,
            customer_id=customer_id,
            phone=phone,
            limit=limit,
        )

    def _select_followup_contact_option(
        self,
        contacts: list[dict[str, object]],
        options: list[dict[str, Any]],
        contact_name: str,
        phone: str | None,
    ) -> dict[str, Any] | None:
        if len(options) == 1:
            return {**options[0], "raw": contacts[0] if contacts else {}}
        normalized_name = self._normalize_match_text(contact_name)
        for index, contact in enumerate(contacts):
            option = options[index] if index < len(options) else None
            if not option:
                continue
            candidate_name = self._normalize_match_text(
                str(
                    contact.get("name")
                    or contact.get("contactName")
                    or contact.get("contactsName")
                    or ""
                )
            )
            candidate_phone = str(
                contact.get("cellphone_no")
                or contact.get("cellphoneNo")
                or contact.get("phone")
                or contact.get("telephone")
                or ""
            ).strip()
            if normalized_name and normalized_name == candidate_name:
                return {**option, "raw": contact}
            if phone and candidate_phone == phone:
                return {**option, "raw": contact}
        return None

    def _find_missing_followup_create_fields(self, fields: dict[str, Any]) -> list[MissingField]:
        required_fields = [
            ("contactsId", "联系人", "请选择本次跟进绑定的联系人。"),
            ("followupWay", "跟进方式", "请选择跟进方式。"),
            ("principal", "负责人", "请选择负责人。"),
            ("followupTime", "跟进时间", "请补充跟进时间。"),
            ("state", "状态", "请选择跟进状态。"),
            ("followupContent", "跟进内容", "请补充跟进内容。"),
        ]
        return [
            MissingField(field=field, label=label, question=question)
            for field, label, question in required_fields
            if self._is_blank(fields.get(field))
        ]

    def _set_current_user_select_field(
        self,
        preview: dict[str, Any],
        items: list[dict[str, Any]],
        value_key: str,
        label_key: str,
        current_user: dict[str, Any],
    ) -> None:
        """Default a followup owner field to the current Java CRM user."""
        current_user_id = str(
            current_user.get("userId")
            or current_user.get("id")
            or preview.get(value_key)
            or ""
        ).strip()
        current_user_name = str(
            current_user.get("userName")
            or current_user.get("name")
            or preview.get(label_key)
            or ""
        ).strip()
        if current_user_id:
            preview[value_key] = current_user_id
            preview[label_key] = current_user_name
            return
        self._set_customer_select_field(
            preview,
            items,
            value_key,
            value_key,
            (label_key,),
            preview.get(label_key) or preview.get(value_key) or "",
            "",
        )

    async def _resolve_customer_for_action(
        self,
        *,
        intent: ExtractedCrmIntent,
        action: str,
        confirm_operation: str,
        zero_reply: str,
        one_reply: str,
        many_reply: str,
        preview: dict[str, Any],
        options: dict[str, list[dict[str, Any]]] | None = None,
        metadata_version: str | None = None,
        post_resolve_hook: Any | None = None,
        candidates: list[CrmCandidate] | None = None,
    ) -> CrmWorkflowPreviewResponse:
        """统一处理客户解析后的 0/1/多候选分支。"""
        confirm_payload_base: dict[str, Any] = {}
        preview_payload = preview
        if options is not None:
            confirm_payload_base["options"] = options
            preview_payload = {**preview, "options": options}
        if metadata_version is not None:
            confirm_payload_base["metadataVersion"] = metadata_version
            confirm_payload_base["metadataRefreshedAt"] = metadata_version
        if candidates is None:
            candidates = self.resolution_repository.resolve_customer(
                CustomerSearchHint(name=intent.customer_name, phone=intent.phone),
            )
        if not candidates:
            return CrmWorkflowPreviewResponse(
                state="need_more_info",
                intent=intent.action,
                action=action,
                reply=zero_reply,
                targetName=intent.customer_name,
                preview=preview_payload,
                confirmPayload={
                    "operation": confirm_operation,
                    "workflowId": generate_prefixed_id("wf"),
                    "fields": preview,
                    **confirm_payload_base,
                },
            )
        if len(candidates) == 1 and candidates[0].confidence >= 0.85:
            candidate = candidates[0]
            resolved_preview = self._build_resolved_action_preview(
                confirm_operation,
                preview,
                candidate,
            )
            missing_fields: list[MissingField] = []
            if post_resolve_hook is not None:
                hook_result = post_resolve_hook(resolved_preview, candidate)
                if isawaitable(hook_result):
                    hook_result = await hook_result
                if isinstance(hook_result, tuple):
                    resolved_preview = hook_result[0]
                    missing_fields = list(hook_result[1] or [])
                elif isinstance(hook_result, dict):
                    resolved_preview = hook_result
            resolved_options = options
            if options is not None and isinstance(resolved_preview.get("contactOptions"), list):
                resolved_options = {
                    **options,
                    "contact": resolved_preview.get("contactOptions", []),
                }
                confirm_payload_base["options"] = resolved_options
            workflow_state = "need_more_info" if missing_fields else "needs_confirmation"
            reply = (
                "新增跟进记录前还缺少必填字段，请补充后再提交。"
                if missing_fields
                else one_reply
            )
            return CrmWorkflowPreviewResponse(
                state=workflow_state,
                intent=intent.action,
                action=action,
                reply=reply,
                targetId=candidate.id,
                targetName=candidate.name,
                candidates=candidates,
                preview={**resolved_preview, "options": resolved_options} if resolved_options is not None else resolved_preview,
                missingFields=missing_fields,
                confirmPayload={
                    "operation": confirm_operation,
                    "workflowId": generate_prefixed_id("wf"),
                    "targetId": candidate.id,
                    "fields": resolved_preview,
                    **confirm_payload_base,
                },
            )
        return CrmWorkflowPreviewResponse(
            state="needs_target_selection",
            intent=intent.action,
            action=action,
            reply=many_reply,
            targetName=intent.customer_name,
            candidates=candidates,
            preview=preview_payload,
            confirmPayload={
                "operation": confirm_operation,
                "workflowId": generate_prefixed_id("wf"),
                "fields": preview,
                **confirm_payload_base,
            },
        )

    def _build_resolved_action_preview(
        self,
        operation: str,
        preview: dict[str, Any],
        candidate: CrmCandidate,
    ) -> dict[str, Any]:
        """为已解析到唯一目标的写入动作补齐确认卡字段。"""
        resolved_preview = dict(preview)
        if operation == "create_followup":
            resolved_preview["customerId"] = candidate.id
            resolved_preview["customerName"] = candidate.name
            resolved_preview["relationId"] = candidate.id
            resolved_preview["relationName"] = candidate.name
            resolved_preview.setdefault("relatedType", "1976485249074241536")
            resolved_preview.setdefault("relatedTypeName", "客户")
            resolved_preview.setdefault("businessTypeName", "客户")
        return resolved_preview

    def _current_datetime_text(self) -> str:
        """生成 Java CRM 常用的本地日期时间字符串。"""
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def _infer_followup_way_name(self, text: str) -> str:
        """从用户口语中推断跟进方式展示名称。"""
        if any(word in text for word in ["电话", "致电", "通话"]):
            return "电话"
        if any(word in text for word in ["短信"]):
            return "短信"
        if any(word in text for word in ["微信"]):
            return "微信"
        if any(word in text for word in ["会议", "会谈"]):
            return "会议"
        if any(word in text for word in ["拜访", "见了", "去了"]):
            return "拜访"
        return "跟进"

    def _need_customer_name(self, reply: str) -> CrmWorkflowPreviewResponse:
        return CrmWorkflowPreviewResponse(
            state="need_more_info",
            intent="unknown",
            reply=reply,
            missingFields=[
                MissingField(
                    field="customer_name",
                    label="客户名称",
                    question="请补充客户名称。",
                )
            ],
        )

    def _resolve_customer_create_defaults(self) -> dict[str, object]:
        """查询新增客户默认类型/分类，并把可选项一起返回给前端展示。"""
        if not self.metadata_repository or not self.defaults:
            return {}
        customer_type = self.metadata_repository.get_customer_type(self.defaults.customer_type_id)
        category = self.metadata_repository.get_customer_category(
            self.defaults.customer_category_id,
        )
        return {
            "customerTypeId": self.defaults.customer_type_id,
            "customerTypeName": customer_type.name if customer_type else "客户默认类型",
            "categoryId": self.defaults.customer_category_id,
            "categoryName": category.name if category else "企业客户",
            "customerTypeOptions": [
                {"id": option.id, "name": option.name}
                for option in self.metadata_repository.list_customer_types(limit=10)
            ],
            "categoryOptions": [
                {"id": option.id, "name": option.name}
                for option in self.metadata_repository.list_customer_categories(limit=10)
            ],
            "customerGroupOptions": [
                {"id": option.id, "name": option.name}
                for option in self.metadata_repository.list_customer_groups(limit=50)
            ],
        }
