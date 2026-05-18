# CRM 新增客户/新增联系人接口梳理

> 基于 `http://192.168.10.62:602/`，账号 `dengyuan` 只用于读取页面配置和接口响应。本文不包含 token、Cookie 等鉴权凭据。

## 零、接口速查

### 新增客户

- 客户列表页配置：`GET http://192.168.10.62:602/admin/ui/list/published/list/2b10e13f656d0c0d1e066e2c34673d7a?routeId=1048631955847577600`
- 客户列表数据：`POST http://192.168.10.62:602/admin/ui/list/data/page?size=50&current=1`
- 客户类型：`GET http://192.168.10.62:602/admin/sysbusitype/list/authtype/bytablename?busiUnitId=2b10e13f656d0c0d1e066e2c34673d7a`
- 客户区域：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=customer_area`
- 行业：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=industry`
- 客户性质：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=customer_prop`
- 客户级别：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=crm_customer_level`
- 客户定位：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=customer_positioning`
- 客户分类树：`POST http://192.168.10.62:602/admin/syscustomercategory/list/tree`
- 上级客户：`POST http://192.168.10.62:602/admin/crmcustomer/upList`
- 所属公海/客户分组：`GET http://192.168.10.62:602/admin/crmgroupcustomer/queryListUser`
- 所有人：`POST http://192.168.10.62:602/admin/user/page/check`
- 客户所属部门/组织：`POST http://192.168.10.62:602/admin/org/list/page`
- 客户所属销售组织：`POST http://192.168.10.62:602/admin/saleorg/page`
- 客户编码规则：`GET http://192.168.10.62:602/admin/sysCode/info/bytablename?tableName=sys_customer&busiTypeId={客户类型ID}`
- 地区：`GET http://192.168.10.62:602/admin/region/tree`
- 新增客户保存：`POST http://192.168.10.62:602/admin/crmcustomer/add`

新增客户前端必填字段：`type`、`customerArea`、`name`、`categoryId`、`industry`、`property`、`positioning`、`customerRating`、`groupCustomerId`、`deptId`、`customerOrg`。其中 `uniformCreditCode` 在客户类型为指定公司类型时前端会校验必填，`uniqueCode` 是否必填取决于编码规则接口。

### 新增联系人

- 联系人列表页配置：`GET http://192.168.10.62:602/admin/ui/list/published/list/373f33c04e83315738bfb64829efb3a6?routeId=1051146075685240832`
- 联系人列表数据：`POST http://192.168.10.62:602/admin/ui/list/data/page?size=50&current=1`
- 联系人业务单元 ID：`GET http://192.168.10.62:602/admin/sys/busi/func/getUnitId/bytablename?tableName=sys_customer_contacts`
- 联系人类型：`GET http://192.168.10.62:602/admin/sysbusitype/list/authtype/bytablename?tableName=sys_customer_contacts`
- 企业组织角色：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=crm_org_role`
- 称谓：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=crm_thread_followup_title`
- 学历：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=crm_education`
- 婚姻状况：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=crm_marriage`
- 客户选择：`POST http://192.168.10.62:602/admin/crmcustomer/upListPermission`
- 所有人：`POST http://192.168.10.62:602/admin/user/page/check`
- 联系人所属部门/组织：`POST http://192.168.10.62:602/admin/org/list/page`
- 联系人编码规则：`GET http://192.168.10.62:602/admin/sysCode/info/bytablename?tableName=sys_customer_contacts&busiTypeId={联系人类型ID}`
- 地区：`GET http://192.168.10.62:602/admin/region/tree`
- 名片扫描：`POST http://192.168.10.62:602/admin/baidu/businessCard`
- 新增联系人保存：`POST http://192.168.10.62:602/admin/crmcustomercontacts`

新增联系人前端必填字段：`type`、`name`、`companyOrgRole`、`customerId`、`cellphoneNo`、`owner`、`deptId`、`contactOrgId`。其中 `uniqueCode` 是否必填取决于编码规则接口。

## 一、通用登录与页面配置

- 登录接口：`POST http://192.168.10.62:602/auth/oauth2/token`
  - Header：
    - `Authorization: Basic ...`
    - `Login-Client: psw-pc`
  - Query 参数：
    - `username`: 用户名，例如 `dengyuan`
    - `password`: 前端 AES/CBC/ZeroPadding 加密后的密码
    - `grant_type`: `password`
    - `scope`: `server`
    - `adminPrefix`: `/admin`
    - `noVerifyCode`: `false`

