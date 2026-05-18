# CRM 查询线索/客户/联系人接口梳理

> 基于 `http://192.168.10.62:602/` 的前端打包文件、DDP 列表配置和已抓取的只读接口信息整理。本文只记录查询类接口，不包含 token、cookie 等鉴权信息，也不调用新增、修改、删除接口。

## 零、接口速查

### 查询线索

- 线索公海池分页：`POST http://192.168.10.62:602/admin/crmleadspool/poolPage`
- 线索列表分页：`POST http://192.168.10.62:602/admin/crmleadspool/page`
- 按公司查询线索：`POST http://192.168.10.62:602/admin/crmleadspool/companyPage`
- 按公司查询公海线索：`POST http://192.168.10.62:602/admin/crmleadspool/companyPoolPage`
- 线索公海/分组树：`GET http://192.168.10.62:602/admin/crmleadspool/managerTree`
- 页面原始 DDP 列表查询：`POST http://192.168.10.62:602/admin/ui/list/data/page?size=50&current=1`

### 查询客户

- 客户列表分页：`POST http://192.168.10.62:602/admin/crmcustomer/page`
- 权限客户/客户选择分页：`POST http://192.168.10.62:602/admin/crmcustomer/upListPermission`
- 可选上级客户分页：`POST http://192.168.10.62:602/admin/crmcustomer/upList`
- 客户分类树：`POST http://192.168.10.62:602/admin/syscustomercategory/list/tree`
- 所属公海/客户分组：`GET http://192.168.10.62:602/admin/crmgroupcustomer/queryListUser`
- 页面原始 DDP 列表查询：`POST http://192.168.10.62:602/admin/ui/list/data/page?size=50&current=1`

### 查询联系人

- 联系人列表分页：`POST http://192.168.10.62:602/admin/crmcustomercontacts/page`
- 联系人候选列表：`GET http://192.168.10.62:602/admin/crmcustomercontacts/queryList`
- 联系人类型：`GET http://192.168.10.62:602/admin/sysbusitype/list/authtype/bytablename?tableName=sys_customer_contacts`
- 页面原始 DDP 列表查询：`POST http://192.168.10.62:602/admin/ui/list/data/page?size=50&current=1`

## 一、两种查询方式

### 1. 业务分页接口

业务接口是前端模块里直接封装的接口，适合二开或脚本查询使用。分页通常放在 `page` 对象中，筛选字段直接平铺到 body 上。

通用 Body 结构：

```json
{
  "page": {
    "current": 1,
    "size": 10
  },
  "name": "关键字",
  "state": ["2"]
}
```

说明：

- `current`：当前页，从 `1` 开始。
- `size`：每页数量。
- 其他字段：前端通常直接透传对象给后端，字段名一般和实体字段/列表字段一致。
- 字典、分类、类型、人员、部门、地区等字段一般传 `id`，不是显示名称。

### 2. 页面 DDP 原始查询接口

网页列表页实际还有一套通用 DDP 查询接口：

- 接口：`POST http://192.168.10.62:602/admin/ui/list/data/page?size={size}&current={current}`
- Content-Type：`application/json`

通用 Body 结构：

```json
{
  "bindFuncId": "页面表格 dataSource",
  "listId": "列表视图ID",
  "elementId": "表格 elementId",
  "filterId": "",
  "orderItemList": [],
  "sortQuery": [
    {
      "sortFieldId": "字段ID",
      "sort": 0
    }
  ],
  "queryCondition": [
    {
      "columnName": "字段名",
      "columnId": "列ID",
      "fieldId": "字段ID",
      "isRefer": 0,
      "no": 1,
      "primaryColumnName": "字段名",
      "op": "LIKE",
      "value": "查询值",
      "valueName": "",
      "options": [],
      "normalSearch": true
    }
  ],
  "primaryFormula": 0
}
```

常见 `op` 规则：

- 文本模糊查：`LIKE`
- 单值精确查：`EQ`
- 多选查：`IN`
- 日期/数字范围：`GELE`
- 范围值格式：`开始值{gele}结束值`，例如 `2026-05-01 00:00:00{gele}2026-05-15 23:59:59`

排序规则：

- `sort: 0`：升序。
- `sort: 1`：降序。

## 二、查询线索

### 1. 线索分页接口

