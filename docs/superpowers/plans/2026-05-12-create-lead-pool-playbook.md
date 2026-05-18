# Create Lead Pool Playbook Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把“新增线索池”的接口依赖、必填字段、默认策略、执行步骤和 Java CRM 字段映射整理成 Agent 可读取的 `create_lead_pool.yaml`。

**Architecture:** 新增 `app/agent/playbooks` 保存操作手册，新增轻量 loader 用 Pydantic 校验 playbook 结构。当前只落地 create_lead_pool，后续联系人、跟进、业务机会继续按同一格式扩展。

**Tech Stack:** Python 3.12、Pydantic、PyYAML、pytest、ruff。

---

### Task 1: Playbook Schema 与 Loader

**Files:**
- Create: `D:\siping\CRM\intellisales_ai_service\app\agent\playbook_schema.py`
- Create: `D:\siping\CRM\intellisales_ai_service\app\agent\playbook_loader.py`
- Modify: `D:\siping\CRM\intellisales_ai_service\pyproject.toml`
- Test: `D:\siping\CRM\intellisales_ai_service\tests\test_agent_playbooks.py`

- [x] 写失败测试：加载 `create_lead_pool` playbook 后能读取 operation、工具、依赖和必填字段。
- [x] 加入 `PyYAML` 依赖声明。
- [x] 新增 Pydantic schema。
- [x] 新增 `load_playbook()`。

### Task 2: create_lead_pool.yaml

**Files:**
- Create: `D:\siping\CRM\intellisales_ai_service\app\agent\playbooks\create_lead_pool.yaml`
- Test: `D:\siping\CRM\intellisales_ai_service\tests\test_agent_playbooks.py`

- [x] 写清元数据依赖接口。
- [x] 写清必填字段和条件必填字段。
- [x] 写清默认策略。
- [x] 写清执行步骤。
- [x] 写清 Java CRM 提交接口和字段映射。

### Task 3: 验证与记录

**Files:**
- Modify: `D:\siping\CRM\项目工作笔记.md`

- [x] 运行 playbook 测试。
- [x] 运行全量 pytest。
- [x] 运行 ruff。
- [x] 写工作笔记。
