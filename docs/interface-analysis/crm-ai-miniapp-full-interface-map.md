# CRM AI 小程序接口全景文档

> 记录时间：2026-05-12  
> 目标：为“语音/文字/图片驱动 CRM 操作”的小程序后端做接口地图。本文按功能说明需要调用哪些 Java CRM 接口、哪些字段需要字典/候选解析、哪些操作必须确认后才能执行。  
> 证据来源：已登录浏览器菜单、路由、DDP 元数据、前端构建产物中的接口封装。原始文件保存在 `D:\siping\CRM\crm_interface_analysis` 和 `D:\siping\CRM\crm_frontend_assets`。

## 1. 总体结论

CRM 前端接口分两类：

1. 明确业务接口：例如 `/admin/crmleadspool`、`/admin/crmcustomer`、`/admin/crmcustomercontacts`、`/admin/crmbusinesschance`。这类接口最适合给 AI workflow 直接封装成后端函数。
2. DDP 配置化接口：例如销售报价单、信用等级、销售地区、目标、评估指标等。它们主要通过 `routeId + unitId + tableName` 获取列表、表单、按钮动作。小程序可以先支持查询，写入前需要继续确认表单元数据和保存按钮。

因此后端不要让大模型直接生成 SQL，也不要让大模型直接拼 Java 请求体。推荐统一流程：

```text
用户语音/文字
  -> ASR/OCR
  -> 大模型识别意图和字段
  -> 后端解析客户/联系人/字典/候选 ID
  -> 前端确认卡片
  -> 后端二次校验 metadataVersion
  -> 调用 Java CRM 接口
  -> 返回人性化结果
```

## 2. Java CRM 通用调用要求

Python 后端调用 Java 接口时，所有接口都应通过统一客户端封装：

```text
JavaCrmClient
```

统一请求头：

| Header | 说明 |
| --- | --- |
| `Authorization` | `Bearer {access_token}` |
| `ORG-ID` | 当前组织 ID |
| `Web-Origin` | Java 前端来源 |
| `Login-Client` | 登录客户端 |
| `Locale-Language` | 语言，例如 `zh_CN` |
| `User-SessionId` | 用户会话 ID |
| `Source-Code` | 环境来源码 |

登录和当前用户：

| 功能 | 接口 | 用途 |
| --- | --- | --- |
| 获取当前用户信息 | `GET /admin/user/personal/info` | 默认所有人、所属部门、所属组织 |
| 查询用户 | `POST /admin/user/page/check` | 所有人/分配/转移时选择用户 |
| 查询组织 | `POST /admin/org/list/page` | 所属组织、所属部门候选 |
| 查询部门树 | `GET /admin/dept/tree`、`GET /admin/dept/all/list` | 部门候选 |
| 查询地区 | `GET /admin/region/tree` | 地区选择 |

## 3. DDP 通用接口

很多 CRM 菜单是 DDP 配置化页面。只要知道 `routeId`、`unitId`、`tableName`，就可以按通用方式查询列表。

### 3.1 列表元数据

```text
GET /admin/ui/list/published/list/{unitId}?routeId={routeId}
GET /admin/ui/ddp/get/user/layout/{uiId}
GET /admin/ui/list/search/field/list/{unitId}
```

### 3.2 列表数据

```text
POST /admin/ui/list/data/page?size={size}&current={current}
POST /admin/ui/list/data/list
POST /admin/ui/list/data/tree
```

典型请求体：

```json
{
  "bindFuncId": "页面绑定功能 ID",
  "listId": "列表 ID",
  "elementId": "元素 ID",
  "filterId": "",
  "orderItemList": [],
  "delpirectorike": "权限/过滤密文",
  "sortQuery": [
    {
      "sortFieldId": "排序字段 ID",
      "sort": 1
    }
  ]
}
```

### 3.3 DDP 按钮和表单

```text
POST /admin/ui/button/handler?btnId={functionId}&uiId={uiId}
GET  /admin/ui/edit/published/{routeId}
GET  /admin/ui/edit/get/data/{routeId}/{objectId}
POST /admin/ui/edit/get/form/data/{routeId}/{objectId}
POST /admin/ui/edit/add/data/{routeId}
PUT  /admin/ui/edit/update/data/{routeId}/{objectId}
```

说明：

- DDP 查询可以优先接入。
- DDP 新增/修改要先拿表单元数据，确认字段、必填、字典、按钮函数，再开发写操作。
- 对 AI 小程序来说，DDP 写操作一律必须先展示确认卡片。

## 4. CRM 菜单与功能覆盖矩阵

