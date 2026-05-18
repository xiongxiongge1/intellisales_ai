# Assistant Architecture Refactor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 先拆出助手后端的上下文 workflow 边界，减少 `AssistantService` 职责，为后续新增跟进、联系人、业务机会打基础。

**Architecture:** `AssistantService` 保留文字/语音入口和主调度；新增 `AssistantContextWorkflow` 承接上下文保存、字段问答、上下文查询改写和上下文总结。后续继续拆 `AssistantConversationOrchestrator` 与 `AssistantIntentRouter`。

**Tech Stack:** FastAPI、Pydantic、Redis 会话状态、pytest、ruff。

---

### Task 1: 拆出 Context Workflow

**Files:**
- Create: `D:\siping\CRM\intellisales_ai_service\app\services\assistant_context_workflow.py`
- Modify: `D:\siping\CRM\intellisales_ai_service\app\services\assistant_service.py`

- [x] 新建 `AssistantContextWorkflow`。
- [x] 迁移 `save_last_query_context()`。
- [x] 迁移上下文字段问答。
- [x] 迁移上下文查询改写。
- [x] 迁移上下文总结。
- [x] `AssistantService` 改为调用 `self.context_workflow`。

### Task 2: 清理 AssistantService 中的旧上下文方法

**Files:**
- Modify: `D:\siping\CRM\intellisales_ai_service\app\services\assistant_service.py`

- [x] 删除已迁移的旧上下文方法。
- [x] 删除不再使用的 `json`、`re` 导入。
- [x] 保留普通查询格式化、写入 workflow、语音入口等现有职责。

### Task 3: 架构文档和验证

**Files:**
- Create: `D:\siping\CRM\docs\architecture\assistant-orchestrator-architecture.md`
- Modify: `D:\siping\CRM\项目工作笔记.md`

- [x] 写清当前架构层次。
- [x] 说明为什么“这个客户谁负责”会秒回。
- [x] 记录后续拆分计划。
- [x] 运行 `ruff check .`。
- [x] 运行 `pytest -q`。
