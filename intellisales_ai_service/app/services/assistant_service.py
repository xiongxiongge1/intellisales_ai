import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from fastapi import UploadFile

from app.ai.asr.base import AsrClient
from app.ai.base import LLMClient, LLMCompletionRequest, LLMMessage
from app.schemas.assistant import AssistantTextMessageCreate, AssistantVoiceMessageCreate
from app.schemas.crm_query import CrmQueryResponse
from app.schemas.crm_workflow import CrmWorkflowPreviewResponse
from app.services.assistant_context_workflow import AssistantContextWorkflow
from app.utils.id_generator import generate_prefixed_id

logger = logging.getLogger("intellisales.assistant")


@dataclass(frozen=True)
class VoiceUploadRecord:
    voice_id: str
    file_url: str
    format: str
    duration_ms: int | None


@dataclass(frozen=True)
class AssistantMessageRecord:
    message_id: str
    input_type: str
    transcript: str
    reply: str
    next_action: str
    need_confirm: bool
    voice_id: str | None = None
    workflow: dict | None = None


class CrmQueryTool(Protocol):
    """CRM 查询工具协议。

    聊天服务只依赖 query 方法，不关心查询工具内部如何解析客户和查库。
    """

    async def query(self, user_text: str) -> CrmQueryResponse:
        """执行 CRM 查询并返回统一查询结果。"""

    async def query_selected_customer(
        self,
        *,
        intent: str,
        customer_id: str,
        customer_name: str,
        limit: int = 5,
    ) -> CrmQueryResponse:
        """按用户已选择的客户 ID 继续查询，避免再次进入模糊客户解析。"""


class CrmWorkflowTool(Protocol):
    """CRM 写入类 workflow 工具协议。"""

    async def preview(self, user_text: str) -> CrmWorkflowPreviewResponse:
        """生成写入或修改类操作的确认预览。"""

    async def patch_lead_create(
        self,
        current_fields: dict,
        user_text: str,
    ) -> CrmWorkflowPreviewResponse:
        """补充或修正当前新增线索草稿。"""


class AssistantConversationState(Protocol):
    """助手会话状态协议。"""

    def get_pending_workflow(self, conversation_id: str) -> dict | None:
        """读取待处理 workflow。"""

    def set_pending_workflow(self, conversation_id: str, workflow: dict) -> None:
        """保存待处理 workflow。"""

    def clear_pending_workflow(self, conversation_id: str) -> None:
        """清空待处理 workflow。"""

    def get_last_query_context(self, conversation_id: str) -> dict | None:
        """读取最近一次查询上下文。"""

    def set_last_query_context(self, conversation_id: str, context: dict) -> None:
        """保存最近一次查询上下文。"""