- 线索公海池分页：`POST http://192.168.10.62:602/admin/crmleadspool/poolPage`
- 线索列表分页：`POST http://192.168.10.62:602/admin/crmleadspool/page`
- 按公司查询线索：`POST http://192.168.10.62:602/admin/crmleadspool/companyPage`
- 按公司查询公海线索：`POST http://192.168.10.62:602/admin/crmleadspool/companyPoolPage`

前端封装来源：

- `getPoolPage(e)` -> `/crmleadspool/poolPage`
- `getListPage(e)` -> `/crmleadspool/page`
- `byCompany(e)` -> `/crmleadspool/companyPage`
- `poolByCompany(e)` -> `/crmleadspool/companyPoolPage`

常用查询参数：

| 参数 | 含义 | 说明 |
| --- | --- | --- |
| `page.current` | 当前页 | 从 `1` 开始 |
| `page.size` | 每页数量 | 例如 `10`、`50` |
| `leadsTitle` | 线索标题 | 支持按标题关键字查 |
| `name` | 姓名 | 线索联系人姓名 |
| `company` | 公司名称 | 可用于公司关键字查询 |
| `theirPool` / `their_pool` | 所属公海/线索池 | 线索池 ID，页面树字段是 `their_pool` |
| `business` | 行业 | 字典值来自 `industry` |
| `classification` | 分级 | 字典值来自 `poten_cust_class` |
| `owner` | 所有人 | 用户 ID |
| `leadsTheirGroup` | 所属公海显示字段 | DDP 列表字段 |
| `leadsOrg` | 线索所属部门/组织 | 组织或部门 ID |
| `source` | 线索来源 | 字典值来自 `thread_origin` |
| `level` | 线索等级 | 字典值来自 `crm_leads_level` |
| `busiType` | 业务类别 | 字典值来自 `crm_leads_busi_type` |
| `busiLine` | 业务线 | 字典值来自 `crm_leads_busi_line` |
| `type` | 线索类型 | 来自业务类型接口 |
| `state` | 状态 | 通常传状态 ID 或 ID 数组 |
| `auditState` | 审批状态 | 通常传审批状态 ID 或 ID 数组 |
| `isRepetition` | 是否重复 | 重复标识 |
| `createTime` | 创建时间 | DDP 范围查询用 `{gele}` |
| `templateCode` | 模板/视图标识 | 前端部分查询会带 `ALL` |
| `isHasDataPermissions` | 数据权限标识 | 前端查询可能会带 `1` |

示例 Body：

```json
{
  "page": {
    "current": 1,
    "size": 10
  },
  "leadsTitle": "报价",
  "name": "张三",
  "company": "智能科技",
  "theirPool": "线索池ID",
  "business": "行业ID",
  "classification": "分级ID",
  "owner": "所有人ID",
  "source": "线索来源ID",
  "level": "线索等级ID",
  "busiType": "业务类别ID",
  "busiLine": "业务线ID",
  "state": ["状态ID"],
  "auditState": ["审批状态ID"],
  "isHasDataPermissions": 1,
  "templateCode": "ALL"
}
```

### 2. 线索页面 DDP 查询信息

线索公海池列表页配置：

| 配置项 | 值 |
| --- | --- |
| 页面配置 | `GET http://192.168.10.62:602/admin/ui/list/published/list/2f955c61fbb8d2e8c92c4bd4e24e00e0?routeId=1042383393393975296` |
| routeId | `1042383393393975296` |
| unitId | `2f955c61fbb8d2e8c92c4bd4e24e00e0` |
| tableName | `crm_leads_pool` |
| listId | `1042383536604291072` |
| uiId | `1042383393284923392` |
| bindFuncId | `52c3d101ce6af07ce990118851dda059` |
| elementId | `4339102451b74b4db2fc994d7f064f12` |
| pageSize | `50` |
| 树筛选字段 | `their_pool` |
| 树接口 | `GET http://192.168.10.62:602/admin/crmleadspool/managerTree` |

表格右上普通搜索字段：

- `leadsTitle`：线索标题
- `name`：姓名
- `company`：公司名称

常见高级筛选/排序字段：

- `leadsTitle`
- `type`
- `name`
- `company`
- `business`
- `classification`
- `owner`
- `leadsTheirGroup`
- `leadsOrg`
- `source`
- `level`
- `busiType`
- `busiLine`
- `state`
- `auditState`
- `isRepetition`
- `createTime`

