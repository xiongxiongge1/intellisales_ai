from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.ai.asr.factory import create_asr_client
from app.ai.factory import create_llm_client
from app.core.config import get_settings
from app.core.response import success
from app.db.session import get_db_session
from app.integrations.java_crm.client import JavaCrmClient
from app.integrations.java_crm.metadata_cache import RedisMetadataCache
from app.integrations.java_crm.token_store import RedisTokenStore
from app.repositories.crm_metadata_repository import CrmMetadataRepository
from app.repositories.crm_query_repository import CrmQueryRepository
from app.repositories.crm_resolution_repository import CrmResolutionRepository
from app.schemas.assistant import (
    AssistantMessageResponse,
    AssistantTextMessageCreate,
    AssistantVoiceMessageCreate,
    AssistantWorkflowCancelRequest,
    VoiceUploadResponse,
)
from app.services.assistant_conversation_state import RedisAssistantConversationState
from app.services.assistant_service import AssistantService
from app.services.crm_query_service import CrmQueryService
from app.services.crm_workflow_service import CrmWorkflowDefaults, CrmWorkflowService
from app.services.java_crm_customer_resolution_service import JavaCrmPermissionCustomerResolver
from app.services.java_crm_leads_service import JavaCrmLeadsService
from app.services.java_crm_metadata_cache_service import JavaCrmMetadataCacheService
from app.services.java_crm_user_service import JavaCrmCurrentUserService

router = APIRouter()


def get_assistant_conversation_state() -> RedisAssistantConversationState:
    settings = get_settings()
    return RedisAssistantConversationState(settings.redis)


def get_assistant_service(
    session: Annotated[Session, Depends(get_db_session)],
) -> AssistantService:
    """为当前请求构建助手服务。

    这里使用 FastAPI 依赖注入，测试时可以替换成模拟识别器，
    生产环境则读取 `.env` 中配置的语音识别提供商。
    """
    settings = get_settings()
    llm_client = create_llm_client(settings.llm)
    resolution_repository = CrmResolutionRepository(session)
    metadata_repository = CrmMetadataRepository(session)
    java_crm_client = JavaCrmClient(
        settings=settings.java_crm,
        token_store=RedisTokenStore(settings.redis),
    )
    crm_query_service = CrmQueryService(
        llm_client=llm_client,
        resolution_repository=resolution_repository,
        query_repository=CrmQueryRepository(session),
        lead_pool_service=JavaCrmLeadsService(java_crm_client),
        java_crm_query_service=java_crm_client,
    )
    metadata_cache = RedisMetadataCache(settings.redis)
    crm_workflow_service = CrmWorkflowService(
        llm_client=llm_client,
        resolution_repository=resolution_repository,
        metadata_repository=metadata_repository,
        defaults=CrmWorkflowDefaults(
            customer_type_id=settings.crm_write.default_type_id,
            customer_category_id=settings.crm_write.default_category_id,
        ),
        lead_metadata_service=JavaCrmMetadataCacheService(
            java_crm_client=java_crm_client,
            cache=metadata_cache,
            ttl_seconds=settings.java_crm.metadata_ttl_seconds,
        ),
        current_user_service=JavaCrmCurrentUserService(
            java_crm_client=java_crm_client,
            cache=metadata_cache,
            ttl_seconds=settings.java_crm.token_ttl_seconds,
        ),
        permission_customer_resolver=JavaCrmPermissionCustomerResolver(java_crm_client),
    )
    return AssistantService(
        upload_dir=Path(settings.asr.upload_dir),
        asr_client=create_asr_client(settings.asr),
        llm_client=llm_client,
        default_audio_format=settings.asr.voice_format,
        crm_query_service=crm_query_service,
        crm_workflow_service=crm_workflow_service,
        conversation_state=RedisAssistantConversationState(settings.redis),
    )


@router.post("/messages/text", response_model=dict)
async def create_text_message(
    payload: AssistantTextMessageCreate,
    service: Annotated[AssistantService, Depends(get_assistant_service)],
) -> dict:
    """接收小程序文本输入，调用大模型生成问答回复。"""
    try:
        record = await service.create_text_message(payload)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    data = AssistantMessageResponse.model_validate(record).model_dump(by_alias=True)
    return success(data)