- 当前登录人信息：`GET http://192.168.10.62:602/admin/user/info`
  - 用途：新增客户/联系人默认带出所有人、部门、组织等字段。
  - 关键返回字段：
    - `data.sysUser.id`
    - `data.sysUser.identityName`
    - `data.sysUser.deptId`
    - `data.sysUser.deptName`
    - `data.orgInfo.orgId`
    - `data.orgInfo.orgName`

- 客户列表页面配置：`GET http://192.168.10.62:602/admin/ui/list/published/list/2b10e13f656d0c0d1e066e2c34673d7a?routeId=1048631955847577600`
  - 页面路由：`/ddp/list?routeId=1048631955847577600&name=客户列表&keepAlive=1&layoutType=0&uiId=1048631955809828864&busiUnitId=2b10e13f656d0c0d1e066e2c34673d7a&busiUnitName=客户信息`
  - 新建按钮打开前端组件：`views/crm/customerNew/add`

- 联系人列表页面配置：`GET http://192.168.10.62:602/admin/ui/list/published/list/373f33c04e83315738bfb64829efb3a6?routeId=1051146075685240832`
  - 页面路由：`/ddp/list?routeId=1051146075685240832&name=联系人列表&keepAlive=1&layoutType=0&uiId=1051146075664269312&busiUnitId=373f33c04e83315738bfb64829efb3a6&busiUnitName=联系人`
  - 新建按钮打开前端组件：`views/crm/contactsNew/add`

## 二、新增客户

### 1. 新增客户保存接口

- 新增客户：`POST http://192.168.10.62:602/admin/crmcustomer/add`
- Content-Type：`application/json`
- 前端调用：`customerApi.addCustomer(form)`

### 2. 新增客户需要加载的接口

- 客户类型：`GET http://192.168.10.62:602/admin/sysbusitype/list/authtype/bytablename?busiUnitId=2b10e13f656d0c0d1e066e2c34673d7a`
- 客户区域：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=customer_area`
- 行业：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=industry`
- 客户性质：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=customer_prop`
- 客户级别：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=crm_customer_level`
- 客户定位：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=customer_positioning`
- 客户分类树：`POST http://192.168.10.62:602/admin/syscustomercategory/list/tree`
  - Body：`{"isEnabled":1}`
- 上级客户：`POST http://192.168.10.62:602/admin/crmcustomer/upList`
  - Body 示例：`{"page":{"current":1,"size":5},"state":["2","3","4","5"]}`
- 所属公海/客户分组：`GET http://192.168.10.62:602/admin/crmgroupcustomer/queryListUser`
- 所有人/用户选择：`POST http://192.168.10.62:602/admin/user/page/check`
  - Body 示例：`{"page":{"current":1,"size":5},"orgId":"当前组织ID","isLowerData":1,"identity":1,"userStates":[1]}`
- 客户所属部门/组织：`POST http://192.168.10.62:602/admin/org/list/page`
  - 部门 Body 示例：`{"page":{"current":1,"size":5},"type":9,"isEnabled":1}`
  - 组织 Body 示例：`{"page":{"current":1,"size":5},"type":1,"isEnabled":1,"queryAllOrg":true}`
- 客户所属销售组织：`POST http://192.168.10.62:602/admin/saleorg/page`
  - Body 示例：`{"page":{"current":1,"size":5},"isEnabled":1}`
- 客户编码规则：`GET http://192.168.10.62:602/admin/sysCode/info/bytablename?tableName=sys_customer&busiTypeId={客户类型ID}`
  - 用途：控制 `uniqueCode` 是自动生成还是手动输入。
- 地区选择：`GET http://192.168.10.62:602/admin/region/tree`

### 3. 新增客户请求参数

