import json
import re
from typing import Protocol

from app.ai.base import LLMClient, LLMCompletionRequest, LLMMessage
from app.schemas.crm_query import CrmQueryResponse


class AssistantConversationState(Protocol):
    """助手会话状态协议，只关心上下文读写能力。"""

    def get_last_query_context(self, conversation_id: str) -> dict | None:
        """读取最近一次查询上下文。"""

    def set_last_query_context(self, conversation_id: str, context: dict) -> None:
        """保存最近一次查询上下文。"""


StructuredReply = tuple[str, str, bool, dict | None]


class AssistantContextWorkflow:
    """处理上下文相关的查询追问、字段问答和总结分析。

    这一层不负责真正查 CRM，也不负责新增/修改写库；它只做三件事：
    1. 保存上一轮查询结果到会话上下文。
    2. 从上一轮上下文里直接回答确定性字段问题。
    3. 把“它最近跟进”这类追问改写为带实体名称的查询语句。
    """

    def __init__(
        self,
        llm_client: LLMClient,
        conversation_state: AssistantConversationState | None,
    ) -> None:
        self.llm_client = llm_client
        self.conversation_state = conversation_state

    def save_last_query_context(
        self,
        conversation_id: str | None,
        query_result: CrmQueryResponse,
    ) -> None:
        """保存最近一次查询结果，供后续“它/这个客户/第一条”等追问使用。"""
        if not conversation_id or not self.conversation_state:
            return
        if query_result.state == "needs_target_selection" and query_result.intent in {
            "query_customer",
            "query_contacts",
            "query_followups",
        }:
            items = [
                {
                    "customerId": candidate.id,
                    "customerName": candidate.name,
                    "ownerId": candidate.owner_id,
                    "ownerName": candidate.owner_name,
                    "deptId": candidate.dept_id,
                    "phone": candidate.phone,
                    "tel": candidate.tel,
                    "latestFollowupTime": candidate.latest_followup_time,
                    "contactCount": candidate.contact_count,
                }
                for candidate in query_result.candidates
            ]
            if items:
                self.conversation_state.set_last_query_context(
                    conversation_id,
                    {
                        "type": "customer_list",
                        "targetName": query_result.target_name,
                        "items": items[:10],
                        "currentItem": None,
                        "sourceIntent": query_result.intent,
                    },
                )
            return
        if query_result.state != "completed":
            return
        if query_result.intent == "query_leads_pool":
            items = query_result.result.get("items", [])
            if not isinstance(items, list):
                return
            context = {
                "type": "lead_pool",
                "items": items[:10],
                "currentItem": (
                    items[0] if len(items) == 1 and isinstance(items[0], dict) else None
                ),
                "sourceIntent": query_result.intent,
            }
            self.conversation_state.set_last_query_context(conversation_id, context)
            return
        if query_result.intent == "query_followups":
            items = query_result.result.get("items", [])
            if not isinstance(items, list):
                return
            self.conversation_state.set_last_query_context(
                conversation_id,
                {
                    "type": "followup_records",
                    "targetId": query_result.target_id,
                    "targetName": query_result.target_name,
                    "items": items[:10],
                    "currentItem": (
                        items[0] if len(items) == 1 and isinstance(items[0], dict) else None
                    ),
                    "sourceIntent": query_result.intent,
                },
            )
            return
        if query_result.intent == "query_customer":
            items = query_result.result.get("items", [])
            if isinstance(items, list) and items:
                self.conversation_state.set_last_query_context(
                    conversation_id,
                    {
                        "type": "customer_list" if len(items) > 1 else "customer",
                        "targetId": query_result.target_id,
                        "targetName": query_result.target_name,
                        "items": items[:10],
                        "currentItem": (
                            items[0] if len(items) == 1 and isinstance(items[0], dict) else None
                        ),
                        "sourceIntent": query_result.intent,
                        "result": query_result.result,
                    },
                )
                return
        if query_result.target_id or query_result.target_name:
            self.conversation_state.set_last_query_context(
                conversation_id,
                {
                    "type": "customer",
                    "targetId": query_result.target_id,
                    "targetName": query_result.target_name,
                    "sourceIntent": query_result.intent,
                    "result": query_result.result,
                },
            )

    def answer_from_last_query_context(
        self,
        user_text: str,
        conversation_id: str | None,
    ) -> StructuredReply | None:
        """从最近查询上下文里回答短追问。"""
        if not conversation_id or not self.conversation_state:
            return None
        if not self._looks_like_contextual_followup(user_text):
            return None
        context = self.conversation_state.get_last_query_context(conversation_id)
        if not context:
            return None
        if context.get("type") == "customer":
            return self._try_answer_from_customer_context(user_text, context)
        if context.get("type") == "followup_records":
            return self._try_answer_from_followup_context(user_text, conversation_id, context)
        if context.get("type") != "lead_pool":
            return None
        current_item = context.get("currentItem")
        items = context.get("items")
        if isinstance(items, list) and len(items) > 1:
            selected_item = self._select_lead_context_item(user_text, items)
            if selected_item:
                self.conversation_state.set_last_query_context(
                    conversation_id,
                    {
                        **context,
                        "currentItem": selected_item,
                    },
                )
                return (
                    self._format_lead_context_detail_reply(selected_item, user_text),
                    "query_result",
                    False,
                    None,
                )
        if isinstance(current_item, dict):
            return (
                self._format_lead_context_detail_reply(current_item, user_text),
                "query_result",
                False,
                None,
            )
        if isinstance(items, list) and len(items) > 1:
            return (
                "上一轮查询里有多条线索。你可以说“第一条的所有信息”或直接说公司名称，我再继续展开。",
                "need_more_info",
                False,
                None,
            )
        return None

    def build_contextual_query_text(
        self,
        user_text: str,
        conversation_id: str | None,
    ) -> str | None:
        """把“看它最近跟进”改写成带客户名的查询，交给统一查询服务执行。"""
        if not conversation_id or not self.conversation_state:
            return None
        if not self.has_context_reference(user_text):
            return None
        context = self.conversation_state.get_last_query_context(conversation_id)
        if not context:
            return None
        target_name = self._resolve_context_target_name(context)
        if not target_name:
            return None
        limit = self._extract_context_query_limit(user_text)
        if any(word in user_text for word in ["跟进", "沟通记录", "拜访记录", "最近联系"]):
            return f"查询{target_name}最近 {limit} 条跟进记录"
        if any(word in user_text for word in ["联系人", "联系方式", "电话", "手机"]):
            return f"查询{target_name}最近 {limit} 个联系人"
        if any(
            word in user_text
            for word in ["客户资料", "客户信息", "资料", "信息", "负责人", "等级"]
        ):
            return f"查询{target_name}客户资料"
        return None

    async def create_context_chat_reply(
        self,
        user_text: str,
        conversation_id: str | None,
    ) -> StructuredReply | None:
        """基于上一轮已查数据做总结、分析、建议，不强行套固定查询意图。"""
        if not conversation_id or not self.conversation_state:
            return None
        if not self.has_context_reference(user_text):
            return None
        if not any(
            word in user_text
            for word in ["总结", "概括", "分析", "怎么看", "建议", "风险", "重点", "整理一下"]
        ):
            return None
        context = self.conversation_state.get_last_query_context(conversation_id)
        if not context:
            return None
        context_text = json.dumps(context, ensure_ascii=False, default=str)
        request = LLMCompletionRequest(
            messages=[
                LLMMessage(
                    role="system",
                    content=(
                        "你是 IntelliSales CRM 小程序里的销售 AI 助手。"
                        "用户现在不是要重新查询数据库，而是要基于上一轮已查询出的 "
                        "CRM 数据做总结或分析。"
                        "你只能使用用户消息和已给出的上下文数据，不要编造新客户、新跟进或不存在的字段。"
                        "如果上下文数据不足，就明确说明目前只能总结已知字段。"
                    ),
                ),
                LLMMessage(
                    role="user",
                    content=f"用户问题：{user_text}\n\n上一轮 CRM 上下文 JSON：{context_text}",
                ),
            ],
            temperature=0.2,
        )
        response = await self.llm_client.complete(request)
        return (response.content, "context_chat", False, None)

    def has_context_reference(self, user_text: str) -> bool:
        """判断用户是否在引用上一轮对象。"""
        return any(
            word in user_text
            for word in [
                "它",
                "这个",
                "这个客户",
                "该客户",
                "那个",
                "那一个",
                "上一条",
                "上一个",
                "刚才",
            ]
        )

    def _try_answer_from_customer_context(
        self,
        user_text: str,
        context: dict,
    ) -> StructuredReply | None:
        """从上一轮客户资料里直接回答字段类问题，例如“这个客户谁负责”。"""
        result = context.get("result")
        if not isinstance(result, dict):
            return None
        customer_name = str(context.get("targetName") or result.get("customerName") or "这个客户")
        field_rules = [
            (["谁负责", "负责人", "负责的"], "ownerName", "负责人"),
            (["等级", "客户等级"], "customerLevel", "客户等级"),
            (["手机"], "phone", "手机"),
            (["电话"], "tel", "电话"),
            (["邮箱"], "email", "邮箱"),
            (["最近跟进时间"], "latestFollowupTime", "最近跟进时间"),
            (["联系人数量", "多少联系人"], "contactCount", "联系人数量"),
            (["跟进数量", "多少跟进"], "followupCount", "跟进数量"),
        ]
        for keywords, field_name, label in field_rules:
            if not any(keyword in user_text for keyword in keywords):
                continue
            value = result.get(field_name)
            if value in (None, ""):
                return (
                    f"{customer_name} 的{label}当前资料里没有记录。",
                    "query_result",
                    False,
                    None,
                )
            return (
                f"{customer_name} 的{label}：{value}",
                "query_result",
                False,
                None,
            )
        if any(
            word in user_text
            for word in ["所有信息", "全部信息", "完整信息", "详细信息", "详情"]
        ):
            return (
                self._format_customer_context_detail_reply(result),
                "query_result",
                False,
                None,
            )
        return None

    def _try_answer_from_followup_context(
        self,
        user_text: str,
        conversation_id: str,
        context: dict,
    ) -> StructuredReply | None:
        """基于上一轮跟进列表，回答“第一条详细一点”这类追问。"""
        current_item = context.get("currentItem")
        items = context.get("items")
        if isinstance(current_item, dict):
            return (
                self._format_followup_context_detail_reply(current_item, context),
                "query_result",
                False,
                None,
            )
        if isinstance(items, list) and items:
            selected_item = self._select_lead_context_item_by_index(user_text, items)
            if selected_item:
                self.conversation_state.set_last_query_context(
                    conversation_id,
                    {
                        **context,
                        "currentItem": selected_item,
                    },
                )
                return (
                    self._format_followup_context_detail_reply(selected_item, context),
                    "query_result",
                    False,
                    None,
                )
            if len(items) == 1 and isinstance(items[0], dict):
                return (
                    self._format_followup_context_detail_reply(items[0], context),
                    "query_result",
                    False,
                    None,
                )
            return (
                "上一轮查询里有多条跟进记录。你可以说“第一条详细一点”，我再继续展开。",
                "need_more_info",
                False,
                None,
            )
        return None

    def _looks_like_contextual_followup(self, user_text: str) -> bool:
        """判断一句话是否像是在追问上一轮查询对象。"""
        contextual_words = [
            "它",
            "这个",
            "这条",
            "这一条",
            "这一个",
            "那个",
            "那条",
            "那一个",
            "刚才",
            "上一个",
            "上一条",
            "这个线索",
            "那个线索",
            "这个客户",
            "该客户",
        ]
        detail_words = [
            "所有信息",
            "全部信息",
            "完整信息",
            "详细信息",
            "详细一点",
            "详细点",
            "更详细",
            "详细",
            "详情",
            "展开",
            "展开一下",
            "多一点",
            "太简略",
            "太简单",
            "不够详细",
            "谁负责",
            "负责人",
            "负责的",
            "业务类别",
            "业务线",
            "来源",
            "等级",
            "状态",
        ]
        expansion_words = [
            "详细一点",
            "详细点",
            "更详细",
            "展开",
            "展开一下",
            "多一点",
            "太简略",
            "太简单",
        ]
        ordinal_words = ["第一条", "第二条", "第三条", "第1条", "第2条", "第3条"]
        if any(word in user_text for word in expansion_words):
            return True
        if any(word in user_text for word in ordinal_words):
            return True
        return any(word in user_text for word in contextual_words) and any(
            word in user_text for word in detail_words
        )

    def _select_lead_context_item(self, user_text: str, items: list) -> dict | None:
        """从上一轮线索列表中，根据序号或文本线索选择用户真正指向的那条记录。"""
        selected_by_index = self._select_lead_context_item_by_index(user_text, items)
        if selected_by_index:
            return selected_by_index

        scored_items: list[tuple[int, dict]] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            score = self._score_lead_context_item(user_text, item)
            if score > 0:
                scored_items.append((score, item))

        if not scored_items:
            return None
        scored_items.sort(key=lambda scored: scored[0], reverse=True)
        best_score, best_item = scored_items[0]
        second_score = scored_items[1][0] if len(scored_items) > 1 else 0
        if second_score == best_score:
            return None
        return best_item

    def _select_lead_context_item_by_index(self, user_text: str, items: list) -> dict | None:
        """识别“第一条 / 第1条”这类序号引用。"""
        match = re.search(r"第\s*(\d+|[一二两三四五六七八九十])\s*(?:一)?\s*条", user_text)
        if not match:
            return None
        index_text = match.group(1)
        chinese_index_map = {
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
        item_index = int(index_text) if index_text.isdigit() else chinese_index_map.get(index_text)
        if not item_index:
            return None
        zero_based_index = item_index - 1
        if zero_based_index < 0 or zero_based_index >= len(items):
            return None
        item = items[zero_based_index]
        return item if isinstance(item, dict) else None

    def _score_lead_context_item(self, user_text: str, item: dict) -> int:
        """按上一轮结果里的关键字段打分，支持“长虹的小陈总”这种自然引用。"""
        field_weights = {
            "company": 30,
            "contactName": 24,
            "leadId": 40,
            "mobilePhone": 35,
            "phone": 35,
            "ownerName": 10,
            "sourceName": 8,
            "levelName": 5,
            "groupName": 6,
        }
        score = 0
        for field_name, weight in field_weights.items():
            raw_value = item.get(field_name)
            if raw_value in (None, ""):
                continue
            value = str(raw_value).strip()
            if not value:
                continue
            if value in user_text:
                score += weight
                continue
            if len(value) >= 4 and any(
                part and part in value for part in self._extract_text_tokens(user_text)
            ):
                score += max(1, weight // 3)
        return score

    def _extract_text_tokens(self, user_text: str) -> list[str]:
        """提取用于弱匹配的中文、英文、数字片段。"""
        return [
            token
            for token in re.findall(r"[\u4e00-\u9fa5A-Za-z0-9]+", user_text)
            if len(token) >= 2
        ]

    def _resolve_context_target_name(self, context: dict) -> str | None:
        """从不同类型的查询上下文里提取可继续查询的客户或公司名称。"""
        target_name = context.get("targetName")
        if target_name:
            return str(target_name)
        current_item = context.get("currentItem")
        if isinstance(current_item, dict):
            return current_item.get("company") or current_item.get("customerName")
        items = context.get("items")
        if isinstance(items, list) and len(items) == 1 and isinstance(items[0], dict):
            return items[0].get("company") or items[0].get("customerName")
        return None

    def _extract_context_query_limit(self, user_text: str) -> int:
        """从上下文追问里提取数量，例如“最近两条跟进”。"""
        number_match = re.search(r"(\d+)\s*[条个]", user_text)
        if number_match:
            return min(max(int(number_match.group(1)), 1), 20)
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
        chinese_match = re.search(r"([一二两三四五六七八九十])\s*[条个]", user_text)
        if chinese_match:
            return chinese_number_map[chinese_match.group(1)]
        return 5

    def _format_lead_context_detail_reply(self, item: dict, user_text: str) -> str:
        """格式化上一轮选中的线索详情。"""
        wants_full_detail = any(
            word in user_text
            for word in [
                "所有信息",
                "全部信息",
                "完整信息",
                "详细信息",
                "详细一点",
                "详细点",
                "更详细",
                "详细",
                "详情",
                "展开",
                "多一点",
                "太简略",
                "太简单",
                "不够详细",
            ]
        )
        if not wants_full_detail and ("谁负责" in user_text or "负责的" in user_text):
            owner_name = item.get("ownerName") or "未分配负责人"
            company = item.get("company") or "上一条线索"
            return f"{company} 这条线索的负责人：{owner_name}。"
        field_labels = [
            ("leadId", "线索ID"),
            ("company", "公司名称"),
            ("contactName", "联系人"),
            ("mobilePhone", "手机"),
            ("phone", "电话"),
            ("email", "邮箱"),
            ("sourceName", "线索来源"),
            ("marketActivityTypeName", "活动类型"),
            ("marketActivityName", "活动名称"),
            ("onlineChannelName", "网络渠道"),
            ("levelName", "线索等级"),
            ("busiTypeName", "业务类别"),
            ("busiLineName", "业务线"),
            ("businessName", "行业"),
            ("classificationName", "分级"),
            ("ownerName", "负责人"),
            ("groupName", "所属公海/线索组"),
            ("leadsOrgName", "所属组织"),
            ("stateName", "线索状态"),
            ("typeName", "线索类型"),
            ("department", "部门"),
            ("job", "职务"),
            ("area", "地区"),
            ("detailedAddress", "详细地址"),
            ("remark", "备注"),
            ("createdAt", "创建/更新时间"),
        ]
        company = item.get("company") or "上一条线索"
        lines = [f"这是 {company} 这条线索的已知完整信息：", ""]
        for key, label in field_labels:
            value = item.get(key)
            if value not in (None, ""):
                lines.append(f"{label}：{value}")
        return "\n".join(lines)

    def _format_followup_context_detail_reply(self, item: dict, context: dict) -> str:
        """格式化单条跟进记录详情，供上下文追问使用。"""
        target_name = context.get("targetName") or "上一位客户"
        lines = [f"这是 {target_name} 这条跟进记录的详细信息：", ""]
        field_labels = [
            ("followupId", "跟进ID"),
            ("followupTime", "跟进时间"),
            ("followupWay", "跟进方式"),
            ("content", "跟进内容"),
            ("location", "地点"),
            ("relationName", "关联对象"),
            ("businessTypeName", "业务类型"),
            ("createTime", "创建时间"),
        ]
        for key, label in field_labels:
            value = item.get(key)
            if value not in (None, ""):
                lines.append(f"{label}：{value}")
        return "\n".join(lines)

    def _format_customer_context_detail_reply(self, profile: dict) -> str:
        """格式化上一轮客户资料上下文的完整字段。"""
        customer_name = profile.get("customerName") or "这个客户"
        lines = [f"这是 {customer_name} 的已知客户资料：", ""]
        field_labels = [
            ("customerId", "客户ID"),
            ("customerName", "客户名称"),
            ("ownerName", "负责人"),
            ("customerLevel", "客户等级"),
            ("phone", "手机"),
            ("tel", "电话"),
            ("email", "邮箱"),
            ("fullAddress", "地址"),
            ("property", "客户性质"),
            ("intentionProduct", "意向产品"),
            ("briefIntroduction", "简介"),
            ("latestFollowupTime", "最近跟进时间"),
            ("contactCount", "联系人数量"),
            ("followupCount", "跟进数量"),
        ]
        for key, label in field_labels:
            value = profile.get(key)
            if value not in (None, ""):
                lines.append(f"{label}：{value}")
        return "\n".join(lines)