@router.post("/workflow/cancel", response_model=dict)
async def cancel_pending_workflow(
    payload: AssistantWorkflowCancelRequest,
    conversation_state: Annotated[
        RedisAssistantConversationState,
        Depends(get_assistant_conversation_state),
    ],
) -> dict:
    """清理当前会话中尚未提交的 workflow 草稿。"""
    conversation_state.clear_pending_workflow(payload.conversation_id)
    return success(
        {
            "cancelled": True,
            "conversationId": payload.conversation_id,
            "reason": payload.reason or "",
        }
    )


@router.post(
    "/voice/upload",
    response_model=dict,
    status_code=status.HTTP_201_CREATED,
)
async def upload_voice(
    file: Annotated[UploadFile, File(...)],
    service: Annotated[AssistantService, Depends(get_assistant_service)],
    client_message_id: Annotated[str | None, Form(alias="clientMessageId")] = None,
    duration_ms: Annotated[int | None, Form(alias="durationMs")] = None,
    audio_format: Annotated[str | None, Form(alias="format")] = None,
) -> dict:
    """保存小程序上传的语音文件，并返回后续识别使用的引用信息。"""
    try:
        record = await service.save_voice_upload(
            file,
            client_message_id=client_message_id,
            duration_ms=duration_ms,
            audio_format=audio_format,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    data = VoiceUploadResponse.model_validate(record).model_dump(by_alias=True)
    return success(data)


@router.post("/messages/voice", response_model=dict)
async def create_voice_message(
    payload: AssistantVoiceMessageCreate,
    service: Annotated[AssistantService, Depends(get_assistant_service)],
) -> dict:
    """对已上传语音文件执行语音识别，并返回识别文本。"""
    try:
        record = await service.create_voice_message(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    data = AssistantMessageResponse.model_validate(record).model_dump(by_alias=True)
    return success(data)


@router.post("/messages/voice-file", response_model=dict)
async def create_voice_file_message(
    file: Annotated[UploadFile, File(...)],
    service: Annotated[AssistantService, Depends(get_assistant_service)],
    client_message_id: Annotated[str | None, Form(alias="clientMessageId")] = None,
    duration_ms: Annotated[int | None, Form(alias="durationMs")] = None,
    audio_format: Annotated[str | None, Form(alias="format")] = None,
    conversation_id: Annotated[str | None, Form(alias="conversationId")] = None,
) -> dict:
    """一站式处理小程序语音：上传文件、保存文件、执行语音识别并返回文本。"""
    try:
        record = await service.create_voice_file_message(
            file,
            client_message_id=client_message_id,
            duration_ms=duration_ms,
            audio_format=audio_format,
            conversation_id=conversation_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    data = AssistantMessageResponse.model_validate(record).model_dump(by_alias=True)
    return success(data)


@router.post("/messages/voice-transcribe-file", response_model=dict)
async def transcribe_voice_file_message(
    file: Annotated[UploadFile, File(...)],
    service: Annotated[AssistantService, Depends(get_assistant_service)],
    client_message_id: Annotated[str | None, Form(alias="clientMessageId")] = None,
    duration_ms: Annotated[int | None, Form(alias="durationMs")] = None,
    audio_format: Annotated[str | None, Form(alias="format")] = None,
    conversation_id: Annotated[str | None, Form(alias="conversationId")] = None,
) -> dict:
    """上传语音并仅执行 ASR 识别，不调用大模型。

    这个接口用于前端先展示“已识别文字”，随后再把文字发送到聊天接口继续处理。
    """
    _ = conversation_id
    try:
        record = await service.transcribe_voice_file_message(
            file,
            client_message_id=client_message_id,
            duration_ms=duration_ms,
            audio_format=audio_format,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    data = AssistantMessageResponse.model_validate(record).model_dump(by_alias=True)
    return success(data)