| 功能 | routeId | unitId | tableName | 推荐接入方式 |
| --- | --- | --- | --- | --- |
| 线索公海池（new） | `1042383393393975296` | `2f955c61fbb8d2e8c92c4bd4e24e00e0` | `crm_leads_pool` | 业务接口优先 |
| 线索列表（new） | `1042846821311508480` | `2f955c61fbb8d2e8c92c4bd4e24e00e0` | `crm_leads_pool` | 业务接口 + DDP 查询 |
| 客户公海池（new） | `1045374404046561280` | `2b10e13f656d0c0d1e066e2c34673d7a` | `sys_customer` | 业务接口 + DDP 查询 |
| 客户列表（new） | `1048631955847577600` | `2b10e13f656d0c0d1e066e2c34673d7a` | `sys_customer` | 业务接口优先 |
| 联系人（new） | `1051146075685240832` | `373f33c04e83315738bfb64829efb3a6` | `sys_customer_contacts` | 业务接口优先 |
| 业务机会 | `1044922876311576576` | `3b99a928fa03d377350a3ee690625509` | `crm_business_chance` | 业务接口优先 |
| 跟进记录 | `1051540502127820800` | `6132067ee3d13db579bf6bd8f6c3e440` | `crm_followup_records` | 业务接口优先 |
| 销售报价单 | `0d3a1a0f32be8da0add0a4ea764edee9` | `d65933362b955b976f7fa71eb4f96059` | `crm_sales_quotation` | DDP 查询先行 |
| 销售合同 | `e1380975e8be6cce7decf475fe56ce1f` | `096ffff49c8791ee42e41a5c5e0ebb0d` | `crm_sale_contract` | 业务接口优先 |
| 客户关系评估 | `1108414253988319232` | `1104050377691762688` | `crm_assess_relationship` | DDP 查询先行 |
| 评估标准 | `1106152368970665984` | `1104050273299730432` | `crm_evaluation_criteria` | DDP 查询先行 |
| 竞争对手 | `1124989520380416000` | `1121002502818897920` | `crm_competitor` | DDP 查询先行 |
| 解决方案模版 | `1124386581984202752` | `1124286068559073280` | `crm_solution_template` | DDP 查询先行 |
| 定价规则 | `1126432196495212544` | `1126185035278909440` | `crm_price_rule` | DDP 查询先行 |
| 定价维度 | `1126185291550883840` | `1126146874226049024` | `crm_price_dimension` | DDP 查询先行 |
| 销售折扣权限管理 | `1055510456226701312` | `1053966584314290176` | `crm_discount_manage` | DDP 查询先行 |
| 产品价目表 | `1060928758509907968` | `1054048345903816704` | `crm_product_price` | DDP 查询先行 |
| 周报月报 | `1063400145046753280` | `1063398417501016064` | `crm_week_month_report` | DDP 查询先行 |
| 指标类别 | `1053602620665454592` | `1052608564784513024` | `crm_indicator_category` | DDP 查询先行 |
| 评估指标 | `1055134801613971456` | `1052622615681941504` | `crm_evaluation_indicator` | DDP 查询先行 |
| 信用评估 | `1055409200128745472` | `1052622898730352640` | `crm_credit_rating` | DDP 查询先行 |
| 目标汇总分析表 | `1098913940686606336` | `1093855720251166720` | `crm_target_summary` | DDP 查询先行 |
| 目标 | `1055538739064496128` | `1055127398885515264` | `crm_target` | DDP 查询先行 |
| 目标变更 | `1058058718791421952` | `1056577316187099136` | `crm_target_change` | DDP 查询先行 |
| 目标规则 | `1053692188811026432` | `1053592697244180480` | `crm_target_rule` | DDP 查询先行 |
| 信用等级 | `1055902465370251264` | `1055544544237084672` | `crm_credit_level` | DDP 查询先行 |
| 销售地区 | `1058345984328204288` | `1056215304593104896` | `crm_sales_region` | DDP 查询先行 |
| 线索分组 | `1042731835286855680` | `c86daa6569f12219de462f620b54ecb9` | `crm_group_leads` | 业务接口优先 |
| 客户分组 | `1043478451349331968` | `6fcde660f817901dbebce8b5e63b978c` | `crm_group_customer` | 业务接口优先 |
| 机会阶段 | `1043451110229254144` | `9856345a1c055e61f68519d139b7d25b` | `crm_chance_phase` | DDP/业务接口结合 |
| 阶段配置 | `6c29d8ef2dcdfcc478543c68fe380403` | 待确认 | 待确认 | 业务接口优先 |

## 5. 线索功能

### 5.1 线索池/线索列表接口

