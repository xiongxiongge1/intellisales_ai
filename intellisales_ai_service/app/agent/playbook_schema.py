from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class PlaybookEndpoint(BaseModel):
    """CRM 接口定义。"""

    method: str
    path: str


class PlaybookMetadataDependency(BaseModel):
    """一个选项字段依赖的元数据接口或缓存工具。"""

    field: str
    label: str
    tool: str
    args: dict[str, Any] = Field(default_factory=dict)
    cache_key: str | None = None
    required: bool = False
    default_strategy: str | None = None


class PlaybookField(BaseModel):
    """业务字段定义。"""

    name: str
    label: str
    question: str
    source: str | None = None
    default_strategy: str | None = None
    option_field: str | None = None
    when: dict[str, Any] = Field(default_factory=dict)


class PlaybookStep(BaseModel):
    """Agent/Executor 可执行步骤定义。"""

    name: str
    tool: str | None = None
    description: str
    can_auto_execute: bool = True
    requires_confirmation: bool = False


class OperationPlaybook(BaseModel):
    """一个 CRM 操作的可维护操作手册。"""

    operation: str
    display_name: str = Field(alias="displayName")
    description: str
    intent_examples: list[str] = Field(default_factory=list, alias="intentExamples")
    write_requires_confirmation: bool = Field(alias="writeRequiresConfirmation")
    crm_endpoint: PlaybookEndpoint = Field(alias="crmEndpoint")
    metadata_dependencies: list[PlaybookMetadataDependency] = Field(
        default_factory=list,
        alias="metadataDependencies",
    )
    required_fields: list[PlaybookField] = Field(default_factory=list, alias="requiredFields")
    conditional_required_fields: list[PlaybookField] = Field(
        default_factory=list,
        alias="conditionalRequiredFields",
    )
    optional_fields: list[PlaybookField] = Field(default_factory=list, alias="optionalFields")
    steps: list[PlaybookStep]
    field_mapping: dict[str, str] = Field(alias="fieldMapping")
    safety_rules: list[str] = Field(default_factory=list, alias="safetyRules")

    model_config = ConfigDict(populate_by_name=True, extra="forbid")
