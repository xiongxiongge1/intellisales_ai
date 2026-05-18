# Next CRM Capabilities Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 按“新增线索 -> 查询线索 -> 线索转客户/联系人/业务机会 -> 查询客户 -> 查询业务机会 -> 新增跟进记录 -> 修改基础信息”的顺序，继续把销售高频 CRM 操作接入 AI 小程序。

**Architecture:** 继续沿用现有 Agent Playbook + Orchestrator + Java CRM Adapter 模式。查询类直接执行并保存上下文；写入、转化、修改类必须生成确认卡片，用户确认后携带 `workflowId`、`metadataVersion`、`idempotencyKey` 调用 Java CRM。

**Tech Stack:** FastAPI、Pydantic、Redis、httpx、Java CRM API、uni-app Vue3、pytest、ruff。

---

## 当前完成状态

- [x] 新增线索池：已接入 `POST /admin/crmleadspool`，有元数据缓存、默认值、确认卡片和提交防重复。
- [x] 查询线索池：已接入 Java CRM DDP 首页数据接口，支持最新 N 条、关键词和轻量模糊匹配。
- [x] 查询客户：已有本地数据库查询能力，可查客户资料、负责人、联系人数量、跟进数量。
- [x] 新增跟进记录：已有初版 playbook、确认卡片和 `POST /admin/crmfollowuprecords` 调用点，但后续需要按本计划继续补齐元数据和上下文体验。

---

## 推荐开发顺序

### Task 1: 线索转客户/联系人/业务机会

**目标:** 用户说“把这条线索转成客户/联系人/业务机会”时，后端先解析线索，再生成转化确认卡片，确认后调用 Java CRM 转化接口。

**主要接口:**
- `POST /admin/crmleadspool/transition`：线索转化。
- `GET /admin/crmleadspool/{id}`：转化前读取线索详情。
- `POST /admin/crmleadspool/repetition`：转化前重复检查。
- `GET /admin/crmcustomer/similar/{name}`：相似客户检查。
- `POST /admin/crmcustomercontacts/similar`：相似联系人检查。
- `POST /admin/crmleadspool/companyPoolPage` 或已有线索查询入口：按公司/关键词解析线索候选。

**元数据依赖:**
- 复用新增线索池已缓存的线索类型、来源、等级、业务类别、业务线、公海、部门、组织。
- 转业务机会时还需要业务机会类型、业务机会来源、业务区域、业务类别、业务线、币种、销售组织、销售渠道、所有人、部门、组织。

**后端文件:**
- Create: `D:\siping\CRM\intellisales_ai_service\app\agent\playbooks\transition_lead.yaml`
- Modify: `D:\siping\CRM\intellisales_ai_service\app\integrations\java_crm\client.py`
- Create: `D:\siping\CRM\intellisales_ai_service\app\schemas\crm_lead_transition_workflow.py`
- Create: `D:\siping\CRM\intellisales_ai_service\app\services\crm_lead_transition_workflow_service.py`
- Create: `D:\siping\CRM\intellisales_ai_service\app\api\v1\crm_lead_transition_workflow.py`
- Modify: `D:\siping\CRM\intellisales_ai_service\app\services\assistant_service.py`

**前端文件:**
- Modify: `D:\siping\CRM\intellisales_uniapp\pages\assistant\index.vue`
- Modify: `D:\siping\CRM\intellisales_uniapp\utils\request.js`

**步骤:**
- [ ] 写 playbook 测试，要求能加载 `transition_lead` 的接口、步骤、字段映射和安全规则。
- [ ] 新增 `transition_lead.yaml`，写清“解析线索 -> 重复检查 -> 相似客户/联系人检查 -> 生成确认卡片 -> 提交转化”的步骤。
- [ ] 在 `JavaCrmClient` 增加 `get_lead_pool_detail()`、`transition_lead_pool()`、`check_lead_repetition()`、`check_similar_customer()`、`check_similar_contact()`。
- [ ] 新增转化 workflow service，复用当前会话 `lastQueryContext` 中的最近线索，支持“这个线索”“第一条线索”。
- [ ] 前端新增 `transition_lead` 卡片，展示转化目标：客户、联系人、业务机会，可勾选或下拉选择。
- [ ] 确认提交后折叠卡片并保留“已提交转化”的摘要。

### Task 2: 查询业务机会

**目标:** 用户说“查一下正西智能的商机/业务机会”“查最近 5 条业务机会”时，直接查询并返回列表或详情，同时保存上下文供后续追问。

**主要接口:**
- `POST /admin/crmbusinesschance/page`：业务机会列表。
- `GET /admin/crmbusinesschance/{id}`：业务机会详情。
- `GET /admin/crmbusinesschancephase/list/{chanceId}`：阶段列表。