| 操作 | 接口 |
| --- | --- |
| 查询线索公海池 | `POST /admin/crmleadspool/poolPage` |
| 查询线索列表 | `POST /admin/crmleadspool/page` |
| 按公司查询线索 | `POST /admin/crmleadspool/companyPage` |
| 按公司查询公海线索 | `POST /admin/crmleadspool/companyPoolPage` |
| 新增线索 | `POST /admin/crmleadspool` |
| 修改线索 | `PUT /admin/crmleadspool` |
| 线索详情 | `GET /admin/crmleadspool/{id}` |
| 删除线索 | `DELETE /admin/crmleadspool` |
| 分配线索 | `POST /admin/crmleadspool/allotLeads` |
| 废弃线索 | `PUT /admin/crmleadspool/discardLeads` |
| 领取线索 | `PUT /admin/crmleadspool/getLeads` |
| 退回线索 | `PUT /admin/crmleadspool/quitLeads` |
| 恢复线索 | `PUT /admin/crmleadspool/recoverLeads` |
| 转移线索分组 | `POST /admin/crmleadspool/transferGroupLeads` |
| 转移线索所有人 | `POST /admin/crmleadspool/transferLeads` |
| 线索转化 | `POST /admin/crmleadspool/transition` |
| 线索管理树 | `GET /admin/crmleadspool/managerTree` |
| 重复检查 | `POST /admin/crmleadspool/repetition` |
| 相似客户检查 | `GET /admin/crmcustomer/similar/{name}` |
| 相似联系人检查 | `POST /admin/crmcustomercontacts/similar` |

### 5.2 线索依赖字典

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
| 所属公海 | `GET /admin/crmgroupleads/queryListUser` |

### 5.3 AI 小程序建议能力

| 用户说法 | 后端意图 | 处理方式 |
| --- | --- | --- |
| “新增一条线索，某公司，联系人王总” | `create_lead_pool` | 抽字段、补默认值、展示确认卡 |
| “查一下今天新增的线索” | `query_leads` | 直接查询，不确认 |
| “把这条线索转给张三” | `transfer_lead_owner` | 解析线索和用户，确认后执行 |
| “领取这个线索” | `receive_lead` | 解析当前上下文线索，确认后执行 |
| “把这个线索废弃，原因是无效电话” | `discard_lead` | 确认后执行 |
| “把线索转成客户” | `transition_lead` | 解析线索，展示转化确认 |

## 6. 客户功能

### 6.1 客户接口

| 操作 | 接口 |
| --- | --- |
| 查询客户列表 | `POST /admin/crmcustomer/page` |
| 查询可上级客户 | `POST /admin/crmcustomer/upList` |
| 查询权限客户 | `POST /admin/crmcustomer/upListPermission` |
| 新增客户 | `POST /admin/crmcustomer/add` |
| 客户详情 | `GET /admin/crmcustomer/{id}` |
| 客户变更详情 | `GET /admin/crmcustomer/change/{id}` |
| 删除客户 | `DELETE /admin/crmcustomer` |
| 转移所有人 | `PUT /admin/crmcustomer/transfer` |
| 转移分组 | `PUT /admin/crmcustomer/transferGroupLeads` |
| 废弃客户 | `PUT /admin/crmcustomer/abandon` |
| 分配客户 | `PUT /admin/crmcustomer/allot` |
| 领取客户 | `PUT /admin/crmcustomer/get` |
| 退回客户 | `PUT /admin/crmcustomer/quitLeads` |
| 恢复客户 | `PUT /admin/crmcustomer/recover` |
| 客户变更 | `PUT /admin/crmcustomer/change` |
| 修改基础信息 | `PUT /admin/crmcustomer/baseInfo` |
| 修改关系信息 | `PUT /admin/crmcustomer/relation` |
| 修改资料信息 | `PUT /admin/crmcustomer/information` |
| 客户层级树 | `GET /admin/crmcustomer/tree/{id}` |
| 客户摘要 | `GET /admin/crmcustomer/abstract/{id}` |

### 6.2 客户收货/财务资料接口

