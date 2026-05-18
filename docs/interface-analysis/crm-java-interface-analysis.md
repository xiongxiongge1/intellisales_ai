# CRM Java 接口分析记录

> 记录时间：2026-05-12  
> 分析目标：复用现有 Java CRM 接口，支持 AI 小程序后续扩展“新增线索池、查询线索池、新增联系人、新增业务机会、新增客户、查询跟进/关系”等能力。

补充文档：更完整的 CRM 功能接口地图见 `D:\siping\CRM\docs\interface-analysis\crm-ai-miniapp-full-interface-map.md`。

## 1. 本次分析方式

本次没有直接改 Java 系统代码，而是基于已登录浏览器进行前端接口反查：

- 从浏览器登录态读取当前 CRM 菜单、路由、页面元数据。
- 保存前端构建产物到 `D:\siping\CRM\crm_frontend_assets`，用于反查接口封装函数。
- 保存 DDP 页面元数据到 `D:\siping\CRM\crm_interface_analysis`，用于定位列表、按钮、弹窗、字段配置。
- 反查 Vue 组件里的保存接口、字段名、默认值、字典接口。

原始分析文件主要包括：

- `D:\siping\CRM\crm_interface_analysis\menu-tree-auth.json`
- `D:\siping\CRM\crm_interface_analysis\sysroute-list.json`
- `D:\siping\CRM\crm_interface_analysis\crm-menu-filtered.json`
- `D:\siping\CRM\crm_interface_analysis\crm-routes-filtered.json`
- `D:\siping\CRM\crm_interface_analysis\ddp-button-actions.json`
- `D:\siping\CRM\crm_interface_analysis\ddp\*.json`
- `D:\siping\CRM\crm_interface_analysis\forms\*.json`

## 2. Java 接口统一调用要求

前端的统一请求拦截器会给 Java 接口附加这些请求头：

| Header | 作用 |
| --- | --- |
| `Authorization` | `Bearer access_token`，登录后获取 |
| `ORG-ID` | 当前组织 ID |
| `Web-Origin` | 当前前端站点来源 |
| `Login-Client` | 登录客户端标识 |
| `Locale-Language` | 语言，例如 `zh_CN` |
| `User-SessionId` | 当前用户会话 ID |
| `Source-Code` | 当前环境来源码 |

后端 Python 代理调用 Java 接口时，建议统一封装 `JavaCrmClient`，所有业务接口都从这里走，不要在 workflow 里散落拼接请求头。

用户默认信息接口：

```text
GET /admin/user/personal/info
```

该接口用于获取当前 token 对应的用户、部门、组织信息。新增线索、联系人、业务机会时，所有人、所属部门、所属组织等字段应优先从这里默认填充。

## 3. CRM 关键页面定位

| 功能 | 菜单/页面 | routeId | unitId | 业务表 |
| --- | --- | --- | --- | --- |
| 线索公海池 | 线索公海池（new） | `1042383393393975296` | `2f955c61fbb8d2e8c92c4bd4e24e00e0` | `crm_leads_pool` |
| 线索列表 | 线索列表（new） | `1042846821311508480` | `2f955c61fbb8d2e8c92c4bd4e24e00e0` | `crm_leads_pool` |
| 客户列表 | 客户列表（new） | `1048631955847577600` | `2b10e13f656d0c0d1e066e2c34673d7a` | `sys_customer` |
| 联系人 | 联系人（new） | `1051146075685240832` | `373f33c04e83315738bfb64829efb3a6` | `sys_customer_contacts` |
| 业务机会 | 业务机会 | `1044922876311576576` | `3b99a928fa03d377350a3ee690625509` | `crm_business_chance` |
| 跟进记录 | 跟进记录 | `1051540502127820800` | `6132067ee3d13db579bf6bd8f6c3e440` | `crm_followup_records` |

## 4. DDP 列表通用接口

很多新页面是 DDP 配置化列表，列表数据查询并不是直接调用业务表接口，而是走 UI 元数据接口。

获取页面列表配置：

```text
GET /admin/ui/list/published/list/{unitId}?routeId={routeId}
```

获取用户布局：

```text
GET /admin/ui/ddp/get/user/layout/{uiId}
```

获取查询字段：

```text
GET /admin/ui/list/search/field/list/{unitId}
```

查询列表数据：

```text
POST /admin/ui/list/data/page?size={size}&current={current}
```

典型请求体：

```json
{
  "bindFuncId": "52c3d101ce6af07ce990118851dda059",
  "listId": "1042846943550304256",
  "elementId": "3a42d6d0f5304a519c748e62943ac577",
  "filterId": "",
  "orderItemList": [],
  "delpirectorike": "xHcN+U+E5FXo049j0dHucQ==",
  "sortQuery": [
    {
      "sortFieldId": "06962e4d1e7c44add17eb1904fd51ea3",
      "sort": 1
    }
  ]
}
```