| 字段 | 页面字段 | 必填 | 来源/说明 |
|---|---|---:|---|
| `id` | 主键 | 否 | 新增时前端置空 |
| `type` | 客户类型 | 是 | 客户类型接口返回 `id` |
| `typeName` | 客户类型名称 | 否 | 选择器显示值 |
| `customerArea` | 客户区域 | 是 | `customer_area` 字典项 `id` |
| `name` | 客户名称 | 是 | 文本，最长 30 |
| `uniqueCode` | 客户编码 | 视编码规则 | `CustomCode` 组件生成或手输 |
| `categoryId` | 客户分类 | 是 | 客户分类树 `id` |
| `uniformCreditCode` | 社会统一信用代码 | 部分类型必填 | 客户类型为指定公司类型时前端校验必填 |
| `dnbCode` | 邓白氏编码 | 否 | 文本，最长 100 |
| `legalPerson` | 法定代表人 | 否 | 天眼查回填/只读样式 |
| `shortName` | 简称 | 否 | 文本，最长 30 |
| `industry` | 行业 | 是 | `industry` 字典项 `id` |
| `property` | 客户性质 | 是 | `customer_prop` 字典项 `id` |
| `customerLevel` | 客户级别 | 否 | `crm_customer_level` 字典项 `id` |
| `superiorCustomerId` | 上级客户 | 否 | 客户列表选择返回 `id` |
| `superiorCustomerIdName` | 上级客户名称 | 否 | 选择器显示值 |
| `telNo` | 电话 | 否 | 文本，最长 20 |
| `positioning` | 客户定位 | 是 | `customer_positioning` 字典项 `id` |
| `customerRating` | 客户评级 | 是 | 文本，最长 100 |
| `area` | 地区临时字段 | 否 | 前端选择数组，提交前拆成下面四个字段并删除 `area` |
| `countryId` | 国家 | 否 | 由 `area[0]` 得到 |
| `provinceId` | 省 | 否 | 由 `area[1]` 得到 |
| `cityId` | 市 | 否 | 由 `area[2]` 得到 |
| `countyId` | 区县 | 否 | 由 `area[3]` 得到 |
| `fullAddress` | 详细地址 | 否 | 文本，最长 60 |
| `creditSituation` | 客户企业性质及资信情况说明 | 否 | 文本域 |
| `disputeSituation` | 公司及法人法律纠纷评估 | 否 | 文本域 |
| `webUrl` | 官网 | 否 | 文本域，最长 60 |
| `intentionProduct` | 意向需求产品 | 否 | 文本域，最长 255 |
| `briefIntroduction` | 客户简介 | 否 | 文本域，最长 255 |
| `remark` | 备注 | 否 | 文本域，最长 255 |
| `userId` | 所有人 | 进入客户列表新增时默认必带 | 当前登录人或用户选择 `id` |
| `userName` | 所有人名称 | 否 | 当前登录人或选择器显示值 |
| `groupCustomerId` | 所属公海/客户分组 | 是 | `crmgroupcustomer/queryListUser` 返回 `id` |
| `groupCustomerName` | 所属公海名称 | 否 | 选择器显示值 |
| `deptId` | 客户所属部门 | 是 | 当前登录人部门或部门选择 `id` |
| `deptName` | 客户所属部门名称 | 否 | 当前登录人部门名或选择器显示值 |
| `customerOrg` | 客户所属组织 | 是 | 默认当前登录组织 `orgId` |
| `customerOrgName` | 客户所属组织名称 | 否 | 默认当前登录组织名 |
| `saleOrgId` | 客户所属销售组织 | 否 | 销售组织选择，可多选 |
| `saleOrgName` | 客户所属销售组织名称 | 否 | 选择器显示值 |
| `emailAddr` | 邮箱 | 否 | 默认表单对象里存在，页面新增首屏未展示 |
| `nameEn` | 外文名称 | 否 | 天眼查回填/扩展字段 |
| `establishDate` | 成立日期 | 否 | 天眼查回填，`yyyy-MM-dd` |

### 4. 新增客户 Body 示例

```json
{
  "id": null,
  "type": "客户类型ID",
  "typeName": "客户类型名称",
  "customerArea": "客户区域ID",
  "name": "客户名称",
  "uniqueCode": "",
  "categoryId": "客户分类ID",
  "uniformCreditCode": "统一社会信用代码",
  "dnbCode": "",
  "legalPerson": "",
  "shortName": "",
  "industry": "行业ID",
  "property": "客户性质ID",
  "customerLevel": "客户级别ID",
  "superiorCustomerId": "",
  "telNo": "",
  "positioning": "客户定位ID",
  "customerRating": "客户评级",
  "countryId": "",
  "provinceId": "",
  "cityId": "",
  "countyId": "",
  "fullAddress": "",
  "creditSituation": "",
  "disputeSituation": "",
  "webUrl": "",
  "intentionProduct": "",
  "briefIntroduction": "",
  "remark": "",
  "userId": "所有人ID",
  "userName": "所有人姓名",
  "groupCustomerId": "所属公海ID",
  "groupCustomerName": "所属公海名称",
  "deptId": "部门ID",
  "deptName": "部门名称",
  "customerOrg": "组织ID",
  "customerOrgName": "组织名称",
  "saleOrgId": "销售组织ID",
  "saleOrgName": "销售组织名称"
}
```