| 操作 | 接口 |
| --- | --- |
| 地址详情 | `GET /admin/syscustomercontact/address/{id}` |
| 新增地址 | `POST /admin/syscustomercontact/address` |
| 修改地址 | `PUT /admin/syscustomercontact/address` |
| 地址分页 | `GET /admin/syscustomercontact/address/page` |
| 删除地址 | `DELETE /admin/syscustomercontact/address/{id}` |
| 设置默认地址 | `PUT /admin/syscustomercontact/address/defaultAddress` |
| 保存业务信息 | `PUT /admin/syscustomerfi/busiInfo` |
| 查询银行信息 | `GET /admin/syscustomerfi/bank` |
| 保存银行信息 | `POST /admin/syscustomerfi/bank` |
| 查询发票信息 | `GET /admin/syscustomerfi/invoice` |
| 保存发票信息 | `POST /admin/syscustomerfi/invoice` |
| 查询收款信息 | `GET /admin/syscustomerfi/receiving` |
| 保存收款信息 | `POST /admin/syscustomerfi/receiving` |
| 查询结算信息 | `GET /admin/syscustomerfi/settlement` |
| 保存结算信息 | `POST /admin/syscustomerfi/settlement` |

### 6.3 客户依赖字典

| 字段 | 接口 |
| --- | --- |
| 客户类型 | `GET /admin/sysbusitype/list/authtype/bytablename?tableName=sys_customer` 或按 unitId 查询 |
| 客户区域 | `GET /admin/sys/param/item/list/enabled?paramId=customer_area` |
| 行业 | `GET /admin/sys/param/item/list/enabled?paramId=industry` |
| 客户性质 | `GET /admin/sys/param/item/list/enabled?paramId=customer_prop` |
| 客户等级 | `GET /admin/sys/param/item/list/enabled?paramId=crm_customer_level` |
| 客户定位 | `GET /admin/sys/param/item/list/enabled?paramId=customer_positioning` |
| 客户分类 | DDP/客户分类树，需二次确认具体接口 |
| 地区 | `GET /admin/region/tree` |

### 6.4 AI 小程序建议能力

| 用户说法 | 后端意图 | 处理方式 |
| --- | --- | --- |
| “查一下正西智能客户资料” | `query_customer` | 直接查询 |
| “新增客户，北京某公司，等级 A” | `create_customer` | 重复检查、确认后新增 |
| “把这个客户等级改成 A” | `update_customer` | 解析当前客户，确认后修改 |
| “把客户转给张三” | `transfer_customer_owner` | 解析客户和用户，确认后执行 |
| “把客户废弃” | `discard_customer` | 高风险操作，必须确认 |

## 7. 联系人功能

### 7.1 联系人接口

| 操作 | 接口 |
| --- | --- |
| 查询联系人 | `POST /admin/crmcustomercontacts/page` |
| 新增联系人 | `POST /admin/crmcustomercontacts` |
| 修改联系人 | `PUT /admin/crmcustomercontacts` |
| 联系人详情 | `GET /admin/crmcustomercontacts/{id}` |
| 转移联系人所有人 | `POST /admin/crmcustomercontacts/transferContacts` |
| 删除联系人 | `DELETE /admin/crmcustomercontacts` |
| 重复检查 | `POST /admin/crmcustomercontacts/repetition` |
| 联系人列表 | `GET /admin/crmcustomercontacts/queryList` |
| 取联系人所属客户 | `GET /admin/crmcustomer/{customerId}` |

### 7.2 联系人依赖字典

| 字段 | 接口 |
| --- | --- |
| 联系人类型 | `GET /admin/sysbusitype/list/authtype/bytablename?busiUnitId=373f33c04e83315738bfb64829efb3a6` |
| 称谓 | `GET /admin/sys/param/item/list/enabled?paramId=crm_thread_followup_title` |
| 公司组织角色 | `GET /admin/sys/param/item/list/enabled?paramId=crm_org_role` |
| 学历 | `GET /admin/sys/param/item/list/enabled?paramId=crm_education` |
| 婚姻 | `GET /admin/sys/param/item/list/enabled?paramId=crm_marriage` |
| 地区 | `GET /admin/region/tree` |

### 7.3 AI 小程序建议能力

联系人写入必须先解析客户：

```text
resolve_customer(customerName)
  -> 0 条：询问是否先新建客户
  -> 1 条：进入联系人确认卡片
  -> 多条：让用户选择客户
```

| 用户说法 | 后端意图 | 处理方式 |
| --- | --- | --- |
| “给正西智能加个联系人陈总，电话 138...” | `create_contact` | 解析客户后确认新增 |
| “查一下正西智能有哪些联系人” | `query_contacts` | 直接查询 |
| “把陈总手机号改成 139...” | `update_contact` | 解析客户/联系人，确认后修改 |
| “把这个联系人转给李四” | `transfer_contact_owner` | 确认后执行 |

## 8. 业务机会功能

### 8.1 业务机会接口