DDP 按公司名称查询示例：

```json
{
  "bindFuncId": "52c3d101ce6af07ce990118851dda059",
  "listId": "1042383536604291072",
  "elementId": "4339102451b74b4db2fc994d7f064f12",
  "filterId": "",
  "orderItemList": [],
  "sortQuery": [],
  "primaryFormula": 0,
  "queryCondition": [
    {
      "columnName": "company",
      "columnId": "8a11a88de6b44f5890001e7475e6f7ad",
      "fieldId": "60aa03051bddb2c29463e30842776d29",
      "isRefer": 0,
      "no": 1,
      "primaryColumnName": "company",
      "op": "LIKE",
      "value": "智能科技",
      "valueName": "",
      "options": [],
      "normalSearch": true
    }
  ]
}
```

DDP 按所属公海树节点查询示例：

```json
{
  "bindFuncId": "52c3d101ce6af07ce990118851dda059",
  "listId": "1042383536604291072",
  "elementId": "4339102451b74b4db2fc994d7f064f12",
  "filterId": "",
  "orderItemList": [],
  "sortQuery": [],
  "primaryFormula": 0,
  "their_pool": "线索池ID",
  "queryCondition": [
    {
      "columnName": "their_pool",
      "primaryColumnName": "their_pool",
      "op": "EQ",
      "value": "线索池ID",
      "valueName": "线索池名称",
      "options": [],
      "normalSearch": false
    }
  ]
}
```

## 三、查询客户

### 1. 客户分页接口

- 客户列表分页：`POST http://192.168.10.62:602/admin/crmcustomer/page`
- 权限客户/客户选择分页：`POST http://192.168.10.62:602/admin/crmcustomer/upListPermission`
- 可选上级客户分页：`POST http://192.168.10.62:602/admin/crmcustomer/upList`

前端封装来源：

- `getListPage({ size, current, ...n })` -> `/crmcustomer/page`，Body 为 `{ "page": { "current": current, "size": size }, ...n }`
- `getPermissionListPage({ size, current, ...n })` -> `/crmcustomer/upListPermission`，Body 为 `{ "page": { "current": current, "size": size }, ...n }`
- `getAllCustomerListPage({ size, current, ...n })` -> `/crmcustomer/upList`，Body 为 `{ "page": { "current": current, "size": size }, ...n }`

常用查询参数：

| 参数 | 含义 | 说明 |
| --- | --- | --- |
| `page.current` | 当前页 | 从 `1` 开始 |
| `page.size` | 每页数量 | 例如 `10`、`50` |
| `current` | 当前页 | 某些选择接口也接受平铺分页 |
| `size` | 每页数量 | 某些选择接口也接受平铺分页 |
| `keyword` | 通用关键字 | 客户选择接口常用 |
| `uniqueCode` | 客户编号 | 普通搜索字段 |
| `name` | 客户名称 | 普通搜索字段 |
| `type` / `customerType` | 客户类型 | 来自客户类型接口 |
| `categoryId` | 客户分类 | 客户分类树节点 ID |
| `industry` | 行业 | 字典值来自 `industry` |
| `property` | 客户性质 | 字典值来自 `customer_prop` |
| `customerLevel` | 客户级别 | 字典值来自 `crm_customer_level` |
| `customerArea` | 客户区域 | 字典值来自 `customer_area` |
| `positioning` | 客户定位 | 字典值来自 `customer_positioning` |
| `owner` / `userId` | 所有人 | 用户 ID |
| `deptId` | 所属部门 | 部门 ID |
| `customerOrg` / `orgId` | 客户所属组织 | 组织 ID |
| `groupCustomerId` | 所属公海/客户分组 | 客户分组 ID |
| `state` | 状态 | 通常传状态 ID 或 ID 数组 |
| `auditState` | 审批状态 | 通常传审批状态 ID 或 ID 数组 |
| `createTime` | 创建时间 | DDP 范围查询用 `{gele}` |
| `dataPermission` | 数据权限 | 客户选择类接口可能使用 |

客户列表分页 Body 示例：

