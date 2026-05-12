# CRM Workflow Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为后端 CRM 助手补齐通用 workflow 底座：取消当前操作、新任务分流、确认幂等、元数据版本、查询直出、用户信息默认填充和可追踪日志。

**Architecture:** 保持现有 AssistantService 统一聊天入口，先以小步方式增强现有 Redis 会话状态和线索 workflow，避免一次性大重构。新增 Java CRM 当前用户信息客户端方法，并把确认提交服务做成可幂等、可校验的执行层。

**Tech Stack:** FastAPI, Pydantic, Redis, httpx, pytest, Python services/repositories.

---

### Task 1: 会话状态与取消

**Files:**
- Modify: `app/services/assistant_service.py`
- Modify: `app/services/assistant_conversation_state.py`
- Test: `tests/test_assistant_api.py`

- [ ] 新增测试：当前会话有 pending workflow 时，用户输入“取消/算了/重新来”会清空 pending workflow 并返回取消成功。
- [ ] 实现取消关键词检测，优先于 patch pending workflow。
- [ ] 确保取消后同一 conversationId 再输入查询不会继续 patch 老草稿。

### Task 2: 新任务分流

**Files:**
- Modify: `app/services/assistant_service.py`
- Test: `tests/test_assistant_api.py`

- [ ] 新增测试：当前有 create_lead 草稿，用户输入查询语句时，不调用 patch_lead_create，而是返回“当前操作未完成，是否放弃并开启新任务”的提示。
- [ ] 实现 pending workflow 下的新意图检测，查询类和明显新写入类都不能直接 patch。
- [ ] 返回 workflow 冲突结构，供前端后续展示确认。

### Task 3: 确认提交幂等

**Files:**
- Modify: `app/schemas/crm_lead_workflow.py`
- Modify: `app/services/crm_lead_workflow_service.py`
- Create or Modify: `app/services/workflow_idempotency_store.py`
- Test: `tests/test_crm_lead_workflow_service.py`

- [ ] 新增测试：同一个 workflowId + idempotencyKey 重复提交只调用一次 Java CRM，并返回第一次结果。
- [ ] 新增测试：缺少幂等键时仍能兼容，但推荐前端传入。
- [ ] 实现 Redis/内存协议式幂等存储，服务层通过依赖注入使用。

### Task 4: 元数据版本

**Files:**
- Modify: `app/services/crm_workflow_service.py`
- Modify: `app/services/crm_lead_workflow_service.py`
- Test: `tests/test_crm_workflow_service.py`
- Test: `tests/test_crm_lead_workflow_service.py`

- [ ] 新增测试：新增线索预览的 confirmPayload 带 metadataVersion/refreshedAt。
- [ ] 新增测试：确认提交时元数据版本缺失或过期时给出明确错误。
- [ ] 实现以 refreshedAt 作为当前阶段版本，提交时重新读取缓存校验。

### Task 5: Java CRM 当前用户信息

**Files:**
- Modify: `app/integrations/java_crm/client.py`
- Create or Modify: `app/services/java_crm_user_service.py`
- Modify: `app/services/crm_workflow_service.py`
- Test: `tests/test_java_crm_user_service.py`

- [ ] 新增客户端方法 `get_personal_info()` 调 `/admin/user/personal/info`。
- [ ] 新增用户信息缓存服务，按 token hash 或固定 token cache key 缓存当前用户信息。
- [ ] 新增线索预览时默认填充 userId/userName/leadsOrg/leadsOrgName。

### Task 6: 日志串联

**Files:**
- Modify: `app/api/middleware` or existing request middleware files
- Modify: `app/services/assistant_service.py`
- Modify: `app/services/crm_lead_workflow_service.py`

- [ ] 在关键日志里补充 requestId/userId/conversationId/workflowId/operation。
- [ ] 不打印 token、密码、完整 Authorization。
- [ ] 保持现有日志格式兼容。

### Verification

- [ ] Run: `.\.venv\Scripts\python.exe -m pytest`
- [ ] Run: `.\.venv\Scripts\python.exe -m ruff check .`