| 操作 | 接口 |
| --- | --- |
| 查询业务机会列表 | `POST /admin/crmbusinesschance/page` |
| 查询看板 | `POST /admin/crmbusinesschance/board` |
| 业务机会详情 | `GET /admin/crmbusinesschance/{id}` |
| 新增业务机会 | `POST /admin/crmbusinesschance/add` |
| 修改基础信息 | `PUT /admin/crmbusinesschance/baseInfo` |
| 转移所有人 | `PUT /admin/crmbusinesschance/transfer` |
| 修改项目信息 | `PUT /admin/crmbusinesschance/project` |
| 修改投标信息 | `PUT /admin/crmbusinesschance/bid` |
| 修改联系人 | `PUT /admin/crmbusinesschance/contacts` |
| 删除业务机会 | `DELETE /admin/crmbusinesschance` |
| 阶段列表 | `GET /admin/crmbusinesschancephase/list/{chanceId}` |
| 阶段详情 | `GET /admin/crmbusinesschancephase/{phaseId}` |
| 完成阶段 | `PUT /admin/crmbusinesschance/finish` |
| 推进阶段 | `POST /admin/crmbusinesschance/boost` |
| 输单 | `PUT /admin/crmbusinesschance/lose` |
| 赢单 | `PUT /admin/crmbusinesschance/win` |
| 重启 | `PUT /admin/crmbusinesschance/reload` |
| 回退阶段 | `PUT /admin/crmbusinesschance/back` |
| 输单前校验 | `GET /admin/crmbusinesschance/before/lose/{id}` |
| 赢单前校验 | `GET /admin/crmbusinesschance/before/win/{id}` |

### 8.2 竞争对手和决策链

| 操作 | 接口 |
| --- | --- |
| 查询竞争对手 | `GET /admin/crmbusinesschance/competitor/{chanceId}` |
| 新增竞争对手 | `POST /admin/crmbusinesschance/competitor/add` |
| 修改竞争对手 | `PUT /admin/crmbusinesschance/competitor` |
| 删除竞争对手 | `DELETE /admin/crmbusinesschance/competitor` |
| 查询决策链 | `GET /admin/crmassessrelationship/getByChanceId` |
| 更新决策链 | `POST /admin/crmbusinesschance/updateMakingChain` |
| 查询联系人关系表 | `GET /admin/crmassessrelationship/getByChanceIdAndContactsId` |

### 8.3 业务机会依赖字典

| 字段 | 接口 |
| --- | --- |
| 业务机会类型 | `GET /admin/crmbusinesschance/list/enabled/bytablename` |
| 机会来源 | `GET /admin/sys/param/item/list/enabled?paramId=crm_chance_from` |
| 阶段 | `GET /admin/crmbusinesschancephase/list/{chanceId}` 或机会阶段配置 |
| 客户 | `POST /admin/crmcustomer/page` 或 `POST /admin/crmcustomer/upListPermission` |
| 联系人 | `POST /admin/crmcustomercontacts/page` |
| 所有人 | `POST /admin/user/page/check` |

### 8.4 AI 小程序建议能力

| 用户说法 | 后端意图 | 处理方式 |
| --- | --- | --- |
| “给正西智能建一个 ERP 业务机会，预计 6 月结单，金额 50 万” | `create_business_chance` | 解析客户、金额、日期、类型，确认后新增 |
| “查一下正西智能的商机” | `query_business_chance` | 直接查询 |
| “把这个商机推进到下一阶段” | `boost_business_chance` | 确认后执行 |
| “这个商机赢单了” | `win_business_chance` | 先调赢单前校验，确认后执行 |
| “记录竞争对手是某公司” | `add_chance_competitor` | 确认后新增 |

## 9. 跟进记录功能

### 9.1 跟进记录接口

| 操作 | 接口 |
| --- | --- |
| 查询跟进记录 | `POST /admin/crmfollowuprecords/page` |
| 新增跟进记录 | `POST /admin/crmfollowuprecords` |
| 修改跟进记录 | `PUT /admin/crmfollowuprecords` |
| 删除跟进记录 | `DELETE /admin/crmfollowuprecords/delete` |
| 完成跟进 | `PUT /admin/crmfollowuprecords/complete/{id}` |
| 开始跟进 | `PUT /admin/crmfollowuprecords/start/{id}` |
| 跟进详情 | `POST /admin/crmfollowuprecords/getInfoById` |
| 设置提醒 | `POST /admin/crmfollowuprecords/setRemind` |
| 全天提醒选项 | `GET /admin/crmfollowuprecords/allDays` |
| 非全天提醒选项 | `GET /admin/crmfollowuprecords/days` |
| 时间选项 | `GET /admin/crmfollowuprecords/time` |
| 跟进列表 | `POST /admin/crmfollowuprecords/list` |

### 9.2 跟进记录依赖字典

