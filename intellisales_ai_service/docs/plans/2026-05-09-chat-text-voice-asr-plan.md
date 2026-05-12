# Chat Text And Voice ASR Interface Plan

## Goal

Build the first end-to-end chat interface without LLM reasoning:

- Text input returns the submitted text.
- Voice input uploads an audio file, runs Tencent Cloud ASR, and returns the recognized text.
- The API response shape is already compatible with the later LLM intent/function-calling layer.

## Current Scope

This phase does not insert, update, or query CRM business tables. It only validates the transport and ASR chain.

## Backend Interfaces

### 1. Text Message Echo

`POST /api/v1/assistant/messages/text`

Request:

```json
{
  "text": "新增华峰矿业张总，采购负责人，电话 13800138000",
  "clientMessageId": "miniapp-xxxx",
  "scene": "crm_assistant"
}
```

Response:

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "messageId": "msg_xxx",
    "inputType": "text",
    "transcript": "新增华峰矿业张总，采购负责人，电话 13800138000",
    "reply": "已收到文字：新增华峰矿业张总，采购负责人，电话 13800138000",
    "nextAction": "none",
    "needConfirm": false
  }
}
```

### 2. Voice Upload

`POST /api/v1/assistant/voice/upload`

Request: `multipart/form-data`

- `file`: audio file from mini program.
- `clientMessageId`: front-end generated id.
- `durationMs`: optional.
- `format`: optional, for example `mp3`, `wav`, `m4a`.

Response:

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "voiceId": "voice_xxx",
    "fileUrl": "local://uploads/voice_xxx.m4a",
    "format": "m4a",
    "durationMs": 3200
  }
}
```

### 3. Voice Recognition

`POST /api/v1/assistant/messages/voice`

Request:

```json
{
  "voiceId": "voice_xxx",
  "fileUrl": "local://uploads/voice_xxx.m4a",
  "clientMessageId": "miniapp-xxxx",
  "scene": "crm_assistant"
}
```

Response:

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "messageId": "msg_xxx",
    "inputType": "voice",
    "voiceId": "voice_xxx",
    "transcript": "新增华峰矿业张总，采购负责人，电话 13800138000",
    "reply": "语音识别结果：新增华峰矿业张总，采购负责人，电话 13800138000",
    "nextAction": "none",
    "needConfirm": false
  }
}
```

## Backend Files

- Modify `app/core/config.py`
  - Add `TencentAsrSettings`.
  - Read Tencent config from `.env`.

- Modify `.env.example`
  - Add Tencent ASR placeholders.

- Create `app/ai/asr/tencent_asr_client.py`
  - Encapsulate Tencent ASR request logic.
  - Keep a single public method: `transcribe_file(file_path: str, audio_format: str) -> str`.

- Create `app/ai/asr/factory.py`
  - Return the configured ASR client.
  - Default provider: `tencent`.
  - Future providers can include Aliyun, OpenAI-compatible ASR, or local model.

- Create `app/schemas/assistant.py`
  - Define text, voice upload, and voice recognition schemas.

- Create `app/services/assistant_service.py`
  - Save uploaded voice files.
  - Call ASR client.
  - Build echo-style responses.

- Create `app/api/v1/assistant.py`
  - Expose three routes.

- Modify `app/api/v1/router.py`
  - Register the assistant router at `/assistant`.

## Environment Variables

```env
ASR_PROVIDER=tencent
TENCENTCLOUD_SECRET_ID=
TENCENTCLOUD_SECRET_KEY=
TENCENTCLOUD_REGION=ap-guangzhou
TENCENT_ASR_APP_ID=
TENCENT_ASR_ENGINE_MODEL_TYPE=16k_zh
TENCENT_ASR_VOICE_FORMAT=m4a
VOICE_UPLOAD_DIR=storage/voices
VOICE_PUBLIC_BASE_URL=
MOCK_ASR_TRANSCRIPT=新增华峰矿业张总，采购负责人，电话 13800138000
```

For front-end debugging without Tencent credentials, set:

```env
ASR_PROVIDER=mock
```

## ASR Strategy

Phase 1 uses a short-audio path suitable for mini program voice messages. The app records short utterances, uploads the file to the Python backend, then the backend calls Tencent ASR and returns the transcript.

If later we support long recordings, meetings, or call recordings, add an async job path:

- `POST /assistant/voice/upload`
- `POST /assistant/voice/asr-jobs`
- `GET /assistant/voice/asr-jobs/{jobId}`

## Frontend Changes

- Modify `src/utils/request.js`
  - Add `sendTextMessage(text)`.
  - Add `uploadVoiceFile(filePath)`.
  - Add `sendVoiceMessage(payload)`.

- Modify `src/pages/assistant/index.vue`
  - Text send calls `sendTextMessage`.
  - Voice finish calls upload first, then recognition.
  - Display backend `reply` and `transcript`.
  - Keep current local mock as fallback only when backend is unavailable.

## Testing Plan

- Backend unit tests:
  - Text endpoint returns the same text.
  - Voice upload rejects unsupported file suffix.
  - Voice recognition uses a fake ASR client and returns transcript.

- Backend integration smoke test:
  - Start FastAPI.
  - Call text endpoint with sample CRM sentence.
  - Upload a small test audio file if available.

- Frontend smoke test:
  - Text input displays backend echo.
  - Voice flow shows upload loading, then recognition result.
  - Backend failure shows a clear toast and does not break the chat page.

## Implementation Order

1. Add config and `.env.example`.
2. Add assistant schemas and response model.
3. Add local voice storage service.
4. Add ASR client interface and Tencent implementation.
5. Add assistant API routes.
6. Add tests with fake ASR client.
7. Add frontend request functions.
8. Connect assistant page to the new endpoints.
9. Run backend tests and mini program build.

## References

- Tencent Cloud ASR product documentation: https://cloud.tencent.cn/product/asr
- Tencent Cloud ASR API overview: https://cloud.tencent.cn/document/product/1093/35637
- Tencent Cloud recording recognition request API: https://cloud.tencent.com/document/api/1093/37823
- Tencent Cloud recording recognition result query API: https://cloud.tencent.com.cn/document/product/1093/37822
