from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class CrmCustomerCreateFields(BaseModel):
    """前端确认新增客户时提交的可写字段。"""

    customer_name: str | None = Field(
        default=None,
        alias="customerName",
        validation_alias=AliasChoices("customerName", "name"),
    )
    customer_type_id: str | None = Field(
        default=None,
        alias="customerTypeId",
        validation_alias=AliasChoices("customerTypeId", "type"),
    )
    category_id: str | None = Field(default=None, alias="categoryId")
    phone: str | None = Field(default=None, validation_alias=AliasChoices("phone", "cellphoneNo"))
    tel: str | None = Field(default=None, validation_alias=AliasChoices("tel", "telNo"))
    email: str | None = Field(default=None, validation_alias=AliasChoices("email", "emailAddr"))
    uniform_credit_code: str | None = Field(default=None, alias="uniformCreditCode")
    customer_level: str | None = Field(default=None, alias="customerLevel")
    customer_area: str | None = Field(default=None, alias="customerArea")
    industry: str | None = None
    property: str | None = None
    group_customer_id: str | None = Field(default=None, alias="groupCustomerId")
    dept_id: str | None = Field(default=None, alias="deptId")
    customer_org: str | None = Field(default=None, alias="customerOrg")
    positioning: str | None = None
    customer_rating: str | None = Field(
        default=None,
        alias="customerRating",
        validation_alias=AliasChoices("customerRating", "customerLevel"),
    )
    remark: str | None = None
    intention_product: str | None = Field(default=None, alias="intentionProduct")
    brief_introduction: str | None = Field(default=None, alias="briefIntroduction")

    model_config = ConfigDict(populate_by_name=True)


class CrmCustomerCreateConfirmRequest(BaseModel):
    """新增客户确认请求。

    这个接口只能在前端已经展示预览、用户点击确认后调用。
    """

    fields: CrmCustomerCreateFields
    operator_id: str | None = Field(default=None, alias="operatorId")
    owner_id: str | None = Field(default=None, alias="ownerId")
    org_id: str | None = Field(default=None, alias="orgId")
    dept_id: str | None = Field(default=None, alias="deptId")
    group_customer_id: str | None = Field(default=None, alias="groupCustomerId")

    model_config = ConfigDict(populate_by_name=True)


class CrmCustomerCreateResult(BaseModel):
    """新增客户成功后的返回结果。"""

    customer_id: str = Field(alias="customerId")
    sys_customer_id: str = Field(alias="sysCustomerId")
    crm_customer_id: str = Field(alias="crmCustomerId")
    customer_name: str = Field(alias="customerName")
    created: bool

    model_config = ConfigDict(populate_by_name=True)
