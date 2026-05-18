# Customer Followup Query Context Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让销售在聊天入口能连续查询客户资料和最近跟进记录，并支持“它 / 这个客户 / 第一条 / 再详细点”的上下文追问。

**Architecture:** 继续复用现有 `CrmQueryService` 做只读查询，`AssistantService` 负责保存和读取 `lastQueryContext`。客户资料、跟进记录和联系人列表都进入同一套上下文结构，后续写入 workflow 可以复用当前客户。

**Tech Stack:** FastAPI、Pydantic、SQLAlchemy、Redis 会话状态、pytest、ruff。

---

### Task 1: 客户查询结果写入上下文

**Files:**
- Modify: `D:\siping\CRM\intellisales_ai_service\app\services\assistant_service.py`
- Test: `D:\siping\CRM\intellisales_ai_service\tests\test_assistant_api.py`

- [x] 写失败测试：查询客户资料后，继续说“看它最近两条跟进”应复用上一轮客户。
- [x] 实现：`lastQueryContext` 保存 `customer` 类型，并在上下文追问里转换为 `query_followups`。
- [x] 验证：定向 pytest 通过。

### Task 2: 跟进记录列表写入上下文

**Files:**
- Modify: `D:\siping\CRM\intellisales_ai_service\app\services\assistant_service.py`
- Test: `D:\siping\CRM\intellisales_ai_service\tests\test_assistant_api.py`

- [x] 写失败测试：查询最近跟进后，继续说“第一条详细一点”应展开第一条跟进。
- [x] 实现：保存 `followup_records` 上下文，并支持按序号选择。
- [x] 验证：定向 pytest 通过。

### Task 3: 统一回复格式与回归验证

**Files:**
- Modify: `D:\siping\CRM\intellisales_ai_service\app\services\assistant_service.py`
- Modify: `D:\siping\CRM\项目工作笔记.md`

- [x] 优化客户资料和跟进详情回复，避免普通大模型安慰话术。
- [x] 记录工作笔记。
- [x] 运行 `pytest -q` 和 `ruff check .`。