| 字段 | 接口 |
| --- | --- |
| 跟进状态 | `GET /admin/busistate/list/enabled/bytablename?tableName=crm_followup_records` |
| 提醒时间：全天 | `GET /admin/sys/param/item/list/enabled?paramId=crm_remind_time_yes` |
| 提醒时间：非全天 | `GET /admin/sys/param/item/list/enabled?paramId=crm_remind_time_no` |
| 关联类型 | `GET /admin/sys/param/item/list/enabled?paramId=crm_relation_type` |
| 业务类型 | `GET /admin/sys/param/item/list/enabled?paramId=crm_business_type` |
| 地区 | `GET /admin/region/tree` |

### 9.3 AI 小程序建议能力

跟进记录是最适合语音的模块：

| 用户说法 | 后端意图 | 处理方式 |
| --- | --- | --- |
| “今天拜访了正西智能陈总，聊了 ERP 采购计划” | `create_followup_record` | 解析客户/联系人，确认后新增 |
| “查一下正西智能最近跟进” | `query_followup_records` | 直接查询 |
| “提醒我下周三跟进这个客户” | `create_followup_record` 或 `set_followup_remind` | 生成带提醒的跟进 |
| “把这条跟进标记完成” | `complete_followup_record` | 确认后执行 |

## 10. 客户关系与关系图谱

### 10.1 关系接口

| 操作 | 接口 |
| --- | --- |
| 查询关系图谱 | `POST /admin/crmrelation/relation` |
| 新增备注 | `POST /admin/crmrelation/remark/add` |
| 修改备注 | `PUT /admin/crmrelation/remark` |
| 删除备注 | `DELETE /admin/crmrelation/remark` |
| 新增联系人角色 | `POST /admin/crmrelation/contacts/role/add` |
| 修改联系人角色 | `PUT /admin/crmrelation/contacts/role` |
| 删除联系人角色 | `DELETE /admin/crmrelation/contacts/role` |
| 新增联系人关系 | `POST /admin/crmrelation/contacts/relation/add` |
| 修改联系人关系 | `PUT /admin/crmrelation/contacts/relation` |
| 删除联系人关系 | `DELETE /admin/crmrelation/contacts/relation` |
| 查询可关联客户 | `POST /admin/crmcustomer/addRelation` |
| 查询可关联联系人 | `POST /admin/crmcustomercontacts/addRelation` |

### 10.2 AI 小程序建议能力

| 用户说法 | 后端意图 | 处理方式 |
| --- | --- | --- |
| “查一下正西智能的关系图” | `query_relation_graph` | 直接查询并返回图谱数据 |
| “陈总是这个项目的决策人” | `add_contact_role` | 解析联系人/机会/客户，确认后新增 |
| “王总和李总关系一般” | `add_contact_relation` | 解析两名联系人，确认后新增 |
| “给这个客户关系加备注” | `add_relation_remark` | 确认后写入 |

## 11. 线索分组和客户分组

### 11.1 线索分组接口

| 操作 | 接口 |
| --- | --- |
| 查询分组 | `POST /admin/crmgroupleads/list` |
| 新增分组 | `POST /admin/crmgroupleads` |
| 修改分组 | `PUT /admin/crmgroupleads` |
| 删除分组 | `DELETE /admin/crmgroupleads/{id}` |
| 查询可选分组 | `GET /admin/crmgroupleads/queryList` |
| 查询当前用户可用分组 | `GET /admin/crmgroupleads/queryListUser` |
| 分组详情 | `GET /admin/crmgroupleads/{id}` |
| 成员列表 | `POST /admin/crmgroupleads/listMember` |
| 添加成员 | `POST /admin/crmgroupleads/addMember` |
| 删除成员 | `DELETE /admin/crmgroupleads/deleteMember` |
| 设置管理员 | `PUT /admin/crmgroupleads/addManager/{id}` |
| 取消管理员 | `PUT /admin/crmgroupleads/updateManager/{id}` |
| 成员 ID 列表 | `GET /admin/crmgroupleads/listMemberId/{id}` |

### 11.2 客户分组接口