**列表字段来源:** `D:\siping\CRM\crm_interface_analysis\ddp\business_chance.json`

核心展示字段：
- 业务机会编号 `uniqueCode`
- 业务机会名称 `name`
- 客户 `customerId`
- 类型 `type`
- 所有人 `userId`
- 预计结单日期 `estimatedAccountBillDate`
- 销售金额 `saleMoney`
- 当前阶段 `currentPhase`
- 赢率 `winRate`
- 机会结果 `chanceResult`
- 来源 `chanceSource`
- 状态 `state`
- 创建时间 `createTime`

**后端文件:**
- Modify: `D:\siping\CRM\intellisales_ai_service\app\integrations\java_crm\client.py`
- Modify: `D:\siping\CRM\intellisales_ai_service\app\services\crm_query_service.py`
- Modify: `D:\siping\CRM\intellisales_ai_service\app\schemas\crm_query.py`

**步骤:**
- [ ] 扩展查询意图 `query_business_chance`。
- [ ] Java CRM Adapter 增加 `list_business_chances()` 和 `get_business_chance_detail()`。
- [ ] 支持按客户名、机会名、最近 N 条查询。
- [ ] 查询结果写入 `lastQueryContext`，后续“看第一条详细信息”“这个商机谁负责”可直接追问。

### Task 3: 新增联系人

**目标:** 用户说“给正西智能加个联系人陈总，电话 138...”时，先解析客户，再生成联系人确认卡片，确认后调用 Java CRM 新增联系人接口。

**主要接口:**
- `POST /admin/crmcustomercontacts/page`：查询联系人。
- `POST /admin/crmcustomercontacts`：新增联系人。
- `PUT /admin/crmcustomercontacts`：修改联系人。
- `GET /admin/crmcustomercontacts/{id}`：联系人详情。
- `POST /admin/crmcustomercontacts/repetition`：重复检查。
- `GET /admin/crmcustomercontacts/queryList`：联系人列表。
- `GET /admin/crmcustomer/{customerId}`：获取联系人所属客户。

**元数据依赖:**
- 联系人类型：`GET /admin/sysbusitype/list/authtype/bytablename?busiUnitId=373f33c04e83315738bfb64829efb3a6`
- 称谓：`GET /admin/sys/param/item/list/enabled?paramId=crm_thread_followup_title`
- 公司组织角色：`GET /admin/sys/param/item/list/enabled?paramId=crm_org_role`
- 学历：`GET /admin/sys/param/item/list/enabled?paramId=crm_education`
- 婚姻：`GET /admin/sys/param/item/list/enabled?paramId=crm_marriage`
- 地区：`GET /admin/region/tree`

**后端文件:**
- Create: `D:\siping\CRM\intellisales_ai_service\app\agent\playbooks\create_contact.yaml`
- Create: `D:\siping\CRM\intellisales_ai_service\app\schemas\crm_contact_workflow.py`
- Create: `D:\siping\CRM\intellisales_ai_service\app\services\crm_contact_workflow_service.py`
- Create: `D:\siping\CRM\intellisales_ai_service\app\api\v1\crm_contact_workflow.py`
- Modify: `D:\siping\CRM\intellisales_ai_service\app\integrations\java_crm\client.py`

**步骤:**
- [ ] 先解析客户：0 条追问，多条让用户选择，1 条进入联系人草稿。
- [ ] 抽取联系人姓名、手机、职务、部门、邮箱、称谓。
- [ ] 应用联系人类型和所有人默认值。
- [ ] 生成确认卡片；手机号或客户缺失时禁用提交。
- [ ] 确认后调用 `POST /admin/crmcustomercontacts`。

### Task 4: 新增业务机会

**目标:** 用户说“给正西智能建一个 ERP 业务机会，预计 6 月结单，金额 50 万”时，解析客户、金额、日期、类型和业务字段，生成确认卡片，确认后新增。

**主要接口:**
- `POST /admin/crmbusinesschance/add`：新增业务机会。
- `POST /admin/crmbusinesschance/page`：查询业务机会。
- `GET /admin/crmbusinesschance/{id}`：业务机会详情。
- `GET /admin/crmbusinesschance/list/enabled/bytablename` 或 `GET /admin/sysbusitype/list/enabled?busiUnitId=3b99a928fa03d377350a3ee690625509`：业务机会类型。
- `GET /admin/sys/param/item/list/enabled?paramId=crm_chance_from`：机会来源。
- `POST /admin/crmcustomer/page` 或 `POST /admin/crmcustomer/upListPermission`：客户选择。
- `POST /admin/crmcustomercontacts/page`：联系人选择。

**表单字段来源:** `D:\siping\CRM\crm_interface_analysis\forms\chance_add.json`