按钮动作处理：

```text
POST /admin/ui/button/handler?btnId={functionId}&uiId={uiId}
```

说明：查询类能力可以先复用 DDP 列表查询；写入类能力优先复用具体业务接口，因为新增弹窗很多是自定义 Vue 组件。

## 5. 已实现方向：新增线索池

当前我们已经围绕“新增线索池”做了 AI workflow，后续应继续复用 Java 接口：

```text
POST /admin/crmleadspool
```

核心依赖字典：

| 字段 | 接口 |
| --- | --- |
| 行业 | `GET /admin/sys/param/item/list/enabled?paramId=industry` |
| 分级 | `GET /admin/sys/param/item/list/enabled?paramId=poten_cust_class` |
| 线索来源 | `GET /admin/sys/param/item/list/enabled?paramId=thread_origin` |
| 市场活动类型 | `GET /admin/sys/param/item/list/enabled?paramId=crm_leads_market_activity_type` |
| 网络渠道 | `GET /admin/sys/param/item/list/enabled?paramId=crm_leads_online_channel` |
| 线索等级 | `GET /admin/sys/param/item/list/enabled?paramId=crm_leads_level` |
| 业务类别 | `GET /admin/sys/param/item/list/enabled?paramId=crm_leads_busi_type` |
| 业务线 | `GET /admin/sys/param/item/list/enabled?paramId=crm_leads_busi_line` |
| 线索类型 | `GET /admin/sysbusitype/list/authtype/bytablename?busiUnitId=2f955c61fbb8d2e8c92c4bd4e24e00e0` |
| 称谓 | `GET /admin/sys/param/item/list/enabled?paramId=crm_thread_followup_title` |
| 地区 | `GET /admin/region/tree` |
| 所属公海 | `GET /admin/crmgroupleads/queryListUser?current=1&size=5` |
| 用户信息 | `GET /admin/user/personal/info` |
| 组织/部门 | `POST /admin/org/list/page` |

后续优化重点：

- 让默认所属公海、所属部门、所属组织、所有人自动填充。
- 线索类型、来源、渠道、等级、业务类别、业务线优先由大模型语义匹配；匹配不到时使用默认值，并允许前端手动修改。
- 提交时后端重新用 Redis 元数据校验选项 ID，不信任前端传回的 label。

## 6. 新增联系人接口分析

菜单定位：

- 页面：联系人（new）
- routeId：`1051146075685240832`
- unitId：`373f33c04e83315738bfb64829efb3a6`
- 业务表：`sys_customer_contacts`

新增按钮：

- 权限：`sys_customer_contacts_add`
- 弹窗：`crm联系人新建弹窗`
- 前端组件：`views/crm/contactsNew/add`

保存接口：

```text
POST /admin/crmcustomercontacts
```

其他相关接口：

```text
POST /admin/crmcustomercontacts/page
GET  /admin/crmcustomercontacts/{id}
PUT  /admin/crmcustomercontacts
POST /admin/crmcustomercontacts/repetition
GET  /admin/crmcustomercontacts/queryList
GET  /admin/crmcustomer/{customerId}
```

新增联系人主要字段：

| 字段 | 含义 | 备注 |
| --- | --- | --- |
| `name` | 联系人姓名 | 关键字段 |
| `customerId` | 所属客户 ID | 建议通过客户名称解析候选 |
| `companyName` | 公司名称 | 可展示，实际保存以客户 ID 为准 |
| `type` | 联系人类型 | 系统选项 |
| `cellphoneNo` | 手机号 | 可用于重复检查 |
| `telephone` | 电话 | 可选 |
| `emailAddr` | 邮箱 | 可选 |
| `department` | 部门 | 可选 |
| `position` | 职位 | 可选 |
| `title` | 称谓 | 系统选项 |
| `companyOrgRole` | 公司组织角色 | 系统选项 |
| `area` | 地区 | 保存前拆分国家、省、市、区县 |
| `detailAddress` | 详细地址 | 可选 |
| `remark` | 备注 | 可选 |
| `owner` | 所有人 | 默认当前用户 |
| `deptId` | 联系人所属部门 | 默认当前用户部门 |
| `contactOrgId` | 联系人所属组织 | 默认当前用户组织 |

联系人依赖字典：

