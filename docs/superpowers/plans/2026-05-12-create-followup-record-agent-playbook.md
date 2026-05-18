# Create Followup Record Agent Playbook Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 新增 `create_followup_record` Agent Playbook，并为确认提交补齐 Java CRM 跟进记录创建调用点。

**Architecture:** 继续沿用 `app/agent/playbooks/*.yaml` 作为 Agent 操作手册。Playbook 只描述意图、依赖、必填字段、步骤和字段映射；真实 CRM 调用仍由 `JavaCrmClient` 封装，避免模型直接拼 URL 或请求体。

**Tech Stack:** Python 3.12、Pydantic、PyYAML、pytest、httpx MockTransport。

---

### Task 1: 新增跟进记录 Playbook

**Files:**
- Modify: `D:\siping\CRM\intellisales_ai_service\tests\test_agent_playbooks.py`
- Create: `D:\siping\CRM\intellisales_ai_service\app\agent\playbooks\create_followup_record.yaml`

- [ ] 写失败测试：`load_playbook("create_followup_record")` 后能读取操作名称、CRM 接口、客户解析步骤、联系人解析步骤、必填字段和字段映射。
- [ ] 运行 `.\.venv\Scripts\python.exe -m pytest tests\test_agent_playbooks.py -q`，确认失败原因是 playbook 缺失。
- [ ] 创建 `create_followup_record.yaml`，写清元数据依赖、上下文继承、客户解析、联系人解析、确认和提交步骤。
- [ ] 再次运行同一测试，确认通过。

### Task 2: Java CRM Adapter 创建跟进记录

**Files:**
- Modify: `D:\siping\CRM\intellisales_ai_service\tests\test_java_crm_client.py`
- Modify: `D:\siping\CRM\intellisales_ai_service\app\integrations\java_crm\client.py`

- [ ] 写失败测试：`JavaCrmClient.create_followup_record(payload)` 必须向 `POST /admin/crmfollowuprecords` 发送原 payload。
- [ ] 运行 `.\.venv\Scripts\python.exe -m pytest tests\test_java_crm_client.py -q`，确认失败原因是方法不存在。
- [ ] 在 `JavaCrmClient` 中新增 `create_followup_record()`。
- [ ] 再次运行同一测试，确认通过。

### Task 3: 验证与记录

**Files:**
- Modify: `D:\siping\CRM\项目工作笔记.md`

- [ ] 运行 `.\.venv\Scripts\python.exe -m pytest`。
- [ ] 运行 `.\.venv\Scripts\ruff.exe check .`。
- [ ] 在项目工作笔记中记录本次 Agent Playbook 和 Adapter 变更。