## 三、新增联系人

### 1. 新增联系人保存接口

- 新增联系人：`POST http://192.168.10.62:602/admin/crmcustomercontacts`
- Content-Type：`application/json`
- 前端调用：`contactsApi.addContacts(formQuery)`

### 2. 新增联系人需要加载的接口

- 联系人业务单元 ID：`GET http://192.168.10.62:602/admin/sys/busi/func/getUnitId/bytablename?tableName=sys_customer_contacts`
  - 当前返回：`373f33c04e83315738bfb64829efb3a6`
- 联系人类型：`GET http://192.168.10.62:602/admin/sysbusitype/list/authtype/bytablename?tableName=sys_customer_contacts`
- 企业组织角色：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=crm_org_role`
- 称谓：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=crm_thread_followup_title`
- 学历：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=crm_education`
- 婚姻状况：`GET http://192.168.10.62:602/admin/sys/param/item/list/enabled?paramId=crm_marriage`
- 客户选择：`POST http://192.168.10.62:602/admin/crmcustomer/upListPermission`
  - Body 示例：`{"page":{"current":1,"size":5},"state":["0","2","3","4","5"]}`
- 所有人：`POST http://192.168.10.62:602/admin/user/page/check`
  - Body 示例：`{"page":{"current":1,"size":5},"orgId":"当前组织ID","userStates":[1],"isLowerData":1,"identity":1}`
- 联系人所属部门/组织：`POST http://192.168.10.62:602/admin/org/list/page`
  - 部门 Body 示例：`{"page":{"current":1,"size":5},"type":9,"isEnabled":1}`
  - 组织 Body 示例：`{"page":{"current":1,"size":5},"type":1,"isEnabled":1,"queryAllOrg":true}`
- 联系人编码规则：`GET http://192.168.10.62:602/admin/sysCode/info/bytablename?tableName=sys_customer_contacts&busiTypeId={联系人类型ID}`
- 地区选择：`GET http://192.168.10.62:602/admin/region/tree`
- 名片扫描：`POST http://192.168.10.62:602/admin/baidu/businessCard`
  - Content-Type：`multipart/form-data`
  - FormData：`file`

### 3. 新增联系人请求参数