| 字段 | 接口 |
| --- | --- |
| 联系人类型 | `GET /admin/sysbusitype/list/authtype/bytablename?busiUnitId={contactUnitId}` |
| 称谓 | `GET /admin/sys/param/item/list/enabled?paramId=crm_thread_followup_title` |
| 公司组织角色 | `GET /admin/sys/param/item/list/enabled?paramId=crm_org_role` |
| 学历 | `GET /admin/sys/param/item/list/enabled?paramId=crm_education` |
| 婚姻 | `GET /admin/sys/param/item/list/enabled?paramId=crm_marriage` |
| 联系人 unitId | `GET /admin/sys/busi/func/getUnitId/bytablename?tableName=sys_customer_contacts` |

建议 workflow：

1. 大模型识别 `create_contact` 意图，抽取联系人姓名、公司/客户名、手机号、职位、备注。
2. 后端先 `resolve_customer(customerName)`，拿到 0/1/多条候选。
3. 0 条时询问用户先新建客户还是换客户名。
4. 多条时前端展示客户候选卡片，让用户选择。
5. 1 条时生成联系人确认卡片。
6. 用户确认后调用 `POST /admin/crmcustomercontacts`。

## 7. 新增业务机会接口分析

菜单定位：

- 页面：业务机会
- routeId：`1044922876311576576`
- unitId：`3b99a928fa03d377350a3ee690625509`
- 业务表：`crm_business_chance`

保存接口：

```text
POST /admin/crmbusinesschance/add
```

查询和维护接口：

```text
POST /admin/crmbusinesschance/page
POST /admin/crmbusinesschance/board
GET  /admin/crmbusinesschance/{id}
PUT  /admin/crmbusinesschance/baseInfo
PUT  /admin/crmbusinesschance/project
PUT  /admin/crmbusinesschance/bid
PUT  /admin/crmbusinesschance/contacts
PUT  /admin/crmbusinesschance/transfer
DELETE /admin/crmbusinesschance
```

阶段相关接口：

```text
GET  /admin/crmbusinesschancephase/list/{chanceId}
GET  /admin/crmbusinesschancephase/{phaseId}
PUT  /admin/crmbusinesschance/finish
POST /admin/crmbusinesschance/boost
PUT  /admin/crmbusinesschance/lose
PUT  /admin/crmbusinesschance/win
PUT  /admin/crmbusinesschance/reload
PUT  /admin/crmbusinesschance/back
```

业务机会主要字段：

| 字段 | 含义 | 是否关键 |
| --- | --- | --- |
| `name` | 业务机会名称 | 必填 |
| `customerId` | 客户 ID | 必填 |
| `customerName` | 客户名称 | 展示/辅助 |
| `type` | 业务机会类型 | 必填，系统选项 |
| `estimatedAccountBillDate` | 预计结单日期 | 必填 |
| `saleMoney` | 销售金额 | 必填 |
| `chanceSource` | 机会来源 | 可选，系统选项 |
| `contactsId` | 联系人 ID | 可选 |
| `remark` | 备注 | 可选 |
| `userId` | 所有人 | 必填，默认当前用户 |
| `userName` | 所有人名称 | 默认当前用户 |
| `deptId` | 业务机会所属部门 | 必填，默认当前用户部门 |
| `deptName` | 部门名称 | 默认当前用户部门 |

业务机会依赖：

| 字段 | 接口 |
| --- | --- |
| 机会来源 | `GET /admin/sys/param/item/list/enabled?paramId=crm_chance_from` |
| 业务机会类型 | `GET /admin/crmbusinesschance/list/enabled/bytablename` 或系统业务类型接口 |
| 客户选择 | 客户权限选择器，最终需要解析到 `customerId` |
| 联系人选择 | 联系人查询接口，最终需要解析到 `contactsId` |
| 所有人 | `POST /admin/user/page/check` |
| 所属部门 | 当前用户默认，必要时再查部门接口 |

建议 workflow：

1. 大模型识别 `create_business_chance` 意图。
2. 抽取机会名称、客户名、金额、预计结单日期、联系人、来源、备注。
3. 后端先解析客户 ID，必要时解析联系人 ID。
4. 必填字段不足时，前端展示业务机会确认卡片，缺失字段标红。
5. 选项字段从 Redis 元数据里返回下拉候选。
6. 用户确认后调用 `POST /admin/crmbusinesschance/add`。

## 8. 新增客户接口初步分析

菜单定位：

- 页面：客户列表（new）
- routeId：`1048631955847577600`
- unitId：`2b10e13f656d0c0d1e066e2c34673d7a`
- 业务表：`sys_customer`

新增弹窗：

- 前端组件：`views/crm/customerNew/add`

客户字段较多，已从前端组件中看到这些字段：

