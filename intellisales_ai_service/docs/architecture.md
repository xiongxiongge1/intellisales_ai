# IntelliSales AI Service Architecture

## Positioning

`intellisales_ai_service` is an independent Python service between the mini program
and the existing Java CRM database.

The first milestone only implements AI entry flow contracts that do not write existing
CRM business tables. CRM writes must happen later through explicit service functions
after user confirmation.

## Layers

```text
Mini Program
  -> app/api/v1
  -> app/schemas
  -> app/services
  -> app/repositories
  -> MySQL
```

AI calls are isolated under `app/ai`:

```text
app/ai/base.py
app/ai/factory.py
app/ai/providers/openai_compatible.py
```

The service layer depends on abstract clients instead of provider SDK details. Qwen,
OneAPI, NewAPI, SiliconFlow, or another OpenAI-compatible relay can be selected through
configuration.

## LLM Provider Configuration

```env
LLM_PROVIDER=qwen
LLM_API_KEY=replace_me
LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_MODEL=qwen-plus
LLM_TIMEOUT_SECONDS=60
```

Supported initial provider values:

- `qwen`
- `openai_compatible`
- `oneapi`
- `newapi`
- `siliconflow`

## Phase 1 API Scope

Implemented:

- `GET /api/v1/health`
- `POST /api/v1/ai-entry/sessions`

Planned before touching CRM business tables:

- `POST /api/v1/ai-entry/sessions/{session_id}/audio`
- `POST /api/v1/ai-entry/sessions/{session_id}/images`
- `POST /api/v1/ai-entry/sessions/{session_id}/parse`
- `GET /api/v1/ai-entry/sessions/{session_id}/draft`
- `PATCH /api/v1/ai-entry/sessions/{session_id}/draft`
- `POST /api/v1/ai-entry/sessions/{session_id}/confirm`

`confirm` will initially validate and return a dry-run result. It should write CRM
tables only after customer, contact, relation, and follow-up services are implemented
and covered by tests.

## CRM Table Write Boundary

Future CRM writes must be routed through these service boundaries:

- `CustomerService` -> `sys_customer`, `crm_customer`
- `ContactService` -> `sys_customer_contacts`
- `RelationService` -> `crm_relation_customer_contacts`, `crm_relation_remark`
- `FollowupService` -> `crm_followup_records`

LLM clients must never generate or execute SQL directly.