| 字段 | 页面字段 | 必填 | 来源/说明 |
|---|---|---:|---|
| `uniqueCode` | 联系人编号 | 视编码规则 | `CustomCode` 组件生成或手输 |
| `type` | 联系人类型 | 是 | 联系人类型接口返回 `id` |
| `name` | 姓名 | 是 | 文本，最长 100 |
| `companyOrgRole` | 企业组织角色 | 是 | `crm_org_role` 字典项 `id` |
| `customerId` | 客户 | 是 | 客户选择返回 `id` |
| `customerName` | 客户名称 | 否 | 选择器显示值 |
| `companyName` | 公司名称 | 条件展示 | 企业组织角色为非客户成员时展示 |
| `cellphoneNo` | 手机 | 是 | 文本，前端仅要求必填 |
| `telephone` | 电话 | 否 | 文本，最长 100 |
| `emailAddr` | 电子邮箱 | 否 | 文本，最长 100 |
| `department` | 部门 | 否 | 文本，最长 100 |
| `position` | 职务 | 否 | 文本，最长 100 |
| `title` | 称谓 | 否 | `crm_thread_followup_title` 字典项 `id` |
| `postalCode` | 邮政编码 | 否 | 文本，最长 100 |
| `area` | 地区临时字段 | 否 | 前端提交前拆成 `country/province/city/county` |
| `country` | 国家 | 否 | 由 `area[0]` 得到 |
| `province` | 省 | 否 | 由 `area[1]` 得到 |
| `city` | 市 | 否 | 由 `area[2]` 得到 |
| `county` | 区县 | 否 | 由 `area[3]` 得到 |
| `detailAddress` | 详细地址 | 否 | 文本域，最长 500 |
| `remark` | 备注 | 否 | 文本域，最长 500 |
| `nativePlace` | 籍贯 | 否 | 文本，最长 100 |
| `birthday` | 生日 | 否 | `yyyy-MM-dd` |
| `school` | 毕业学校 | 否 | 文本，最长 100 |
| `education` | 学历 | 否 | `crm_education` 字典项 `id` |
| `graduationDate` | 毕业时间 | 否 | `yyyy-MM` |
| `hobby` | 兴趣爱好 | 否 | 文本，最长 100 |
| `smoke` | 是否抽烟/抽什么烟 | 否 | 文本，最长 100 |
| `wine` | 是否喝酒/喝什么酒 | 否 | 文本，最长 100 |
| `marriage` | 婚姻状况 | 否 | `crm_marriage` 字典项 `id` |
| `familySituation` | 家属情况 | 否 | 文本，最长 100 |
| `directSupervisor` | 直属上司 | 否 | 文本，最长 100 |
| `talkStyle` | 沟通风格 | 否 | 文本，最长 100 |
| `expertiseArea` | 擅长领域 | 否 | 文本，最长 100 |
| `previousResume` | 往期履历/重大事件 | 否 | 文本域，最长 255 |
| `socialRelation` | 社会关系 | 否 | 文本域，最长 255 |
| `implicitDemand` | 隐性需求 | 否 | 文本域，最长 255 |
| `invisibleDemand` | 无形需求备注 | 否 | 文本域，最长 255 |
| `owner` | 所有人 | 是 | 默认当前登录人 `sysUser.id` |
| `ownerName` | 所有人名称 | 否 | 默认当前登录人 `identityName` |
| `deptId` | 联系人所属部门 | 是 | 默认当前登录人部门或部门选择 `id` |
| `deptName` | 联系人所属部门名称 | 否 | 默认当前登录人部门名称 |
| `contactOrgId` | 联系人所属组织 | 是 | 默认当前登录组织 `orgId` |
| `contactOrgName` | 联系人所属组织名称 | 否 | 默认当前登录组织名称 |

### 4. 新增联系人 Body 示例

```json
{
  "uniqueCode": "",
  "type": "联系人类型ID",
  "name": "联系人姓名",
  "companyOrgRole": "企业组织角色ID",
  "customerId": "客户ID",
  "customerName": "客户名称",
  "companyName": "",
  "cellphoneNo": "手机号",
  "telephone": "",
  "emailAddr": "",
  "department": "",
  "position": "",
  "title": "称谓ID",
  "postalCode": "",
  "country": "",
  "province": "",
  "city": "",
  "county": "",
  "detailAddress": "",
  "remark": "",
  "nativePlace": "",
  "birthday": "",
  "school": "",
  "education": "",
  "graduationDate": "",
  "hobby": "",
  "smoke": "",
  "wine": "",
  "marriage": "",
  "familySituation": "",
  "directSupervisor": "",
  "talkStyle": "",
  "expertiseArea": "",
  "previousResume": "",
  "socialRelation": "",
  "implicitDemand": "",
  "invisibleDemand": "",
  "owner": "所有人ID",
  "ownerName": "所有人名称",
  "deptId": "部门ID",
  "deptName": "部门名称",
  "contactOrgId": "组织ID",
  "contactOrgName": "组织名称"
}
```

## 四、容易混淆的点

- 新增客户、联系人不是直接用 `admin/ui/edit/add/data/{unitId}` 保存，而是走业务接口：
  - 客户：`POST /admin/crmcustomer/add`
  - 联系人：`POST /admin/crmcustomercontacts`
- `GET /admin/ui/popup/{dialogId}` 对这两个新增弹窗当前返回“路由对应页面不存在”，但列表 DDP 配置里的按钮动作仍能定位到前端组件。
- 客户新增组件中 `area` 字段提交前会被删除，实际提交的是 `countryId/provinceId/cityId/countyId`。
- 联系人新增组件中 `area` 字段提交前会保留原字段值，同时额外写入 `country/province/city/county`；如果直接调接口，建议按实际业务只传拆分后的四个字段。
- 客户和联系人的 `uniqueCode` 是否必填取决于编码规则接口返回的 `type`，前端会根据规则决定自动生成或手输。
