import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from fastapi import UploadFile

from app.ai.asr.base import AsrClient
from app.ai.base import LLMClient, LLMCompletionRequest, LLMMessage
from app.schemas.assistant import AssistantTextMessageCreate, AssistantVoiceMessageCreate
from app.schemas.crm_query import CrmQueryResponse
from app.schemas.crm_workflow import CrmWorkflowPreviewResponse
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
            routed_reply = await self._try_create_structured_reply(transcript)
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

        conflict_reply = self._try_block_new_task_when_pending(user_text, conversation_id)
        if conflict_reply:
            return conflict_reply

        pending_reply = await self._try_patch_pending_workflow(user_text, conversation_id)
        if pending_reply:
            return pending_reply

        if not self.crm_query_service or not self._looks_like_crm_query(user_text):
            query_reply = None
        else:
            query_result = await self.crm_query_service.query(user_text)
            query_reply = (
                self._format_crm_query_reply(query_result),
                self._resolve_next_action(query_result),
                False,
                None,
            )
        if query_reply:
            return query_reply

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

    async def _try_patch_pending_workflow(
        self,
        user_text: str,
        conversation_id: str | None,
    ) -> tuple[str, str, bool, dict | None] | None:
        """如果当前对话有未完成草稿，优先把本句当成补充/修正草稿处理。"""
        if not conversation_id or not self.conversation_state or not self.crm_workflow_service:
            return None
        pending = self.conversation_state.get_pending_workflow(conversation_id)
        if not pending or pending.get("operation") != "create_lead":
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

    def _save_pending_workflow(self, conversation_id: str | None, workflow_data: dict) -> None:
        """保存前端后续可继续补充的 workflow 草稿。"""
        if not conversation_id or not self.conversation_state:
            return
        confirm_payload = workflow_data.get("confirmPayload")
        if not isinstance(confirm_payload, dict):
            return
        operation = confirm_payload.get("operation")
        if operation != "create_lead":
            return
        state = workflow_data.get("state")
        if state not in {"need_more_info", "needs_confirmation"}:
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
            },
        )

    def _looks_like_crm_query(self, user_text: str) -> bool:
        """用轻量规则判断是否应该进入查询工具，避免新增和修改语句误入查询。"""
        write_keywords = ["新增", "新建", "录入", "修改", "更新", "改成", "保存", "创建"]
        if any(keyword in user_text for keyword in write_keywords):
            return False
        query_keywords = [
            "查",
            "查询",
            "看看",
            "最近跟进",
            "跟进记录",
            "沟通记录",
            "联系人",
            "联系方式",
            "客户信息",
            "客户资料",
            "负责人",
            "客户等级",
        ]
        return any(keyword in user_text for keyword in query_keywords)

    def _looks_like_crm_workflow(self, user_text: str) -> bool:
        """判断是否是需要预览/确认的 CRM 写入或修改类操作。"""
        # 这里不是直接判定业务动作，只是决定是否进入 CRM workflow 意图抽取。
        # 真实动作仍由大模型在 workflow 中输出，避免把“拜访”一律硬编码成新增线索。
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
    ) -> tuple[str, str, bool, dict | None] | None:
        """当前有草稿时，识别明显的新任务，避免误当作补充字段。"""
        if not conversation_id or not self.conversation_state:
            return None
        pending = self.conversation_state.get_pending_workflow(conversation_id)
        if not pending:
            return None
        if not self._looks_like_new_task_while_pending(user_text):
            return None
        operation = str(pending.get("operation") or "")
        logger.info(
            "检测到未完成 workflow 与新任务冲突 conversation_id=%s operation=%s text=%s",
            conversation_id,
            operation,
            user_text,
        )
        return (
            "当前还有一条未完成的操作。要放弃当前草稿并开启这个新任务吗？如果要放弃，请回复“取消当前操作”，然后再发送新需求。",
            "workflow_conflict",
            False,
            {
                "state": "needs_workflow_switch_confirmation",
                "pendingOperation": operation,
                "suggestedText": user_text,
            },
        )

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