必填字段已确认：
- 业务机会类型 `type`
- 业务机会来源 `chanceSource`
- 业务机会名称 `name`
- 客户 `customerId`
- 业务区域 `orderBelongArea`
- 业务类别 `crmBusiType`
- 业务线 `crmBusiLine`
- 预计结单日期 `estimatedAccountBillDate`
- 币种 `curId`
- 汇率 `exchangeRateId`
- 销售组织 `saleOrgId`
- 销售渠道 `saleDistriChannel`
- 条件必填：市场活动类型 `marketActivityType`、市场活动名称 `marketActivityName`、网络渠道 `onlineChannel`、设计院/客户名称 `instituteClientName`
- 所有人 `userId`
- 所属部门 `deptId`

**后端文件:**
- Create: `D:\siping\CRM\intellisales_ai_service\app\agent\playbooks\create_business_chance.yaml`
- Create: `D:\siping\CRM\intellisales_ai_service\app\schemas\crm_business_chance_workflow.py`
- Create: `D:\siping\CRM\intellisales_ai_service\app\services\crm_business_chance_workflow_service.py`
- Create: `D:\siping\CRM\intellisales_ai_service\app\api\v1\crm_business_chance_workflow.py`
- Modify: `D:\siping\CRM\intellisales_ai_service\app\integrations\java_crm\client.py`

**步骤:**
- [ ] 扩展元数据缓存，加入业务机会类型、来源、业务区域、业务类别、业务线、币种、汇率、销售组织、销售渠道。
- [ ] 新增 `create_business_chance.yaml`。
- [ ] 解析客户，客户缺失时先追问或让用户选择。
- [ ] 应用默认币种、汇率、销售组织、销售渠道、所有人、部门。
- [ ] 生成业务机会确认卡片；关键字段缺失时禁用提交。
- [ ] 确认后调用 `POST /admin/crmbusinesschance/add`。

### Task 5: 新增跟进记录完善

**目标:** 把已有新增跟进功能从“能调用”完善到“销售可放心用”。

**主要接口:**
- `POST /admin/crmfollowuprecords`：新增跟进记录。
- `POST /admin/crmfollowuprecords/page`：查询跟进记录。
- `POST /admin/crmfollowuprecords/getInfoById`：跟进详情。
- `PUT /admin/crmfollowuprecords/complete/{id}`：完成跟进。
- `PUT /admin/crmfollowuprecords/start/{id}`：开始跟进。

**待补齐点:**
- [ ] 跟进元数据缓存：跟进方式、关联类型、业务类型、优先级、状态。
- [ ] 支持从上一轮客户/线索/业务机会上下文继承目标。
- [ ] 支持“客户不存在时提示先新增客户/线索转客户”。
- [ ] 前端确认卡片展示原 CRM 字段：主题、跟进方式、跟进时间、关联类型、关联对象、业务类型、负责人、参与人、优先级、位置、状态、备注。

### Task 6: 修改客户/线索/业务机会基础信息

**目标:** 用户说“把这个客户等级改成 A”“把这条线索来源改成网络营销”“把这个商机预计结单日期改到六月底”时，先解析目标，再生成修改预览，确认后调用 Java CRM 修改接口。

**主要接口:**
- 修改线索：`PUT /admin/crmleadspool`
- 线索详情：`GET /admin/crmleadspool/{id}`
- 修改客户基础信息：`PUT /admin/crmcustomer/baseInfo`
- 客户详情：`GET /admin/crmcustomer/{id}`
- 修改业务机会基础信息：`PUT /admin/crmbusinesschance/baseInfo`
- 业务机会详情：`GET /admin/crmbusinesschance/{id}`

**统一规则:**
- [ ] 修改前必须先读取详情，构造“原值 -> 新值”差异卡片。
- [ ] 目标解析 0 条要追问，多条必须让用户选择。
- [ ] 字典字段必须使用后端元数据重新校验，不相信前端 label。
- [ ] 确认接口必须带 `workflowId` 和 `idempotencyKey`。

---

## 第一阶段落地建议

先做 `transition_lead`，原因：

1. 它正好排在线索新增/查询之后，能复用当前已完成的线索查询上下文。
2. 它会打通客户、联系人、业务机会三个对象的入口。
3. 后面新增联系人、新增业务机会都会复用它的实体解析、重复检查和确认卡片模式。

第一阶段验收输入：

```text
查一下最新 5 条线索
把第一条线索转成客户和联系人
把德邦物流那条线索转成客户，再建一个 ERP 业务机会
这个线索只转联系人，客户先不转
```

第一阶段验收结果：

- 能识别当前线索上下文。
- 多条候选时让用户选择。
- 生成转化确认卡片。
- 用户确认后调用 Java CRM 转化接口。
- 卡片折叠但保留转化摘要。