| 操作 | 接口 |
| --- | --- |
| 查询分组 | `POST /admin/crmgroupcustomer/list` |
| 新增分组 | `POST /admin/crmgroupcustomer` |
| 修改分组 | `PUT /admin/crmgroupcustomer` |
| 删除分组 | `DELETE /admin/crmgroupcustomer/{id}` |
| 分组详情 | `GET /admin/crmgroupcustomer/{id}` |
| 成员列表 | `POST /admin/crmgroupcustomer/listMember` |
| 添加成员 | `POST /admin/crmgroupcustomer/addMember` |
| 删除成员 | `DELETE /admin/crmgroupcustomer/deleteMember` |
| 设置管理员 | `PUT /admin/crmgroupcustomer/addManager/{id}` |
| 取消管理员 | `PUT /admin/crmgroupcustomer/updateManager/{id}` |
| 分组树 | `GET /admin/crmgroupcustomer/tree` |
| 查询可选分组 | `GET /admin/crmgroupcustomer/queryList` |
| 查询当前用户可用分组 | `GET /admin/crmgroupcustomer/queryListUser` |
| 成员 ID 列表 | `GET /admin/crmgroupcustomer/listMemberId/{id}` |

## 12. 销售合同与报价

### 12.1 销售合同接口

| 操作 | 接口 |
| --- | --- |
| 查询合同 | `POST /admin/crmsalecontract/page` |
| 新增合同 | `POST /admin/crmsalecontract` |
| 修改合同 | `PUT /admin/crmsalecontract` |
| 合同详情 | `GET /admin/crmsalecontract/{id}` |
| 删除合同 | `DELETE /admin/crmsalecontract` |
| 回滚 | `PUT /admin/crmsalecontract/rollBack/{id}` |
| 签订 | `PUT /admin/crmsalecontract/signed/{id}` |
| 终止 | `PUT /admin/crmsalecontract/termination/{id}` |
| 关闭详情 | `POST /admin/crmsalecontract/close` |
| 合同外部列表 | `GET /admin/crm/contract/list/pageListForOut` |

### 12.2 销售报价单

销售报价单目前定位为 DDP 单据：

| 功能 | routeId | unitId | tableName |
| --- | --- | --- | --- |
| 销售报价单 | `0d3a1a0f32be8da0add0a4ea764edee9` | `d65933362b955b976f7fa71eb4f96059` | `crm_sales_quotation` |

可先支持：

- 查询报价单列表：走 DDP 列表接口。
- 查询报价单详情：走 DDP 详情接口。

暂缓支持：

- 语音新增报价单。
- 修改报价明细。

原因：报价单涉及物料、成本、税额、报价明细、汇总表，字段复杂，需要实际保存抓包确认。

## 13. 市场活动、销售看板和辅助查询

| 功能 | 接口 |
| --- | --- |
| 当前所有人市场活动 | `GET /admin/crmmarketingactivity/getByOwnerId` |
| 市场活动外部列表 | `GET /admin/crmmarketingactivity/pageListForOut` |
| CRM 跟进计划 | `GET /admin/crmfollow/page` |
| CRM 引导/线索外部列表 | `GET /admin/crmguide/pageList` |
| 客户外部列表 | `GET /admin/crm/custom/listbypageList` |
| 业务外部列表 | `GET /admin/crm/business/getList` |
| 合同外部列表 | `GET /admin/crm/contract/list/pageListForOut` |
| 售后合同外部列表 | `GET /admin/crmaftersalescontract/pageList` |

这些接口适合用于：

- 首页统计。
- AI 查询客户相关动态。
- 线索来源为“市场活动”时匹配活动。
- 业务机会和跟进记录补充上下文。

## 14. 基础资料和配置类功能

这些功能多数是 DDP 配置化页面，建议小程序先支持“查询”，暂不支持语音写入：

| 功能 | tableName | 接入建议 |
| --- | --- | --- |
| 竞争对手 | `crm_competitor` | 查询、选择候选 |
| 解决方案模版 | `crm_solution_template` | 查询、选择候选 |
| 定价规则 | `crm_price_rule` | 查询 |
| 定价维度 | `crm_price_dimension` | 查询 |
| 产品价目表 | `crm_product_price` | 查询 |
| 信用等级 | `crm_credit_level` | 查询、作为客户字段字典 |
| 销售地区 | `crm_sales_region` | 查询、作为客户字段候选 |
| 机会阶段 | `crm_chance_phase` | 查询、作为业务机会阶段候选 |
| 评估标准 | `crm_evaluation_criteria` | 查询 |
| 评估指标 | `crm_evaluation_indicator` | 查询 |
| 指标类别 | `crm_indicator_category` | 查询 |
| 信用评估 | `crm_credit_rating` | 查询 |
| 客户关系评估 | `crm_assess_relationship` | 查询、业务机会决策链可能依赖 |
| 目标 | `crm_target` | 查询 |
| 目标变更 | `crm_target_change` | 查询 |
| 目标规则 | `crm_target_rule` | 查询 |
| 目标汇总分析表 | `crm_target_summary` | 查询统计 |
| 周报月报 | `crm_week_month_report` | 查询、后续可做语音生成草稿 |