```json
{
  "page": {
    "current": 1,
    "size": 10
  },
  "name": "正西智能",
  "uniqueCode": "KH2026",
  "type": "客户类型ID",
  "industry": "行业ID",
  "property": "客户性质ID",
  "customerLevel": "客户级别ID",
  "customerArea": "客户区域ID",
  "categoryId": "客户分类ID",
  "state": ["状态ID"],
  "auditState": ["审批状态ID"],
  "userId": "所有人ID",
  "deptId": "部门ID",
  "groupCustomerId": "客户公海/分组ID"
}
```

客户选择分页 Body 示例：

```json
{
  "page": {
    "current": 1,
    "size": 10
  },
  "keyword": "正西",
  "customerType": "客户类型ID",
  "categoryId": "客户分类ID",
  "orgId": "组织ID",
  "dataPermission": "权限标识"
}
```

### 2. 客户页面 DDP 查询信息

客户列表页配置：

| 配置项 | 值 |
| --- | --- |
| 页面配置 | `GET http://192.168.10.62:602/admin/ui/list/published/list/2b10e13f656d0c0d1e066e2c34673d7a?routeId=1048631955847577600` |
| routeId | `1048631955847577600` |
| unitId | `2b10e13f656d0c0d1e066e2c34673d7a` |
| tableName | `sys_customer` |
| listId | `1048632994730541056` |
| uiId | `1048631955809828864` |
| bindFuncId | `0fcedf3bf6f899a3bec8dd1b5ed3b47c` |
| elementId | `27caad1a5fd14ab8a99468414fd7698e` |
| pageSize | `50` |
| 树筛选字段 | `category_id` |

表格右上普通搜索字段：

- `uniqueCode`：客户编号
- `name`：客户名称

常见高级筛选/排序字段：

- `uniqueCode`
- `name`
- `owner`
- `groupCustomerId`
- `customerOrg`
- `type`
- `categoryId`
- `industry`
- `property`
- `customerLevel`
- `customerArea`
- `state`
- `auditState`
- `createTime`

DDP 按客户名称查询示例：

```json
{
  "bindFuncId": "0fcedf3bf6f899a3bec8dd1b5ed3b47c",
  "listId": "1048632994730541056",
  "elementId": "27caad1a5fd14ab8a99468414fd7698e",
  "filterId": "",
  "orderItemList": [],
  "sortQuery": [
    {
      "sortFieldId": "d0b4b6aaaf0db874c13f50a34bc65134",
      "sort": 1
    }
  ],
  "primaryFormula": 0,
  "queryCondition": [
    {
      "columnName": "name",
      "columnId": "fb2bf02060a04dafa166318079ffa689",
      "fieldId": "939c9a405804998cc15692c3131766ac",
      "isRefer": 0,
      "no": 1,
      "primaryColumnName": "name",
      "op": "LIKE",
      "value": "正西智能",
      "valueName": "",
      "options": [],
      "normalSearch": true
    }
  ]
}
```

DDP 按客户分类查询示例：

```json
{
  "bindFuncId": "0fcedf3bf6f899a3bec8dd1b5ed3b47c",
  "listId": "1048632994730541056",
  "elementId": "27caad1a5fd14ab8a99468414fd7698e",
  "filterId": "",
  "orderItemList": [],
  "sortQuery": [],
  "primaryFormula": 0,
  "category_id": "客户分类ID",
  "queryCondition": [
    {
      "columnName": "category_id",
      "primaryColumnName": "category_id",
      "op": "EQ",
      "value": "客户分类ID",
      "valueName": "分类名称",
      "options": [],
      "normalSearch": false
    }
  ]
}
```

## 四、查询联系人

### 1. 联系人分页接口

- 联系人列表分页：`POST http://192.168.10.62:602/admin/crmcustomercontacts/page`
- 联系人候选列表：`GET http://192.168.10.62:602/admin/crmcustomercontacts/queryList`

前端封装来源：

- `getPage(e)` -> `/crmcustomercontacts/page`
- `getListPage({ size, current, ...n })` -> `/crmcustomercontacts/page`，Body 为 `{ "page": { "current": current, "size": size }, "size": size, "current": current, ...n }`
- `getList(e)` -> `/crmcustomercontacts/queryList`

常用查询参数：

