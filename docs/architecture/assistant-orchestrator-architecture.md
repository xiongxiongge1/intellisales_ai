# IntelliSales AI 助手后端架构说明

## 目标

小程序入口既要支持自然对话，也要支持 CRM 查询、写入、确认、取消、补充字段和上下文追问。

因此后端不能把所有逻辑都写在一个接口函数里，也不能让大模型直接调用数据库或拼 Java CRM 请求体。推荐目标架构是：

```text
Gateway API
  -> ASR Service
  -> Conversation Orchestrator
      -> Intent Router
      -> Context Workflow
      -> Query Workflow
      -> Write Workflow
      -> Context Chat Workflow
  -> Entity Resolver
  -> CRM Adapter
  -> Session Store
```

## 当前已经拆出的层

### 1. Gateway API

文件：

- `D:\siping\CRM\intellisales_ai_service\app\api\v1\assistant.py`

职责：

- 接收小程序文字消息。
- 接收语音文件。
- 调用 ASR。
- 调用助手服务。
- 返回统一响应。

它不应该关心客户怎么解析、线索怎么新增、字段怎么补齐。

### 2. ASR Service

文件：

- `D:\siping\CRM\intellisales_ai_service\app\ai\asr\tencent_asr_client.py`
- `D:\siping\CRM\intellisales_ai_service\app\ai\asr\factory.py`

职责：

- 把语音文件识别成文本。
- 处理微信开发者工具 WebM/Opus 转码。
- 后续可替换腾讯云、阿里云或其他 ASR。

### 3. Conversation Orchestrator

当前文件：

- `D:\siping\CRM\intellisales_ai_service\app\services\assistant_service.py`

当前职责：

- 管理文字和语音统一入口。
- 按顺序调度取消、草稿补充、上下文、查询、写入、普通问答。
- 组装最终 `AssistantMessageRecord`。

现状说明：

- 这一层目前仍然偏胖。
- 下一步应该继续把 `_try_create_structured_reply()` 拆到独立 `AssistantConversationOrchestrator`。

### 4. Context Workflow

文件：

- `D:\siping\CRM\intellisales_ai_service\app\services\assistant_context_workflow.py`

职责：

- 保存最近一次查询上下文。
- 回答“这个客户谁负责”这类字段追问。
- 把“看它最近两条跟进”改写成“查询某客户最近 2 条跟进记录”。
- 回答“第一条详细一点”这类列表序号追问。
- 处理“帮我总结一下这个客户”这类基于上下文的大模型总结。

重要说明：

- “这个客户谁负责”不是写死客户，也不是大模型回答。
- 它是确定性字段问答：从上一轮 `lastQueryContext.result.ownerName` 直接取值。
- 这样做更快、更稳定，也避免大模型编造负责人。

### 5. Query Workflow

文件：

- `D:\siping\CRM\intellisales_ai_service\app\services\crm_query_service.py`
- `D:\siping\CRM\intellisales_ai_service\app\repositories\crm_query_repository.py`

职责：

- 识别查询意图。
- 解析客户候选。
- 查询客户资料、联系人、最近跟进、线索池。
- 查询类不需要确认，直接返回结果。

现状说明：

- 客户资料、联系人、最近跟进目前主要走本地数据库查询。
- 线索池查询已经接入 Java CRM 首页接口。
- 后续如果要完全复用 Java CRM，需要把客户、联系人、跟进查询也逐步替换到 Java CRM Adapter。

### 6. Write Workflow

文件：

- `D:\siping\CRM\intellisales_ai_service\app\services\crm_workflow_service.py`
- `D:\siping\CRM\intellisales_ai_service\app\api\v1\crm_lead_workflow.py`

职责：

- 识别新增/修改/记录跟进等写入意图。
- 抽取字段。
- 解析客户、联系人、选项字典。
- 生成确认卡片。
- 等用户确认后再写入 Java CRM。

现状说明：

- 新增线索池已经比较完整。
- 新增跟进、联系人、业务机会还需要继续扩展。
- 写入类操作不能直接由大模型执行，必须走预览和确认。

### 7. Session Store

文件：

- `D:\siping\CRM\intellisales_ai_service\app\services\assistant_conversation_state.py`

职责：

- 保存当前会话的待确认草稿 `pendingWorkflow`。
- 保存最近一次查询上下文 `lastQueryContext`。
- 后续按登录用户隔离会话。

### 8. CRM Adapter

文件：

- `D:\siping\CRM\intellisales_ai_service\app\integrations\java_crm\client.py`
- `D:\siping\CRM\intellisales_ai_service\app\services\java_crm_leads_service.py`

职责：

- 自动登录 Java CRM。
- 缓存 token。
- 统一添加请求头。
- 处理 401 重新登录。
- 封装真实 Java CRM 接口。

## 当前路由顺序

```text
用户输入
  -> 取消当前 workflow？
  -> 当前是否有未完成草稿，需要补充/修正？
  -> 上下文能否直接回答？
  -> 上下文能否改写成查询？
  -> 是否是 CRM 查询？
  -> 是否是基于上下文的总结/分析？
  -> 是否是写入 workflow？
  -> 普通大模型聊天
```

## 为什么有些回答会秒回

秒回通常来自确定性上下文问答，例如：

```text
用户：查一下正西智能客户资料
后端：查询并保存 lastQueryContext

用户：这个客户谁负责
后端：从 lastQueryContext.result.ownerName 直接取值
```

这不是写死某个客户，而是通用字段规则。

这类问题不建议交给大模型，因为字段已经存在，直接取值更准确。

## 后续拆分计划

### 第一阶段：已完成

- 拆出 `AssistantContextWorkflow`。
- `AssistantService` 不再直接处理上下文字段问答和上下文总结。

### 第二阶段：下一步

新增：

- `AssistantConversationOrchestrator`
- `AssistantIntentRouter`

目标：

- 把 `_try_create_structured_reply()` 从 `AssistantService` 拆出去。
- `AssistantService` 只负责文字/语音入口、文件保存和响应封装。
- 所有“这句话该走哪个 workflow”的判断都放到 Orchestrator + Router。

### 第三阶段

把写入 workflow 拆成多个独立 workflow：

- `CreateLeadWorkflow`
- `CreateFollowupWorkflow`
- `CreateContactWorkflow`
- `CreateBusinessChanceWorkflow`

每个 workflow 都包含：

```text
extract fields
resolve entity
validate required fields
build preview card
confirm submit
call CRM Adapter
```

## 开发原则

1. 大模型负责理解意图和抽取字段，不直接写库。
2. 查询类直接执行，不需要确认。
3. 写入类必须先预览，再确认，再提交。
4. 上下文字段问答优先走确定性取值。
5. 上下文总结可以走大模型，但必须带已查数据，并禁止编造。
6. CRM 接口统一通过 Adapter 调用。
7. 会话上下文必须按 conversationId 保存，后续再叠加 userId 隔离。