```text
type, customerArea, name, uniqueCode, categoryId, uniformCreditCode,
dnbCode, legalPerson, shortName, industry, property, customerLevel,
superiorCustomerId, telNo, positioning, customerRating, area,
fullAddress, creditSituation, disputeSituation, webUrl,
intentionProduct, briefIntroduction, remark
```

依赖字典包括：

| 字段 | 说明 |
| --- | --- |
| 客户类型 | 业务类型接口 |
| 客户区域 | `customer_area` |
| 行业 | 行业字典 |
| 客户性质 | `customer_prop` |
| 客户等级 | `crm_customer_level` |
| 客户定位 | `customer_positioning` |
| 客户分类 | 客户分类树 |

待二次确认：

- 客户新增保存接口需要进一步从组件或实际点击保存抓包确认。
- 客户新增表单规则较多，需要单独枚举必填字段和默认字段。

## 9. 跟进记录与客户关系接口线索

跟进记录列表：

- 页面：跟进记录
- routeId：`1051540502127820800`
- unitId：`6132067ee3d13db579bf6bd8f6c3e440`
- 业务表：`crm_followup_records`

当前只在列表按钮中发现删除按钮。新增跟进大概率在客户、线索、联系人、业务机会详情页内触发，需要后续进入详情页继续抓接口。

客户/联系人关系接口已确认：

```text
POST /admin/crmrelation/relation
POST /admin/crmrelation/remark/add
PUT  /admin/crmrelation/remark
DELETE /admin/crmrelation/remark
POST /admin/crmrelation/contacts/role/add
PUT  /admin/crmrelation/contacts/role
DELETE /admin/crmrelation/contacts/role
POST /admin/crmrelation/contacts/relation/add
PUT  /admin/crmrelation/contacts/relation
DELETE /admin/crmrelation/contacts/relation
POST /admin/crmcustomer/addRelation
POST /admin/crmcustomercontacts/addRelation
```

建议先做查询和展示，再做关系写入。关系写入涉及双方联系人/客户 ID，必须做候选确认。

## 10. 后端总体实现建议

后端不要让大模型直接生成 Java 接口请求体，也不要让大模型直接碰 ID。推荐继续采用现在的 workflow 模式：

```text
语音/文字
  -> ASR
  -> 意图识别
  -> 字段抽取
  -> 后端解析客户/联系人/字典候选
  -> 生成确认卡片
  -> 用户确认
  -> 后端二次校验
  -> 调用 Java CRM 接口
```

建议统一抽象：

```text
JavaCrmClient
  - get_personal_info()
  - list_ddp_page(...)
  - list_dict_options(...)
  - create_lead_pool(...)
  - create_contact(...)
  - create_business_chance(...)

MetadataRegistry
  - refresh_lead_metadata()
  - refresh_contact_metadata()
  - refresh_chance_metadata()
  - get_options(metadata_key)

WorkflowManager
  - start_workflow(user_id, intent)
  - patch_workflow(workflow_id, fields)
  - cancel_workflow(workflow_id)
  - confirm_workflow(workflow_id, idempotency_key)
```

## 11. 会话与确认规则

任何写操作都应走确认流程：

- 新增
- 修改
- 删除
- 分配
- 转移
- 领取
- 退回
- 废弃

查询类操作不需要确认：

- 查询线索池
- 查询客户
- 查询联系人
- 查询业务机会
- 查询跟进记录

会话隔离建议：

- 当前阶段使用 `dev-sales-user` 隔离。
- 后续接入登录后使用真实 `userId` 隔离。
- 每个进行中的操作有独立 `workflowId`。
- 用户说“取消、算了、重新来”时清空当前 workflow。
- 当前 workflow 未提交时，如果用户发起新任务，应提示是否放弃当前草稿。

确认提交必须带：

```text
workflowId
idempotencyKey
metadataVersion
```

后端负责：

- 防止重复提交。
- 根据 metadataVersion 判断选项是否过期。
- 重新校验前端传回的选项 ID 是否仍然存在。
- 记录 Java 接口请求和响应摘要。

## 12. 下一步优先级

建议按以下顺序推进：

1. 完善 `JavaCrmClient`，把 Java token、请求头、用户信息、DDP 查询统一封装。
2. 把新增线索池的默认用户、默认部门、默认组织、默认公海补齐。
3. 把新增线索池的确认成功卡片保留为可折叠历史卡片。
4. 新增联系人 workflow：先实现客户解析、联系人草稿卡片、确认提交。
5. 新增业务机会 workflow：先实现客户解析、金额/日期/类型抽取、确认提交。
6. 进入详情页继续抓“新增跟进记录”的真实接口。
7. 再扩展客户关系相关的查询、备注、角色、关系写入能力。
