import json
import logging
import re
from dataclasses import dataclass
from inspect import isawaitable
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.ai.base import LLMClient, LLMCompletionRequest, LLMMessage
from app.repositories.crm_metadata_repository import CrmMetadataRepository
from app.repositories.crm_resolution_repository import CrmResolutionRepository, CustomerSearchHint
from app.schemas.crm_workflow import (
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
    ) -> None:
        self.llm_client = llm_client
        self.resolution_repository = resolution_repository
        self.metadata_repository = metadata_repository
        self.defaults = defaults
        self.lead_metadata_service = lead_metadata_service
        self.current_user_service = current_user_service

    async def preview(self, user_text: str) -> CrmWorkflowPreviewResponse:
        """根据用户输入生成前端可展示的 workflow 预览。"""
        intent = await self._extract_intent(user_text)
        logger.info("CRM workflow 意图解析完成 text=%s intent=%s", user_text, intent.model_dump())

        if intent.action == "create_lead":
            return await self._preview_lead_create(intent, user_text)
        if intent.action == "create_customer":
            return self._preview_customer_create(intent)
        if intent.action == "update_customer":
            return self._preview_customer_update(intent)
        if intent.action == "create_contact":
            return self._preview_contact_create(intent)
        if intent.action == "create_followup":
            return self._preview_followup_create(intent)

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
            return self._parse_intent_json(response.content)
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
        if any(word in user_text for word in lead_words):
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
            phone=phone_match.group(0) if phone_match else None,
            followup_content=user_text if action == "create_followup" else None,
            fields=fields,
        )

    def _guess_customer_name(self, user_text: str) -> str | None:
        """从常见语音表达中粗略提取客户名称。"""
        patterns = [
            r"把(.+?)的客户等级",
            r"给(.+?)新增",
            r"查一下(.+?)最近",
            r"今天.*?见了(.+?)的",
            r"新增(.+?)(?:客户|公司)",
        ]
        for pattern in patterns:
            match = re.search(pattern, user_text)
            if match:
                return match.group(1).strip(" ，,。")
        return None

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
        self._set_required_option(
            preview,
            groups,
            "pools",
            "theirPool",
            "theirPoolName",
            fields.get("their_pool", fields.get("theirPool")),
            user_text,
        )
        self._set_required_option(
            preview,
            groups,
            "orgs",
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
            self._set_first_option(preview, groups, "orgs", "leadsOrg", "leadsOrgName")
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
            "leadsTheirGroup": self._items(groups, "orgs"),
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
        """匹配必填选项，匹配不到时保留空值并交给前端选择。"""
        matched = self._match_option(groups, group_key, hint, user_text, allow_single=True)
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
        items = self._items(groups, group_key)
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
        items = group.get("items") if isinstance(group, dict) else []
        return [item for item in items if isinstance(item, dict)]

    def _normalize_match_text(self, value: str) -> str:
        """把选项和用户文本规整成便于模糊匹配的字符串。"""
        return re.sub(r"[\s，。、“”\"'（）()【】\[\]：:；;_-]", "", value).lower()

    def _preview_customer_create(self, intent: ExtractedCrmIntent) -> CrmWorkflowPreviewResponse:
        if not intent.customer_name:
            return self._need_customer_name("新增客户需要客户名称。请告诉我客户公司名称。")

        candidates = self.resolution_repository.resolve_customer(
            CustomerSearchHint(name=intent.customer_name, phone=intent.phone),
        )
        defaults = self._resolve_customer_create_defaults()
        preview = {
            "customerName": intent.customer_name,
            **defaults,
            "phone": intent.phone,
            **intent.fields,
        }
        if candidates:
            return CrmWorkflowPreviewResponse(
                state="needs_duplicate_decision",
                intent="create_customer",
                action="prepare_customer_create",
                reply="发现疑似重复客户，请选择更新现有客户，或确认新建一条客户。",
                targetName=intent.customer_name,
                candidates=candidates,
                preview=preview,
                confirmPayload={"operation": "create_customer", "fields": preview},
            )
        return CrmWorkflowPreviewResponse(
            state="needs_confirmation",
            intent="create_customer",
            action="prepare_customer_create",
            reply="我已整理出新增客户草稿，请确认后再写入 CRM。",
            targetName=intent.customer_name,
            preview=preview,
            confirmPayload={"operation": "create_customer", "fields": preview},
        )

    def _preview_customer_update(self, intent: ExtractedCrmIntent) -> CrmWorkflowPreviewResponse:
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

        return self._resolve_customer_for_action(
            intent=intent,
            action="prepare_customer_update",
            confirm_operation="update_customer",
            zero_reply=f"没找到名称为“{intent.customer_name}”的客户，要新建客户还是换个名字？",
            one_reply="已找到唯一客户，请确认修改内容后再执行。",
            many_reply="找到多个可能客户，请先选择要修改的目标客户。",
            preview={"fields": intent.fields},
        )

    def _preview_contact_create(self, intent: ExtractedCrmIntent) -> CrmWorkflowPreviewResponse:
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
            return CrmWorkflowPreviewResponse(
                state="need_more_info",
                intent="create_contact",
                action="prepare_contact_create",
                reply="新增联系人前还缺少必要信息，请补充。",
                missingFields=missing_fields,
            )
        return self._resolve_customer_for_action(
            intent=intent,
            action="prepare_contact_create",
            confirm_operation="create_contact",
            zero_reply=f"没找到客户“{intent.customer_name}”，请先新建客户或换个名称。",
            one_reply="已找到联系人所属客户，请确认联系人信息后再写入。",
            many_reply="找到多个同名客户，请先选择联系人属于哪一个客户。",
            preview={
                "contactName": intent.contact_name,
                "phone": intent.phone,
                **intent.fields,
            },
        )

    def _preview_followup_create(self, intent: ExtractedCrmIntent) -> CrmWorkflowPreviewResponse:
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
        return self._resolve_customer_for_action(
            intent=intent,
            action="prepare_followup_create",
            confirm_operation="create_followup",
            zero_reply=f"没找到客户“{intent.customer_name}”，要新建客户还是换个名字？",
            one_reply="已找到唯一客户，请确认跟进内容后再保存。",
            many_reply="找到多个可能客户，请先选择这条跟进属于哪一个客户。",
            preview={
                "followupContent": intent.followup_content,
                "followupTime": intent.followup_time,
                "contactName": intent.contact_name,
            },
        )

    def _resolve_customer_for_action(
        self,
        *,
        intent: ExtractedCrmIntent,
        action: str,
        confirm_operation: str,
        zero_reply: str,
        one_reply: str,
        many_reply: str,
        preview: dict[str, Any],
    ) -> CrmWorkflowPreviewResponse:
        """统一处理客户解析后的 0/1/多候选分支。"""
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
                preview=preview,
            )
        if len(candidates) == 1 and candidates[0].confidence >= 0.85:
            candidate = candidates[0]
            return CrmWorkflowPreviewResponse(
                state="needs_confirmation",
                intent=intent.action,
                action=action,
                reply=one_reply,
                targetId=candidate.id,
                targetName=candidate.name,
                candidates=candidates,
                preview=preview,
                confirmPayload={
                    "operation": confirm_operation,
                    "targetId": candidate.id,
                    "fields": preview,
                },
            )
        return CrmWorkflowPreviewResponse(
            state="needs_target_selection",
            intent=intent.action,
            action=action,
            reply=many_reply,
            targetName=intent.customer_name,
            candidates=candidates,
            preview=preview,
            confirmPayload={"operation": confirm_operation, "fields": preview},
        )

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
        }