| 参数 | 含义 | 说明 |
| --- | --- | --- |
| `page.current` | 当前页 | 从 `1` 开始 |
| `page.size` | 每页数量 | 例如 `10`、`50` |
| `current` | 当前页 | 联系人前端封装会同时平铺 |
| `size` | 每页数量 | 联系人前端封装会同时平铺 |
| `keyword` | 通用关键字 | 候选列表可能使用 |
| `uniqueCode` | 联系人编号 | 普通搜索字段 |
| `name` | 联系人姓名 | 普通搜索字段 |
| `customerId` | 所属客户 | 普通搜索字段，可传客户 ID |
| `cellphoneNo` | 手机号 | 普通搜索字段 |
| `telephone` | 电话 | 普通搜索字段 |
| `emailAddr` | 邮箱 | 普通搜索字段 |
| `type` | 联系人类型 | 来自联系人类型接口 |
| `owner` | 所有人 | 用户 ID |
| `deptId` | 联系人所属部门 | 部门 ID |
| `orgId` / `contactOrgId` | 联系人所属组织 | 组织 ID |
| `position` | 职位 | 文本或职位字段值 |
| `title` | 称谓 | 字典值来自 `crm_thread_followup_title` |
| `latestFollowupTime` | 最近跟进时间 | DDP 范围查询用 `{gele}` |
| `latestFollowupPerson` | 最近跟进人 | 用户 ID |
| `state` | 状态 | 通常传状态 ID 或 ID 数组 |
| `auditState` | 审批状态 | 通常传审批状态 ID 或 ID 数组 |
| `createTime` | 创建时间 | DDP 范围查询用 `{gele}` |

联系人列表分页 Body 示例：

```json
{
  "page": {
    "current": 1,
    "size": 10
  },
  "current": 1,
  "size": 10,
  "name": "李四",
  "customerId": "客户ID",
  "cellphoneNo": "138",
  "telephone": "028",
  "emailAddr": "example@test.com",
  "type": "联系人类型ID",
  "owner": "所有人ID",
  "deptId": "部门ID",
  "state": ["状态ID"],
  "auditState": ["审批状态ID"]
}
```

联系人候选列表 Query 示例：

```text
GET http://192.168.10.62:602/admin/crmcustomercontacts/queryList?keyword=李四&customerId=客户ID
```

### 2. 联系人页面 DDP 查询信息

联系人列表页配置：

| 配置项 | 值 |
| --- | --- |
| 页面配置 | `GET http://192.168.10.62:602/admin/ui/list/published/list/373f33c04e83315738bfb64829efb3a6?routeId=1051146075685240832` |
| routeId | `1051146075685240832` |
| unitId | `373f33c04e83315738bfb64829efb3a6` |
| tableName | `sys_customer_contacts` |
| listId | `1051146182975537152` |
| uiId | `1051146075664269312` |
| bindFuncId | `373f33c04e83315738bfb64829efb3a6` |
| elementId | `7f7a85999aaa4050b8fc1880ae4ebd28` |
| pageSize | `50` |
| 数据权限 | `isDataPermission=true` |

表格右上普通搜索字段：

- `uniqueCode`：联系人编号
- `name`：联系人姓名
- `customerId`：客户
- `cellphoneNo`：手机号
- `telephone`：电话
- `emailAddr`：邮箱

常见高级筛选/排序字段：

- `uniqueCode`
- `name`
- `type`
- `customerId`
- `owner`
- `repetitionIcon`
- `deptId`
- `orgId`
- `latestFollowupTime`
- `latestFollowupPerson`
- `position`
- `title`
- `cellphoneNo`
- `telephone`
- `emailAddr`
- `state`
- `auditState`
- `createTime`

DDP 按手机号查询示例：

```json
{
  "bindFuncId": "373f33c04e83315738bfb64829efb3a6",
  "listId": "1051146182975537152",
  "elementId": "7f7a85999aaa4050b8fc1880ae4ebd28",
  "filterId": "",
  "orderItemList": [],
  "sortQuery": [],
  "primaryFormula": 0,
  "queryCondition": [
    {
      "columnName": "cellphoneNo",
      "columnId": "6a5433c799ed4b118e20a33628130f41",
      "fieldId": "65b083d14c0769f50844113f183d05d0",
      "isRefer": 0,
      "no": 1,
      "primaryColumnName": "cellphoneNo",
      "op": "LIKE",
      "value": "138",
      "valueName": "",
      "options": [],
      "normalSearch": true
    }
  ]
}
```