## 15. 小程序语音功能分级建议

### 第一批：最适合语音，优先开发

| 功能 | 原因 |
| --- | --- |
| 新增线索 | 字段可抽取，已接入基础 workflow |
| 新增跟进记录 | 销售最常用，语音天然适合 |
| 查询客户 | 查询类无需确认，体验好 |
| 查询联系人 | 查询类无需确认 |
| 查询业务机会 | 查询类无需确认 |
| 新增联系人 | 字段少，但需要客户解析 |
| 新增业务机会 | 商机字段清晰，但客户和金额日期必须确认 |

### 第二批：可做，但需要强确认

| 功能 | 原因 |
| --- | --- |
| 修改客户 | 会影响主数据 |
| 修改联系人 | 需要解析目标联系人 |
| 转移所有人 | 涉及权限和归属 |
| 分配/领取/退回/废弃 | 状态变更必须确认 |
| 赢单/输单/推进阶段 | 对业务流程影响大 |
| 添加客户关系/联系人角色 | 需要多实体解析 |

### 第三批：建议先只查询

| 功能 | 原因 |
| --- | --- |
| 销售报价单 | 明细复杂，需专门设计 |
| 销售合同 | 法务/财务风险高 |
| 目标、目标变更 | 影响考核 |
| 定价规则、折扣权限 | 风险高 |
| 基础资料配置 | 应由管理员操作 |

## 16. 后端函数设计

建议每个业务能力都拆为 `prepare` 和 `confirm`：

```text
prepare_create_lead_pool(...)
confirm_create_lead_pool(workflowId, idempotencyKey)

prepare_create_contact(...)
confirm_create_contact(workflowId, idempotencyKey)

prepare_create_business_chance(...)
confirm_create_business_chance(workflowId, idempotencyKey)

prepare_create_followup_record(...)
confirm_create_followup_record(workflowId, idempotencyKey)
```

查询类直接执行：

```text
query_customers(...)
query_contacts(...)
query_leads(...)
query_business_chances(...)
query_followup_records(...)
query_relation_graph(...)
```

解析类函数：

```text
resolve_customer(name, phone=None, owner_scope=None, org_scope=None)
resolve_contact(name, customer_name=None, phone=None)
resolve_user(name_or_phone)
resolve_lead(name=None, company=None, phone=None)
resolve_business_chance(name=None, customer_name=None)
resolve_dict_option(metadata_key, text)
```

## 17. workflow 状态管理

每个用户需要隔离 workflow：

```json
{
  "userId": "当前登录用户 ID",
  "sessionId": "小程序会话 ID",
  "workflowId": "当前操作 ID",
  "intent": "create_lead_pool",
  "status": "draft",
  "target": {
    "customerId": null,
    "contactId": null,
    "leadId": null,
    "chanceId": null
  },
  "draft": {},
  "missingFields": [],
  "metadataVersion": "2026-05-12T10:00:00+08:00"
}
```

必须支持：

- “取消当前操作”：清空当前 workflow。
- “重新来”：废弃当前草稿并新建 workflow。
- 新意图打断旧意图：提示用户是否放弃当前草稿。
- 重复提交防护：`workflowId + idempotencyKey`。
- 元数据版本校验：提交时后端重新校验选项 ID。

## 18. 待二次抓包确认项

以下内容目前已有路由/组件/通用接口线索，但还需要实际点击保存或打开详情页确认完整请求体：

| 功能 | 待确认内容 |
| --- | --- |
| 客户新增完整字段 | 虽已确认 `POST /admin/crmcustomer/add`，但必填规则和部分选项字段需继续枚举 |
| 销售报价单新增 | 明细、物料、税率、报价汇总字段复杂，需要专门抓包 |
| 销售合同新增 | 合同明细、审批、状态按钮需要专门抓包 |
| 目标/目标变更 | DDP 表单字段复杂，建议先查询 |
| 客户关系评估 | 与业务机会决策链关系需继续确认 |
| 阶段配置 | 前端是自定义页面，需要继续定位接口 |

## 19. 下一步开发建议

建议按这个顺序开发：

1. 重构 Python 后端 `JavaCrmClient`：统一 token、headers、日志、错误处理。
2. 做 `CrmMetadataService`：统一缓存字典、DDP 元数据、用户默认值。
3. 完善新增线索池：默认公海、默认部门、默认组织、默认所有人。
4. 接入查询类：客户、线索、联系人、业务机会、跟进记录。
5. 接入新增跟进记录。
6. 接入新增联系人。
7. 接入新增业务机会。
8. 再做修改、转移、废弃、推进阶段等高风险写操作。