class AssistantService:
    """小程序聊天入口服务。

    文字和语音最终都会进入这里：
    - 查询类表达会先调用 CRM 查询 workflow。
    - 非查询表达再进入普通大模型问答。
    - 写库类表达后续会继续接入预览和确认 workflow，不能直接写库。
    """

    allowed_audio_formats = {"aac", "amr", "m4a", "mp3", "ogg-opus", "pcm", "silk", "speex", "wav"}

    def __init__(
        self,
        upload_dir: Path | str,
        asr_client: AsrClient,
        llm_client: LLMClient,
        default_audio_format: str = "mp3",
        crm_query_service: CrmQueryTool | None = None,
        crm_workflow_service: CrmWorkflowTool | None = None,
        conversation_state: AssistantConversationState | None = None,
    ) -> None:
        self.upload_dir = Path(upload_dir)
        self.asr_client = asr_client
        self.llm_client = llm_client
        self.default_audio_format = default_audio_format
        self.crm_query_service = crm_query_service
        self.crm_workflow_service = crm_workflow_service
        self.conversation_state = conversation_state
        self.context_workflow = AssistantContextWorkflow(
            llm_client=llm_client,
            conversation_state=conversation_state,
        )

    async def create_text_message(
        self,
        payload: AssistantTextMessageCreate,
    ) -> AssistantMessageRecord:
        """处理小程序文字消息。"""
        text = payload.text.strip()
        routed_reply = await self._try_create_structured_reply(text, payload.conversation_id)
        reply = routed_reply[0] if routed_reply else await self._create_llm_reply(text)
        next_action = routed_reply[1] if routed_reply else "none"
        need_confirm = routed_reply[2] if routed_reply else False
        workflow = routed_reply[3] if routed_reply else None

        logger.info(
            "文字消息处理完成 client_message_id=%s text=%s reply=%s next_action=%s",
            payload.client_message_id,
            text,
            reply,
            next_action,
        )
        return AssistantMessageRecord(
            message_id=generate_prefixed_id("msg"),
            input_type="text",
            transcript=text,
            reply=reply,
            next_action=next_action,
            need_confirm=need_confirm,
            workflow=workflow,
        )

    async def save_voice_upload(
        self,
        file: UploadFile,
        *,
        client_message_id: str | None,
        duration_ms: int | None,
        audio_format: str | None,
    ) -> VoiceUploadRecord:
        """保存小程序上传的语音文件，并返回后续识别使用的内部引用。"""
        voice_id = generate_prefixed_id("voice")
        normalized_format = self._resolve_audio_format(file.filename, audio_format)
        self.upload_dir.mkdir(parents=True, exist_ok=True)

        file_path = self.upload_dir / f"{voice_id}.{normalized_format}"
        file_bytes = await file.read()
        file_path.write_bytes(file_bytes)
        logger.info(
            "语音文件保存完成 client_message_id=%s voice_id=%s file_name=%s file_size=%s "
            "duration_ms=%s format=%s path=%s",
            client_message_id,
            voice_id,
            file.filename,
            len(file_bytes),
            duration_ms,
            normalized_format,
            file_path,
        )

        return VoiceUploadRecord(
            voice_id=voice_id,
            file_url=f"local://{file_path.as_posix()}",
            format=normalized_format,
            duration_ms=duration_ms,
        )

    async def create_voice_message(
        self,
        payload: AssistantVoiceMessageCreate,
    ) -> AssistantMessageRecord:
        """识别已上传语音，并把识别文本交给同一套聊天入口处理。"""
        file_path = self._local_file_url_to_path(payload.file_url)
        audio_format = file_path.suffix.removeprefix(".")
        transcript = self.asr_client.transcribe_file(str(file_path), audio_format)
        reply = self._build_empty_voice_reply()
        next_action = "none"

        if not transcript.strip():
            logger.warning(
                "腾讯云 ASR 返回空文本 client_message_id=%s voice_id=%s audio_format=%s path=%s",
                payload.client_message_id,
                payload.voice_id,
                audio_format,
                file_path,
            )
        else:
            routed_reply = await self._try_create_structured_reply(
                transcript,
                payload.conversation_id,
            )
            reply = routed_reply[0] if routed_reply else await self._create_llm_reply(transcript)
            next_action = routed_reply[1] if routed_reply else "none"
            need_confirm = routed_reply[2] if routed_reply else False
            workflow = routed_reply[3] if routed_reply else None

        logger.info(
            "语音识别完成 client_message_id=%s voice_id=%s audio_format=%s transcript=%s reply=%s "
            "next_action=%s",
            payload.client_message_id,
            payload.voice_id,
            audio_format,
            transcript,
            reply,
            next_action,
        )

        return AssistantMessageRecord(
            message_id=generate_prefixed_id("msg"),
            input_type="voice",
            voice_id=payload.voice_id,
            transcript=transcript,
            reply=reply,
            next_action=next_action,
            need_confirm=need_confirm,
            workflow=workflow,
        )

    async def create_voice_file_message(
        self,
        file: UploadFile,
        *,
        client_message_id: str | None,
        duration_ms: int | None,
        audio_format: str | None,
        conversation_id: str | None = None,
    ) -> AssistantMessageRecord:
        """一站式处理小程序语音：上传、保存、识别、查询或问答。"""
        upload_record = await self.save_voice_upload(
            file,
            client_message_id=client_message_id,
            duration_ms=duration_ms,
            audio_format=audio_format,
        )
        voice_payload = AssistantVoiceMessageCreate(
            voiceId=upload_record.voice_id,
            fileUrl=upload_record.file_url,
            clientMessageId=client_message_id,
            conversationId=conversation_id,
        )
        return await self.create_voice_message(voice_payload)

    async def transcribe_voice_file_message(
        self,
        file: UploadFile,
        *,
        client_message_id: str | None,
        duration_ms: int | None,
        audio_format: str | None,
    ) -> AssistantMessageRecord:
        """一站式上传并识别语音，但不调用大模型。

        前端用这个接口先把语音转文字展示出来，再把 transcript 交给聊天接口继续查询或问答。
        """
        upload_record = await self.save_voice_upload(
            file,
            client_message_id=client_message_id,
            duration_ms=duration_ms,
            audio_format=audio_format,
        )
        file_path = self._local_file_url_to_path(upload_record.file_url)
        transcript = self.asr_client.transcribe_file(str(file_path), upload_record.format)
        if not transcript.strip():
            logger.warning(
                "腾讯云 ASR 返回空文本 client_message_id=%s voice_id=%s audio_format=%s path=%s",
                client_message_id,
                upload_record.voice_id,
                upload_record.format,
                file_path,
            )
        logger.info(
            "语音仅识别完成 client_message_id=%s voice_id=%s transcript=%s",
            client_message_id,
            upload_record.voice_id,
            transcript,
        )
        return AssistantMessageRecord(
            message_id=generate_prefixed_id("msg"),
            input_type="voice",
            voice_id=upload_record.voice_id,
            transcript=transcript,
            reply="",
            next_action="voice_transcribed",
            need_confirm=False,
        )

    def _resolve_audio_format(self, filename: str | None, audio_format: str | None) -> str:
        """规范化小程序传来的音频格式后缀。"""
        candidate = (audio_format or "").strip().lower().removeprefix(".")
        if not candidate and filename:
            candidate = Path(filename).suffix.lower().removeprefix(".")
        if not candidate:
            candidate = self.default_audio_format
        if candidate not in self.allowed_audio_formats:
            raise ValueError(f"Unsupported audio format: {candidate or 'unknown'}")
        return candidate

    def _local_file_url_to_path(self, file_url: str) -> Path:
        """把上传接口返回的内部 local:// 地址转换成本地文件路径。"""
        if not file_url.startswith("local://"):
            raise ValueError("Only local:// voice file URLs are supported in phase 1")
        return Path(file_url.removeprefix("local://"))

    async def _try_create_structured_reply(
        self,
        user_text: str,
        conversation_id: str | None = None,
    ) -> tuple[str, str, bool, dict | None] | None:
        """优先处理 CRM 查询和写入类 workflow，避免普通问答抢答业务操作。"""
        cancel_reply = self._try_cancel_pending_workflow(user_text, conversation_id)
        if cancel_reply:
            return cancel_reply

        self._try_block_new_task_when_pending(user_text, conversation_id)

        pending_reply = await self._try_patch_pending_workflow(user_text, conversation_id)
        if pending_reply:
            return pending_reply

        pending_query_reply = await self._try_patch_pending_query(user_text, conversation_id)
        if pending_query_reply:
            return pending_query_reply

        selected_query_reply = await self._try_select_customer_candidate_for_query(
            user_text,
            conversation_id,
        )
        if selected_query_reply:
            return selected_query_reply

        lead_assignment_reply = self._try_build_lead_assignment_preview_from_context(
            user_text,
            conversation_id,
        )
        if lead_assignment_reply:
            return lead_assignment_reply

        lead_transition_reply = self._try_build_lead_transition_preview_from_context(
            user_text,
            conversation_id,
        )
        if lead_transition_reply:
            return lead_transition_reply

        contextual_reply = self.context_workflow.answer_from_last_query_context(
            user_text,
            conversation_id,
        )
        if contextual_reply:
            return contextual_reply

        workflow_text = self._build_contextual_contact_create_text(user_text, conversation_id)
        if workflow_text and self.crm_workflow_service:
            workflow_result = await self.crm_workflow_service.preview(workflow_text)
            workflow_data = workflow_result.model_dump(by_alias=True)
            self._save_pending_workflow(conversation_id, workflow_data)
            return (
                workflow_result.reply,
                self._resolve_workflow_next_action(workflow_result),
                workflow_result.state in {"needs_confirmation", "needs_duplicate_decision"},
                workflow_data,
            )

        contact_context_reply = self._try_save_contact_info_context(user_text, conversation_id)
        if contact_context_reply:
            return contact_context_reply

        contextual_query_text = self.context_workflow.build_contextual_query_text(
            user_text,
            conversation_id,
        )
        query_text = contextual_query_text or user_text
        if not self.crm_query_service or not self._looks_like_crm_query(query_text):
            query_reply = None
        else:
            query_result = await self.crm_query_service.query(query_text)
            self.context_workflow.save_last_query_context(conversation_id, query_result)
            self._save_pending_query(conversation_id, query_text, query_result)
            query_reply = (
                self._format_crm_query_reply(query_result),
                self._resolve_next_action(query_result),
                False,
                None,
            )
        if query_reply:
            return query_reply

        context_chat_reply = await self.context_workflow.create_context_chat_reply(
            user_text,
            conversation_id,
        )
        if context_chat_reply:
            return context_chat_reply

        if not self.crm_workflow_service or not self._looks_like_crm_workflow(user_text):
            return None

        workflow_result = await self.crm_workflow_service.preview(user_text)
        workflow_data = workflow_result.model_dump(by_alias=True)
        self._save_pending_workflow(conversation_id, workflow_data)
        return (
            workflow_result.reply,
            self._resolve_workflow_next_action(workflow_result),
            workflow_result.state in {"needs_confirmation", "needs_duplicate_decision"},
            workflow_data,
        )

    def _build_contextual_contact_create_text(
        self,
        user_text: str,
        conversation_id: str | None,
    ) -> str | None:
        """把“给这个客户新增联系人”改写成带客户名的写入语句。"""
        if not conversation_id or not self.conversation_state:
            return None
        if not self._looks_like_contact_create(user_text):
            return None
        if not self.context_workflow.has_context_reference(user_text) and not self._has_context_ordinal_reference(
            user_text
        ):
            return None
        context = self.conversation_state.get_last_query_context(conversation_id)
        if not context:
            return None
        if context.get("type") == "contact_draft":
            return self._build_contact_create_text_from_contact_context(context)
        if context.get("type") not in {"customer", "customer_list"}:
            return None
        target_name = self._resolve_context_customer_name(context, user_text)
        if not target_name:
            return None
        replacements = [
            "第一条客户",
            "第二条客户",
            "第三条客户",
            "第一条",
            "第二条",
            "第三条",
            "第1条客户",
            "第2条客户",
            "第3条客户",
            "第1条",
            "第2条",
            "第3条",
            "第一个客户",
            "第二个客户",
            "第三个客户",
            "第一个",
            "第二个",
            "第三个",
            "这个客户",
            "该客户",
            "这个",
            "那个客户",
            "那个",
            "上一个客户",
            "上一条客户",
            "刚才那个客户",
            "刚才这个客户",
        ]
        for phrase in replacements:
            if phrase in user_text:
                return user_text.replace(phrase, f"{target_name}客户", 1)
        return f"给{target_name}客户{user_text}"

    def _resolve_context_customer_name(self, context: dict, user_text: str = "") -> str | None:
        """从上一轮客户上下文或列表选择中取出客户名称。"""
        selected_item = self._select_customer_context_item(user_text, context)
        if selected_item:
            customer_name = selected_item.get("customerName") or selected_item.get("company")
            if customer_name:
                return str(customer_name).strip() or None
        target_name = context.get("targetName")
        if target_name:
            return str(target_name).strip() or None
        result = context.get("result")
        if isinstance(result, dict):
            customer_name = result.get("customerName") or result.get("name")
            if customer_name:
                return str(customer_name).strip() or None
        current_item = context.get("currentItem")
        if isinstance(current_item, dict):
            customer_name = current_item.get("customerName") or current_item.get("company")
            if customer_name:
                return str(customer_name).strip() or None
        items = context.get("items")
        if isinstance(items, list) and len(items) == 1 and isinstance(items[0], dict):
            customer_name = items[0].get("customerName") or items[0].get("company")
            if customer_name:
                return str(customer_name).strip() or None
        return None

    def _try_save_contact_info_context(
        self,
        user_text: str,
        conversation_id: str | None,
    ) -> tuple[str, str, bool, dict | None] | None:
        """Remember contact details that the user says before asking to create it."""
        if not conversation_id or not self.conversation_state:
            return None
        if not self._looks_like_contact_info_context(user_text):
            return None
        fields = self._extract_contact_info_context_fields(user_text)
        if not fields:
            return None
        context = {
            "type": "contact_draft",
            "sourceIntent": "contact_info_mention",
            "rawText": user_text,
            **fields,
        }
        self.conversation_state.set_last_query_context(conversation_id, context)
        reply = self._format_contact_info_context_reply(fields)
        return (
            reply,
            "context_saved",
            False,
            {
                "state": "context_saved",
                "operation": "remember_contact",
                "fields": fields,
            },
        )

    def _looks_like_contact_info_context(self, user_text: str) -> bool:
        """Detect a contact-info mention that should be remembered, not written yet."""
        if "联系人" not in user_text:
            return False
        if self._looks_like_contact_create(user_text):
            return False
        query_words = ["查", "查询", "查看", "看看", "搜索", "找"]
        if any(word in user_text for word in query_words):
            return False
        lead_story_words = ["拜访", "认识的", "认识", "展销会", "展会", "博览会", "有意向", "意向购买"]
        if any(word in user_text for word in lead_story_words):
            return False
        return bool(self._extract_contact_info_context_fields(user_text))

    def _extract_contact_info_context_fields(self, user_text: str) -> dict[str, str]:
        """Extract lightweight contact details for multi-turn creation context."""
        fields: dict[str, str] = {}
        phone_match = re.search(r"1[3-9]\d{9}", user_text)
        if phone_match:
            fields["phone"] = phone_match.group(0)

        customer_name = self._extract_customer_name_before_contact_marker(user_text)
        if customer_name:
            fields["customerName"] = customer_name

        contact_name = self._extract_contact_name_from_info_text(user_text)
        if contact_name:
            fields["name"] = contact_name

        job = self._extract_text_after_contact_markers(
            user_text,
            ["职务是", "职务为", "职务", "职位是", "职位为", "职位", "岗位是", "岗位为", "岗位"],
        )
        if job:
            fields["job"] = job

        return fields

    def _extract_customer_name_before_contact_marker(self, user_text: str) -> str:
        match = re.search(
            r"(?:给|为)?(?P<name>[\u4e00-\u9fa5A-Za-z0-9（）()·\-]{2,40})(?:客户|公司)?的?联系人",
            user_text,
        )
        if not match:
            return ""
        value = match.group("name").strip(" ，,。；;：:")
        for prefix in ["客户", "公司"]:
            if value.startswith(prefix):
                value = value.removeprefix(prefix)
        return value.strip()

    def _extract_contact_name_from_info_text(self, user_text: str) -> str:
        match = re.search(
            r"联系人(?:是|为|叫|叫做|:|：)?\s*(?P<name>[\u4e00-\u9fa5A-Za-z][\u4e00-\u9fa5A-Za-z0-9·]{0,15})",
            user_text,
        )
        if not match:
            return ""
        value = match.group("name")
        value = re.split(r"[，,。；;：:\s]|手机号|手机|电话|职务|职位|岗位", value, maxsplit=1)[0]
        if value in {"这个", "这个联系人", "信息"}:
            return ""
        return value.strip()

    def _extract_text_after_contact_markers(self, user_text: str, markers: list[str]) -> str:
        for marker in markers:
            if marker not in user_text:
                continue
            tail = user_text.split(marker, 1)[1].strip()
            value = re.split(r"[，,。；;：:\s]", tail, maxsplit=1)[0].strip()
            if value:
                return value
        return ""

    def _format_contact_info_context_reply(self, fields: dict[str, str]) -> str:
        parts = []
        if fields.get("customerName"):
            parts.append(f"{fields['customerName']}客户")
        if fields.get("name"):
            parts.append(fields["name"])
        if fields.get("phone"):
            parts.append(f"手机号 {fields['phone']}")
        if fields.get("job"):
            parts.append(f"职务 {fields['job']}")
        summary = "，".join(parts) if parts else "这条联系人信息"
        return f"我先记下了：{summary}。你可以继续说“帮我新增这个联系人”，我会带上这些信息生成确认卡。"

    def _build_contact_create_text_from_contact_context(self, context: dict) -> str | None:
        parts = ["新增联系人"]
        customer_name = str(context.get("customerName") or "").strip()
        contact_name = str(context.get("name") or "").strip()
        phone = str(context.get("phone") or "").strip()
        job = str(context.get("job") or "").strip()
        if customer_name:
            parts[0] = f"给{customer_name}客户新增联系人"
        if contact_name:
            parts.append(f"联系人{contact_name}")
        if phone:
            parts.append(f"手机号{phone}")
        if job:
            parts.append(f"职务{job}")
        if len(parts) == 1:
            return None
        return "，".join(parts)

    def _select_customer_context_item(self, user_text: str, context: dict) -> dict | None:
        """从上一轮客户列表中按序号选择客户。"""
        items = context.get("items")
        if not isinstance(items, list):
            return None
        match = re.search(r"第\s*(\d+|[一二两三四五六七八九十])\s*(?:条|个|位)?", user_text)
        if not match:
            match = re.fullmatch(
                r"\s*(\d+|[一二两三四五六七八九十])\s*(?:条|个|位)?"
                r"(?:[\.。,:：、]?\s*.*|啊|呀|呢|吧)?\s*",
                user_text,
            )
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

    def _has_context_ordinal_reference(self, user_text: str) -> bool:
        """判断是否出现“第几条/第几个”这类列表引用。"""
        return bool(
            re.search(r"第\s*(\d+|[一二两三四五六七八九十])\s*(?:条|个|位)?", user_text)
            or re.fullmatch(
                r"\s*(\d+|[一二两三四五六七八九十])\s*(?:条|个|位)?"
                r"(?:[\.。,:：、]?\s*.*|啊|呀|呢|吧)?\s*",
                user_text,
            )
        )

    async def _try_patch_pending_query(
        self,
        user_text: str,
        conversation_id: str | None,
    ) -> tuple[str, str, bool, dict | None] | None:
        """Continue a query that previously asked for a missing customer."""
        if not conversation_id or not self.conversation_state or not self.crm_query_service:
            return None
        pending = self.conversation_state.get_pending_workflow(conversation_id)
        if not pending or pending.get("kind") != "query":
            return None
        if pending.get("state") != "need_more_info":
            return None
        customer_name = self._extract_customer_name_patch(user_text)
        if not customer_name:
            return None
        intent = str(pending.get("intent") or "")
        query_text = self._build_pending_query_text(intent, customer_name)
        if not query_text:
            return None
        query_result = await self.crm_query_service.query(query_text)
        self.context_workflow.save_last_query_context(conversation_id, query_result)
        self._save_pending_query(conversation_id, query_text, query_result)
        return (
            self._format_crm_query_reply(query_result),
            self._resolve_next_action(query_result),
            False,
            None,
        )

    async def _try_select_customer_candidate_for_query(
        self,
        user_text: str,
        conversation_id: str | None,
    ) -> tuple[str, str, bool, dict | None] | None:
        """Treat a bare number after customer candidates as selecting that customer."""
        if not conversation_id or not self.conversation_state or not self.crm_query_service:
            return None
        if self._looks_like_crm_workflow(user_text):
            return None
        context = self.conversation_state.get_last_query_context(conversation_id)
        if not context or context.get("type") != "customer_list":
            return None
        selected_item = self._select_customer_context_item(user_text, context)
        if not selected_item:
            return None
        self.conversation_state.set_last_query_context(
            conversation_id,
            {
                **context,
                "currentItem": selected_item,
            },
        )
        customer_name = str(
            selected_item.get("customerName") or selected_item.get("name") or ""
        ).strip()
        customer_id = str(
            selected_item.get("customerId") or selected_item.get("id") or ""
        ).strip()
        if not customer_name or not customer_id:
            return None
        source_intent = str(context.get("sourceIntent") or "query_customer")
        query_result = await self.crm_query_service.query_selected_customer(
            intent=source_intent,
            customer_id=customer_id,
            customer_name=customer_name,
            limit=self._extract_customer_selection_limit(context),
        )
        self.context_workflow.save_last_query_context(conversation_id, query_result)
        self._save_pending_query(
            conversation_id,
            self._build_pending_query_text(source_intent, customer_name) or customer_name,
            query_result,
        )
        return (
            self._format_crm_query_reply(query_result),
            self._resolve_next_action(query_result),
            False,
            None,
        )

    def _extract_customer_selection_limit(self, context: dict) -> int:
        """从上一轮查询上下文里恢复数量，缺省为 5。"""
        raw_limit = context.get("limit")
        try:
            return min(max(int(raw_limit), 1), 20) if raw_limit not in (None, "") else 5
        except (TypeError, ValueError):
            return 5

    def _extract_customer_name_patch(self, user_text: str) -> str | None:
        """Extract a customer name from a short follow-up like '客户名称是四平'."""
        cleaned = user_text.strip()
        patterns = [
            r"(?:客户名称|客户名|客户|公司名称|公司名|公司)\s*(?:是|为|叫)?\s*([^，,。？?\s]+)",
            r"^([^，,。？?\s]{2,40})$",
        ]
        for pattern in patterns:
            match = re.search(pattern, cleaned)
            if match:
                value = match.group(1).strip(" ，,。？?")
                if value and value not in {"客户", "公司"}:
                    return value
        return None

    def _build_pending_query_text(self, intent: str, customer_name: str) -> str | None:
        """Build a normal query sentence from a stored query intent and target name."""
        if intent == "query_contacts":
            return f"查询{customer_name}的联系人"
        if intent == "query_followups":
            return f"查询{customer_name}最近跟进"
        if intent == "query_customer":
            return f"查询{customer_name}这个客户"
        return None

    def _save_pending_query(
        self,
        conversation_id: str | None,
        query_text: str,
        query_result: CrmQueryResponse,
    ) -> None:
        """Save incomplete query state so the next short utterance can complete it."""
        if not conversation_id or not self.conversation_state:
            return
        if query_result.state == "need_more_info":
            self.conversation_state.set_pending_workflow(
                conversation_id,
                {
                    "kind": "query",
                    "operation": query_result.intent,
                    "intent": query_result.intent,
                    "state": query_result.state,
                    "originalText": query_text,
                    "missingFields": [
                        item.model_dump(by_alias=True)
                        if hasattr(item, "model_dump")
                        else item
                        for item in query_result.missing_fields
                    ],
                },
            )
            return
        pending = self.conversation_state.get_pending_workflow(conversation_id)
        if isinstance(pending, dict) and pending.get("kind") == "query":
            self.conversation_state.clear_pending_workflow(conversation_id)

    async def _try_patch_pending_workflow(
        self,
        user_text: str,
        conversation_id: str | None,
    ) -> tuple[str, str, bool, dict | None] | None:
        """如果当前对话有未完成草稿，优先把本句当成补充/修正草稿处理。"""
        if not conversation_id or not self.conversation_state:
            return None
        pending = self.conversation_state.get_pending_workflow(conversation_id)
        if not pending:
            return None
        if pending.get("operation") == "transition_lead":
            return self._try_patch_pending_lead_transition(user_text, conversation_id, pending)
        if not self.crm_workflow_service:
            return None
        operation = pending.get("operation")
        if operation in {"create_contact", "create_customer", "create_followup"}:
            return await self._try_patch_pending_generic_workflow(
                user_text=user_text,
                conversation_id=conversation_id,
                pending=pending,
            )
        if operation != "create_lead":
            return None

        current_fields = pending.get("fields")
        if not isinstance(current_fields, dict):
            return None
        current_fields = dict(current_fields)
        if pending.get("workflowId"):
            current_fields["workflowId"] = pending.get("workflowId")
        if pending.get("metadataVersion"):
            current_fields["metadataVersion"] = pending.get("metadataVersion")
        workflow_result = await self.crm_workflow_service.patch_lead_create(
            current_fields=current_fields,
            user_text=user_text,
        )
        workflow_data = workflow_result.model_dump(by_alias=True)
        self._save_pending_workflow(conversation_id, workflow_data)
        return (
            workflow_result.reply,
            self._resolve_workflow_next_action(workflow_result),
            workflow_result.state in {"needs_confirmation", "needs_duplicate_decision"},
            workflow_data,
        )

    async def _try_patch_pending_generic_workflow(
        self,
        *,
        user_text: str,
        conversation_id: str,
        pending: dict,
    ) -> tuple[str, str, bool, dict | None] | None:
        """Patch non-lead CRM drafts by re-running preview with merged text context."""
        current_fields = pending.get("fields")
        if not isinstance(current_fields, dict):
            return None
        operation = str(pending.get("operation") or "")
        preview_text = self._build_generic_workflow_patch_text(
            operation=operation,
            fields=current_fields,
            user_text=user_text,
        )
        if not preview_text:
            return None
        workflow_result = await self.crm_workflow_service.preview(preview_text)
        workflow_data = workflow_result.model_dump(by_alias=True)
        self._save_pending_workflow(conversation_id, workflow_data)
        return (
            workflow_result.reply,
            self._resolve_workflow_next_action(workflow_result),
            workflow_result.state in {"needs_confirmation", "needs_duplicate_decision"},
            workflow_data,
        )

    def _build_generic_workflow_patch_text(
        self,
        *,
        operation: str,
        fields: dict,
        user_text: str,
    ) -> str | None:
        if operation == "create_contact":
            parts = ["新增联系人"]
            customer_name = str(fields.get("customerName") or fields.get("customer_name") or "").strip()
            contact_name = str(fields.get("name") or fields.get("contactName") or "").strip()
            phone = str(fields.get("phone") or fields.get("cellphoneNo") or "").strip()
            if customer_name:
                parts.append(f"客户名称{customer_name}")
            if contact_name:
                parts.append(f"联系人{contact_name}")
            if phone:
                parts.append(f"手机号{phone}")
            parts.append(user_text)
            return "，".join(parts)
        if operation == "create_customer":
            parts = ["新增客户"]
            customer_name = str(fields.get("customerName") or fields.get("name") or "").strip()
            if customer_name:
                parts.append(f"客户名称{customer_name}")
            parts.append(user_text)
            return "，".join(parts)
        if operation == "create_followup":
            parts = ["新增跟进记录"]
            customer_name = str(fields.get("customerName") or fields.get("relationName") or "").strip()
            followup_content = str(fields.get("followupContent") or "").strip()
            if customer_name:
                parts.append(f"客户名称{customer_name}")
            if followup_content:
                parts.append(f"跟进内容{followup_content}")
            parts.append(user_text)
            return "，".join(parts)
        return None

    def _try_patch_pending_lead_transition(
        self,
        user_text: str,
        conversation_id: str,
        pending: dict,
    ) -> tuple[str, str, bool, dict | None] | None:
        """Patch a pending lead conversion draft with required contact fields."""
        current_fields = pending.get("fields")
        if not isinstance(current_fields, dict):
            return None
        fields = dict(current_fields)
        patch_fields = self._extract_lead_transition_patch_fields(user_text)
        if not patch_fields:
            return None
        fields.update(patch_fields)
        if patch_fields.get("phone"):
            fields["mobilePhone"] = patch_fields["phone"]
        if patch_fields.get("contactsName"):
            fields["contactName"] = patch_fields["contactsName"]
        fields["conversionTarget"] = "customer_contact"

        missing_fields = self._build_lead_transition_missing_fields(fields)
        workflow_state = "need_more_info" if missing_fields else "needs_confirmation"
        workflow_data = {
            "state": workflow_state,
            "operation": "transition_lead",
            "intent": "transition_lead",
            "action": "prepare_lead_transition",
            "reply": self._build_lead_transition_reply(fields, missing_fields),
            "targetId": fields.get("leadId") or "",
            "targetName": fields.get("company") or "",
            "preview": {
                **fields,
                "options": self._lead_transition_options(),
            },
            "missingFields": missing_fields,
            "confirmPayload": {
                "operation": "transition_lead",
                "workflowId": pending.get("workflowId") or generate_prefixed_id("wf"),
                "metadataVersion": pending.get("metadataVersion") or "",
                "metadataRefreshedAt": "",
                "fields": fields,
                "options": self._lead_transition_options(),
            },
        }
        self._save_pending_workflow(conversation_id, workflow_data)
        return (
            workflow_data["reply"],
            "need_more_info" if missing_fields else "workflow_preview",
            not missing_fields,
            workflow_data,
        )

    def _save_pending_workflow(self, conversation_id: str | None, workflow_data: dict) -> None:
        """保存前端后续可继续补充的 workflow 草稿。"""
        if not conversation_id or not self.conversation_state:
            return
        confirm_payload = workflow_data.get("confirmPayload")
        if not isinstance(confirm_payload, dict):
            return
        operation = confirm_payload.get("operation")
        if operation not in {
            "create_lead",
            "create_customer",
            "create_contact",
            "create_followup",
            "transition_lead",
            "claim_lead",
            "assign_lead",
        }:
            return
        state = workflow_data.get("state")
        if state not in {"need_more_info", "needs_confirmation", "needs_target_selection"}:
            self.conversation_state.clear_pending_workflow(conversation_id)
            return
        self.conversation_state.set_pending_workflow(
            conversation_id,
            {
                "operation": operation,
                "state": state,
                "workflowId": confirm_payload.get("workflowId"),
                "metadataVersion": confirm_payload.get("metadataVersion"),
                "fields": confirm_payload.get("fields") or {},
                "options": confirm_payload.get("options") or {},
                "targetName": workflow_data.get("targetName"),
                "candidates": workflow_data.get("candidates") or [],
            },
        )

    def _try_build_lead_assignment_preview_from_context(
        self,
        user_text: str,
        conversation_id: str | None,
    ) -> tuple[str, str, bool, dict | None] | None:
        """Build a claim/assign confirmation card from the latest lead list context."""
        action = self._resolve_lead_assignment_action(user_text)
        if not action:
            return None
        if not conversation_id or not self.conversation_state:
            return self._build_missing_lead_assignment_target_reply(action)
        context = self.conversation_state.get_last_query_context(conversation_id)
        if not context or context.get("type") != "lead_pool":
            return self._build_missing_lead_assignment_target_reply(action)
        lead_item = self._select_lead_item_for_transition(user_text, context)
        if not lead_item:
            return (
                "上一轮查询里有多条线索。你可以说“领取第一条线索”，或直接说公司名称。",
                "select_target",
                False,
                {
                    "state": "needs_target_selection",
                    "operation": action,
                    "candidates": context.get("items") or [],
                },
            )

        state_code = self._lead_state_code_from_context_item(lead_item)
        state_name = str(lead_item.get("stateName") or "").strip()
        if self._lead_assignment_state_blocked(state_code, state_name):
            company = self._lead_display_name(lead_item)
            return (
                f"{company} 当前状态是“{state_name or state_code or '未知'}”，只有“待分配”的线索才能领取或分配。"
                "如果它还在草稿/已提交，需要等系统审核；如果已经跟进中，就不需要再领取，可以继续做转客户、联系人。",
                "workflow_blocked",
                False,
                {
                    "state": "blocked",
                    "operation": action,
                    "reason": "lead_state_not_pending_allocation",
                    "targetId": lead_item.get("leadId") or "",
                    "targetName": company,
                    "currentStateCode": state_code,
                    "currentStateName": state_name,
                    "requiredStateCode": "2",
                    "requiredStateName": "待分配",
                },
            )

        if action == "assign_lead":
            result = self._build_lead_assign_need_owner_reply(lead_item)
        else:
            result = self._build_lead_claim_preview(lead_item)
        workflow_data = result[3]
        if isinstance(workflow_data, dict):
            self._save_pending_workflow(conversation_id, workflow_data)
        return result

    def _resolve_lead_assignment_action(self, user_text: str) -> str | None:
        normalized_text = re.sub(r"[\s，。；;、]+", "", user_text)
        if "线索" not in normalized_text:
            return None
        if any(word in normalized_text for word in ["领取", "领一下", "领走"]):
            return "claim_lead"
        if any(word in normalized_text for word in ["分配", "派给", "指派", "转给"]):
            return "assign_lead"
        return None

    def _lead_state_code_from_context_item(self, lead_item: dict) -> str:
        state_code = str(
            lead_item.get("stateCode")
            or lead_item.get("state_code")
            or lead_item.get("state")
            or ""
        ).strip()
        if state_code:
            return state_code
        state_name = str(lead_item.get("stateName") or "").strip()
        state_name_to_code = {
            "草稿": "0",
            "已提交": "1",
            "待分配": "2",
            "跟进中": "3",
            "废弃": "4",
            "转换": "5",
            "已转换": "5",
        }
        return state_name_to_code.get(state_name, "")

    def _lead_assignment_state_blocked(self, state_code: str, state_name: str) -> bool:
        if state_code:
            return state_code != "2"
        if state_name:
            return state_name != "待分配"
        return False

    def _build_missing_lead_assignment_target_reply(
        self,
        action: str,
    ) -> tuple[str, str, bool, dict | None]:
        verb = "领取" if action == "claim_lead" else "分配"
        return (
            f"请先查询或选择一条线索，再让我帮你{verb}。",
            "need_more_info",
            False,
            {
                "state": "need_more_info",
                "operation": action,
                "missingFields": [
                    {
                        "field": "leadIds",
                        "label": "线索",
                        "question": f"请先查询或选择要{verb}的线索。",
                    }
                ],
            },
        )

    def _build_lead_claim_preview(self, lead_item: dict) -> tuple[str, str, bool, dict | None]:
        lead_id = str(lead_item.get("leadId") or lead_item.get("id") or "").strip()
        company = self._lead_display_name(lead_item)
        workflow_id = generate_prefixed_id("wf")
        workflow_data = {
            "state": "needs_confirmation",
            "operation": "claim_lead",
            "intent": "claim_lead",
            "action": "prepare_lead_claim",
            "reply": f"{company} 当前是待分配线索，可以领取。请确认后我再提交到 CRM。",
            "targetId": lead_id,
            "targetName": company,
            "preview": {
                "leadIds": [lead_id],
                "company": company,
                "stateName": lead_item.get("stateName") or "待分配",
                "ownerName": lead_item.get("ownerName") or "",
            },
            "missingFields": [],
            "confirmPayload": {
                "operation": "claim_lead",
                "workflowId": workflow_id,
                "leadIds": [lead_id],
                "fields": {"leadIds": [lead_id]},
            },
        }
        return (workflow_data["reply"], "workflow_preview", True, workflow_data)

    def _build_lead_assign_need_owner_reply(
        self,
        lead_item: dict,
    ) -> tuple[str, str, bool, dict | None]:
        lead_id = str(lead_item.get("leadId") or lead_item.get("id") or "").strip()
        company = self._lead_display_name(lead_item)
        workflow_data = {
            "state": "need_more_info",
            "operation": "assign_lead",
            "intent": "assign_lead",
            "action": "prepare_lead_assign",
            "reply": f"{company} 当前是待分配线索，可以分配。分配前需要从该公海/分组的候选人里选择所有人。",
            "targetId": lead_id,
            "targetName": company,
            "preview": {
                "leadIds": [lead_id],
                "company": company,
                "theirPool": lead_item.get("theirPool") or lead_item.get("theirPoolId") or "",
            },
            "missingFields": [
                {
                    "field": "userId",
                    "label": "所有人",
                    "question": "请选择要分配给哪个所有人。",
                }
            ],
            "confirmPayload": {
                "operation": "assign_lead",
                "workflowId": generate_prefixed_id("wf"),
                "leadIds": [lead_id],
                "fields": {"leadIds": [lead_id]},
            },
        }
        return (workflow_data["reply"], "need_more_info", False, workflow_data)

    def _lead_display_name(self, lead_item: dict) -> str:
        return str(
            lead_item.get("company")
            or lead_item.get("leadName")
            or lead_item.get("contactName")
            or lead_item.get("contactsName")
            or "这条线索"
        ).strip()

    def _try_build_lead_transition_preview_from_context(
        self,
        user_text: str,
        conversation_id: str | None,
    ) -> tuple[str, str, bool, dict | None] | None:
        """基于上一轮线索列表生成线索转化确认卡，避免被“第一条详情”逻辑抢走。"""
        if not self._has_lead_transition_phrase(user_text):
            return None
        if not conversation_id or not self.conversation_state:
            return self._build_missing_lead_transition_target_reply()
        context = self.conversation_state.get_last_query_context(conversation_id)
        if not context or context.get("type") != "lead_pool":
            return self._build_missing_lead_transition_target_reply()
        lead_item = self._select_lead_item_for_transition(user_text, context)
        if not lead_item:
            return (
                "上一轮查询里有多条线索。你可以说“第一条线索转成客户”，或直接说公司名称。",
                "select_target",
                False,
                {
                    "state": "needs_target_selection",
                    "operation": "transition_lead",
                    "candidates": context.get("items") or [],
                },
            )
        state_name = str(lead_item.get("stateName") or "").strip()
        if state_name and state_name != "跟进中":
            company = lead_item.get("company") or lead_item.get("leadName") or "这条线索"
            return (
                f"{company} 当前状态是“{state_name}”，只有“跟进中”状态的线索才能转化。"
                "请先在原 CRM 完成分配、领取或审批流转，让线索进入跟进中后再执行转化。",
                "workflow_blocked",
                False,
                {
                    "state": "blocked",
                    "operation": "transition_lead",
                    "reason": "lead_state_not_following",
                    "targetId": lead_item.get("leadId") or "",
                    "targetName": company,
                    "currentStateName": state_name,
                    "requiredStateName": "跟进中",
                },
            )

        conversion_target = "customer_contact"
        fields = {
            "leadId": lead_item.get("leadId") or "",
            "leadName": lead_item.get("company") or lead_item.get("contactName") or "",
            "company": lead_item.get("company") or "",
            "contactsName": lead_item.get("contactName") or lead_item.get("contactsName") or "",
            "contactName": lead_item.get("contactName") or "",
            "phone": lead_item.get("mobilePhone") or lead_item.get("phone") or "",
            "mobilePhone": lead_item.get("mobilePhone") or lead_item.get("phone") or "",
            "conversionTarget": conversion_target,
            "contactsType": lead_item.get("contactsType") or "",
            "sourceName": lead_item.get("sourceName") or "",
            "levelName": lead_item.get("levelName") or "",
            "ownerName": lead_item.get("ownerName") or "",
            "stateName": state_name,
        }
        missing_fields = self._build_lead_transition_missing_fields(fields)
        workflow_state = "need_more_info" if missing_fields else "needs_confirmation"
        workflow_id = generate_prefixed_id("wf")
        workflow_data = {
            "state": workflow_state,
            "operation": "transition_lead",
            "intent": "transition_lead",
            "action": "prepare_lead_transition",
            "reply": self._build_lead_transition_reply(fields, missing_fields),
            "targetId": fields["leadId"],
            "targetName": fields["company"],
            "preview": {
                **fields,
                "options": self._lead_transition_options(),
            },
            "missingFields": missing_fields,
            "confirmPayload": {
                "operation": "transition_lead",
                "workflowId": workflow_id,
                "metadataVersion": "",
                "metadataRefreshedAt": "",
                "fields": fields,
                "options": self._lead_transition_options(),
            },
        }
        self._save_pending_workflow(conversation_id, workflow_data)
        return (
            workflow_data["reply"],
            "need_more_info" if missing_fields else "workflow_preview",
            not missing_fields,
            workflow_data,
        )

    def _build_missing_lead_transition_target_reply(
        self,
    ) -> tuple[str, str, bool, dict | None]:
        return (
            "请先查询或选择一条线索，再让我帮你转成客户、联系人或业务机会。",
            "need_more_info",
            False,
            {
                "state": "need_more_info",
                "operation": "transition_lead",
                "missingFields": [
                    {
                        "field": "leadId",
                        "label": "线索",
                        "question": "请先查询或选择要转化的线索。",
                    }
                ],
            },
        )

    def _has_lead_transition_phrase(self, user_text: str) -> bool:
        """判断一句话是否表达了“转化为客户/联系人/商机”的动作目标。"""
        normalized_text = re.sub(r"[\s，,。、；;]+", "", user_text)
        transition_words = [
            "转成",
            "转为",
            "转化",
            "转换",
            "转客户",
            "转联系人",
            "转业务机会",
            "转商机",
        ]
        target_words = ["客户", "联系人", "业务机会", "商机"]
        return any(word in normalized_text for word in transition_words) and any(
            word in normalized_text for word in target_words
        )

    def _select_lead_item_for_transition(self, user_text: str, context: dict) -> dict | None:
        """从上一轮线索上下文里选出要转化的线索。"""
        current_item = context.get("currentItem")
        items = context.get("items")
        if isinstance(items, list):
            selected_item = self.context_workflow._select_lead_context_item(user_text, items)
            if selected_item:
                return selected_item
            if len(items) == 1 and isinstance(items[0], dict):
                return items[0]
        return current_item if isinstance(current_item, dict) else None

    def _infer_lead_conversion_target(self, user_text: str) -> str:
        """根据用户说法推断线索转化目标。"""
        wants_customer = "客户" in user_text
        wants_contact = "联系人" in user_text
        wants_chance = "业务机会" in user_text or "商机" in user_text
        if wants_customer and wants_contact and wants_chance:
            return "customer_contact_business_chance"
        if wants_customer and wants_contact:
            return "customer_contact"
        if wants_customer and wants_chance:
            return "customer_business_chance"
        if wants_contact and wants_chance:
            return "contact_business_chance"
        if wants_chance:
            return "business_chance"
        if wants_contact:
            return "contact"
        return "customer"

    def _lead_transition_options(self) -> dict:
        """Return the only supported conversion target for the audited flow."""
        return {
            "conversionTarget": [
                {"value": "customer_contact", "label": "客户 + 联系人"},
            ]
        }

    def _build_lead_transition_missing_fields(self, fields: dict) -> list[dict[str, str]]:
        """Find missing fields before a lead can become customer/contact."""
        required = [
            ("company", "客户名称", "请补充要生成或关联的客户名称。"),
            ("contactsName", "联系人姓名", "请补充联系人姓名。"),
            ("phone", "手机号", "请补充联系人手机号。"),
            ("contactsType", "联系人类型", "请补充联系人类型。"),
        ]
        return [
            {"field": key, "label": label, "question": question}
            for key, label, question in required
            if not str(fields.get(key) or "").strip()
        ]

    def _build_lead_transition_reply(
        self,
        fields: dict,
        missing_fields: list[dict[str, str]],
    ) -> str:
        """Build a user-facing reply for the customer/contact conversion draft."""
        company = fields.get("company") or "这条线索"
        if not missing_fields:
            return f"我已整理出 {company} 的客户+联系人转化草稿，请确认后提交到 CRM。"
        labels = "、".join(item["label"] for item in missing_fields)
        return f"{company} 可以转为客户+联系人，但还缺少：{labels}。请先补充这些信息。"

    def _extract_lead_transition_patch_fields(self, user_text: str) -> dict[str, str]:
        """Extract simple field corrections for a pending lead conversion."""
        fields: dict[str, str] = {}
        phone_match = re.search(r"1[3-9]\d{9}", user_text)
        if phone_match:
            fields["phone"] = phone_match.group(0)
        contact_type = self._extract_text_after_markers(
            user_text,
            ["联系人类型是", "联系人类型为", "类型是", "类型为"],
        )
        if contact_type:
            fields["contactsType"] = contact_type
        contact_name = self._extract_text_after_markers(
            user_text,
            ["联系人是", "联系人为", "联系人姓名是", "联系人姓名为"],
        )
        if contact_name:
            fields["contactsName"] = contact_name
        return fields

    def _extract_text_after_markers(self, user_text: str, markers: list[str]) -> str:
        """Extract a short value after Chinese markers, stopping at punctuation."""
        for marker in markers:
            if marker not in user_text:
                continue
            tail = user_text.split(marker, 1)[1]
            value = re.split(r"[，,。；;\s]", tail.strip(), maxsplit=1)[0].strip()
            if value:
                return value
        return ""

    def _looks_like_crm_query(self, user_text: str) -> bool:
        """用轻量规则判断是否应该进入查询工具，避免新增和修改语句误入查询。"""
        if self._looks_like_followup_create(user_text):
            return False
        query_verbs = ["查", "查询", "查看", "看看", "找", "搜索"]
        if "线索" in user_text and any(word in user_text for word in query_verbs):
            return True
        write_keywords = ["新增", "新建", "录入", "修改", "更新", "改成", "保存", "创建"]
        if any(keyword in user_text for keyword in write_keywords):
            return False
        query_keywords = [
            "查",
            "查询",
            "看看",
            "查看",
            "最近跟进",
            "跟进记录",
            "沟通记录",
            "联系人",
            "联系方式",
            "客户信息",
            "客户资料",
            "负责人",
            "客户等级",
            "线索池",
            "线索列表",
            "线索",
            "最新线索",
        ]
        return any(keyword in user_text for keyword in query_keywords)

    def _looks_like_crm_workflow(self, user_text: str) -> bool:
        """判断是否是需要预览/确认的 CRM 写入或修改类操作。"""
        # 这里不是直接判定业务动作，只是决定是否进入 CRM workflow 意图抽取。
        # 真实动作仍由大模型在 workflow 中输出，避免把“拜访”一律硬编码成新增线索。
        if self._looks_like_followup_create(user_text):
            return True
        workflow_keywords = [
            "新增",
            "新建",
            "录入",
            "添加",
            "创建",
            "修改",
            "更新",
            "改成",
            "保存",
            "记个跟进",
            "记录跟进",
            "补一个联系人",
            "拜访",
            "沟通客户",
            "沟通了客户",
            "认识的",
            "展销会",
            "展会",
            "博览会",
            "有意向",
            "意向购买",
            "购买",
            "采购",
            "询价",
            "报价",
        ]
        return any(keyword in user_text for keyword in workflow_keywords)

    def _looks_like_contact_create(self, user_text: str) -> bool:
        """识别新增联系人写入意图。"""
        create_keywords = ["新增", "新建", "添加", "创建", "录入", "补一个", "加一个"]
        return "联系人" in user_text and any(keyword in user_text for keyword in create_keywords)

    def _looks_like_followup_create(self, user_text: str) -> bool:
        """识别“新增/记录跟进”类写入意图，避免被“跟进记录”查询关键词误截获。"""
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
        return "跟进" in user_text and any(
            word in user_text for word in ["记", "新增", "新建", "添加", "保存", "写", "补"]
        )

    def _try_cancel_pending_workflow(
        self,
        user_text: str,
        conversation_id: str | None,
    ) -> tuple[str, str, bool, dict | None] | None:
        """识别“取消/重来”类表达，并清空当前未完成 workflow。"""
        if not conversation_id or not self.conversation_state:
            return None
        pending = self.conversation_state.get_pending_workflow(conversation_id)
        if not pending:
            return None
        cancel_keywords = ["取消", "算了", "不要了", "重新来", "重来", "作废", "放弃这条"]
        if not any(keyword in user_text for keyword in cancel_keywords):
            return None
        self.conversation_state.clear_pending_workflow(conversation_id)
        operation = str(pending.get("operation") or "")
        logger.info(
            "用户取消未完成 workflow conversation_id=%s operation=%s text=%s",
            conversation_id,
            operation,
            user_text,
        )
        return (
            "已取消当前未完成的操作。你可以重新说一条新的录入、修改或查询需求。",
            "workflow_cancelled",
            False,
            {"state": "cancelled", "operation": operation},
        )

    def _try_block_new_task_when_pending(
        self,
        user_text: str,
        conversation_id: str | None,
    ) -> None:
        """当前有草稿且用户发来新任务时，自动丢弃旧草稿并继续处理新任务。"""
        if not conversation_id or not self.conversation_state:
            return
        pending = self.conversation_state.get_pending_workflow(conversation_id)
        if not pending:
            return
        if (
            pending.get("operation") == "transition_lead"
            and self._has_lead_transition_phrase(user_text)
        ):
            return
        if not self._looks_like_new_task_while_pending(user_text):
            return
        operation = str(pending.get("operation") or "")
        logger.info(
            "检测到新任务，自动放弃未完成 workflow conversation_id=%s operation=%s text=%s",
            conversation_id,
            operation,
            user_text,
        )
        self.conversation_state.clear_pending_workflow(conversation_id)

    def _looks_like_new_task_while_pending(self, user_text: str) -> bool:
        """判断 pending workflow 场景下当前输入是否更像新任务。"""
        patch_keywords = [
            "不是",
            "上一句",
            "改成",
            "改为",
            "修改为",
            "补充",
            "加上",
            "填",
            "来源",
            "渠道",
            "等级",
            "业务",
            "公海",
            "部门",
            "姓名",
            "电话",
            "手机",
            "联系人",
            "公司",
            "备注",
        ]
        if any(keyword in user_text for keyword in patch_keywords):
            return False
        return self._looks_like_crm_query(user_text) or self._looks_like_crm_workflow(user_text)

    def _resolve_workflow_next_action(self, workflow_result: CrmWorkflowPreviewResponse) -> str:
        """把写入 workflow 状态转换成前端动作。"""
        if workflow_result.state in {"needs_confirmation", "needs_duplicate_decision"}:
            return "workflow_preview"
        if workflow_result.state == "needs_target_selection":
            return "select_target"
        if workflow_result.state == "need_more_info":
            return "need_more_info"
        return "none"

    def _resolve_next_action(self, query_result: CrmQueryResponse) -> str:
        """把查询 workflow 状态转换成前端可识别的下一步动作。"""
        if query_result.state == "needs_target_selection":
            return "select_target"
        if query_result.state == "need_more_info":
            return "need_more_info"
        if query_result.state == "completed":
            return "query_result"
        return "none"

    def _format_crm_query_reply(self, query_result: CrmQueryResponse) -> str:
        """把结构化查询结果转换成聊天气泡里的自然语言文本。"""
        if query_result.state == "completed":
            if query_result.intent == "query_leads_pool":
                return self._format_leads_pool_query_reply(query_result)
            if query_result.intent == "query_followups":
                return self._format_followup_query_reply(query_result)
            if query_result.intent == "query_contacts":
                return self._format_contact_query_reply(query_result)
            if query_result.intent == "query_customer":
                return self._format_customer_query_reply(query_result)
        if query_result.state == "needs_target_selection":
            lines = [query_result.reply]
            for index, candidate in enumerate(query_result.candidates, start=1):
                owner = f"，负责人：{candidate.owner_name}" if candidate.owner_name else ""
                latest = (
                    f"，最近跟进：{candidate.latest_followup_time}"
                    if candidate.latest_followup_time
                    else ""
                )
                lines.append(f"{index}. {candidate.name}{owner}{latest}")
            return "\n".join(lines)
        return query_result.reply

    def _format_leads_pool_query_reply(self, query_result: CrmQueryResponse) -> str:
        """格式化线索池列表查询结果。"""
        items = query_result.result.get("items", [])
        if not items:
            return f"{query_result.reply}\n\n暂未查询到线索。"
        total = query_result.result.get("total")
        summary = query_result.reply
        if total not in (None, ""):
            summary = f"{summary} 当前接口返回总数：{total}。"
        lines = [summary, ""]
        for index, item in enumerate(items, start=1):
            company = item.get("company") or "未填写公司"
            contact_name = item.get("contactName") or "未填写联系人"
            source_name = item.get("sourceName") or "未填写来源"
            level_name = item.get("levelName") or "未填写等级"
            owner_name = item.get("ownerName") or "未分配负责人"
            created_at = item.get("createdAt") or "未记录时间"
            lead_id = item.get("leadId") or ""
            lines.append(
                f"{index}. {company}，联系人：{contact_name}，来源：{source_name}，"
                f"等级：{level_name}，负责人：{owner_name}，时间：{created_at}"
            )
            if lead_id:
                lines.append(f"   线索ID：{lead_id}")
        return "\n".join(lines)

    def _format_followup_query_reply(self, query_result: CrmQueryResponse) -> str:
        """格式化最近跟进查询结果。"""
        items = query_result.result.get("items", [])
        if not items:
            return f"{query_result.reply}\n\n暂未查询到跟进记录。"
        lines = [query_result.reply, ""]
        for index, item in enumerate(items, start=1):
            followup_time = item.get("followupTime") or "未记录时间"
            content = item.get("content") or "未记录内容"
            lines.append(f"{index}. {followup_time}：{content}")
        return "\n".join(lines)

    def _format_contact_query_reply(self, query_result: CrmQueryResponse) -> str:
        """格式化联系人查询结果。"""
        items = query_result.result.get("items", [])
        if not items:
            return f"{query_result.reply}\n\n暂未查询到联系人。"
        lines = [query_result.reply, ""]
        for index, item in enumerate(items, start=1):
            name = item.get("contactName") or "未命名联系人"
            phone = item.get("phone") or item.get("tel") or "无电话"
            position = item.get("position") or item.get("title") or ""
            suffix = f"，{position}" if position else ""
            lines.append(f"{index}. {name}{suffix}，电话：{phone}")
        return "\n".join(lines)

    def _format_customer_query_reply(self, query_result: CrmQueryResponse) -> str:
        """格式化客户资料查询结果。"""
        items = query_result.result.get("items", [])
        if isinstance(items, list) and len(items) > 1:
            lines = [query_result.reply, ""]
            for index, item in enumerate(items, start=1):
                customer_name = item.get("customerName") or item.get("name") or "未命名客户"
                owner_name = item.get("ownerName") or "未记录负责人"
                level = item.get("customerLevel") or "未记录级别"
                industry = item.get("industry") or "未记录行业"
                lines.append(
                    f"{index}. {customer_name}，负责人：{owner_name}，级别：{level}，行业：{industry}"
                )
            return "\n".join(lines)
        profile = query_result.result
        lines = [query_result.reply, ""]
        field_labels = [
            ("customerName", "客户名称"),
            ("ownerName", "负责人"),
            ("customerLevel", "客户等级"),
            ("phone", "手机"),
            ("tel", "电话"),
            ("email", "邮箱"),
            ("latestFollowupTime", "最近跟进时间"),
            ("contactCount", "联系人数量"),
            ("followupCount", "跟进数量"),
        ]
        for key, label in field_labels:
            value = profile.get(key)
            if value not in (None, ""):
                lines.append(f"{label}：{value}")
        return "\n".join(lines)

    async def _create_llm_reply(self, user_text: str) -> str:
        """调用大模型生成普通聊天回复。

        CRM 查询已经在进入这里之前由查询工具处理；写库操作仍必须走预览和确认流程。
        """
        request = LLMCompletionRequest(
            messages=[
                LLMMessage(
                    role="system",
                    content=(
                        "你是 IntelliSales CRM 小程序里的销售 AI 助手。"
                        "系统已经接入后端工具：客户资料查询、联系人查询、最近跟进查询。"
                        "这些查询由后端 workflow 执行固定数据库查询，你不要编造客户数据。"
                        "新增、修改、删除等写库操作必须先结构化预览并等待用户确认。"
                        "不要声称正在调用工具、稍后推送、查询完成后再展示；"
                        "如果没有命中工具，就明确说明当前没有执行查询，让用户换一种说法。"
                        "如果当前消息不是 CRM 查询或写库操作，请用简洁中文正常回答。"
                    ),
                ),
                LLMMessage(role="user", content=user_text),
            ],
            temperature=0.2,
        )
        response = await self.llm_client.complete(request)
        return response.content.strip() or "大模型没有返回内容，请稍后重试。"

    def _build_empty_voice_reply(self) -> str:
        """语音为空时不调用大模型，直接给出可操作的排查提示。"""
        return "语音识别结果为空：腾讯云没有检测到有效人声，请检查麦克风权限或使用真机录音测试。"