DDP 按所属客户查询示例：

```json
{
  "bindFuncId": "373f33c04e83315738bfb64829efb3a6",
  "listId": "1051146182975537152",
  "elementId": "7f7a85999aaa4050b8fc1880ae4ebd28",
  "filterId": "",
  "orderItemList": [],
  "sortQuery": [],
  "primaryFormula": 0,
  "queryCondition": [
    {
      "columnName": "customerId",
      "primaryColumnName": "customerId",
      "op": "EQ",
      "value": "客户ID",
      "valueName": "客户名称",
      "options": [],
      "normalSearch": true
    }
  ]
}
```

## 五、辅助候选和字典接口

### 通用

- 当前登录人：`GET http://192.168.10.62:602/admin/user/info`
- 用户分页/所有人选择：`POST http://192.168.10.62:602/admin/user/page/check`
- 部门/组织分页：`POST http://192.168.10.62:602/admin/org/list/page`
- 地区树：`GET http://192.168.10.62:602/admin/region/tree`

### 线索相关

- 线索公海/分组树：`GET http://192.168.10.62:602/admin/crmleadspool/managerTree`
- 行业：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=industry`
- 分级：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=poten_cust_class`
- 线索来源：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=thread_origin`
- 市场活动类型：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=crm_leads_market_activity_type`
- 网络渠道：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=crm_leads_online_channel`
- 线索等级：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=crm_leads_level`
- 业务类别：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=crm_leads_busi_type`
- 业务线：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=crm_leads_busi_line`
- 线索类型：`GET http://192.168.10.62:602/admin/sysbusitype/list/authtype/bytablename?busiUnitId=2f955c61fbb8d2e8c92c4bd4e24e00e0`

### 客户相关

- 所属公海/客户分组：`GET http://192.168.10.62:602/admin/crmgroupcustomer/queryListUser`
- 客户分类树：`POST http://192.168.10.62:602/admin/syscustomercategory/list/tree`
  - Body：`{"isEnabled":1}`
- 客户类型：`GET http://192.168.10.62:602/admin/sysbusitype/list/authtype/bytablename?busiUnitId=2b10e13f656d0c0d1e066e2c34673d7a`
- 行业：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=industry`
- 客户性质：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=customer_prop`
- 客户级别：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=crm_customer_level`
- 客户区域：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=customer_area`
- 客户定位：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=customer_positioning`
- 客户选择：`POST http://192.168.10.62:602/admin/crmcustomer/upListPermission`
- 上级客户选择：`POST http://192.168.10.62:602/admin/crmcustomer/upList`

### 联系人相关

- 联系人业务单元 ID：`GET http://192.168.10.62:602/admin/sys/busi/func/getUnitId/bytablename?tableName=sys_customer_contacts`
- 联系人类型：`GET http://192.168.10.62:602/admin/sysbusitype/list/authtype/bytablename?tableName=sys_customer_contacts`
- 称谓：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=crm_thread_followup_title`
- 企业组织角色：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=crm_org_role`
- 学历：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=crm_education`
- 婚姻状况：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=crm_marriage`
- 客户选择：`POST http://192.168.10.62:602/admin/crmcustomer/upListPermission`

## 六、容易混淆的地方

- 如果只是二开或脚本查询，优先使用业务分页接口，例如 `/admin/crmcustomer/page`、`/admin/crmcustomercontacts/page`、`/admin/crmleadspool/page`。
- 如果要完全复刻网页列表筛选，使用 `/admin/ui/list/data/page`，并按对应页面的 `bindFuncId`、`listId`、`elementId`、`queryCondition` 传参。
- 页面普通搜索字段不是所有字段。线索普通搜索主要是 `leadsTitle/name/company`，客户是 `uniqueCode/name`，联系人是 `uniqueCode/name/customerId/cellphoneNo/telephone/emailAddr`。
- 字典、分类、类型、人员、部门、地区通常传 ID；显示名称只用于 `valueName` 或前端展示。
- 日期范围、数字范围在 DDP 中使用 `GELE`，值用 `{gele}` 拼接。
- 联系人 DDP 列表开启了数据权限，页面原始请求可能额外带加密权限字段 `delpirectorike`。这个值由前端运行时生成，不建议手写；需要稳定查询时优先使用业务分页接口。

