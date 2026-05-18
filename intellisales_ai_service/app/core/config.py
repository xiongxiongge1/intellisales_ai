from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class DatabaseSettings(BaseSettings):
    host: str = Field(default="127.0.0.1", alias="MYSQL_HOST")
    port: int = Field(default=3306, alias="MYSQL_PORT")
    user: str = Field(default="root", alias="MYSQL_USER")
    password: str = Field(default="", alias="MYSQL_PASSWORD")
    database: str = Field(default="sone_v324_sipingprod", alias="MYSQL_DB")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    @property
    def sqlalchemy_url(self) -> URL:
        """安全构造 SQLAlchemy 连接 URL，避免密码里的特殊字符被误解析。"""
        return URL.create(
            drivername="mysql+pymysql",
            username=self.user,
            password=self.password,
            host=self.host,
            port=self.port,
            database=self.database,
            query={"charset": "utf8mb4"},
        )


class LLMSettings(BaseSettings):
    provider: str = Field(default="qwen", alias="LLM_PROVIDER")
    api_key: str = Field(default="", alias="LLM_API_KEY")
    base_url: str = Field(
        default="https://dashscope.aliyuncs.com/compatible-mode/v1",
        alias="LLM_BASE_URL",
    )
    model: str = Field(default="qwen-plus", alias="LLM_MODEL")
    timeout_seconds: int = Field(default=60, alias="LLM_TIMEOUT_SECONDS")
    enable_thinking: bool | None = Field(default=False, alias="LLM_ENABLE_THINKING")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )


class TencentAsrSettings(BaseSettings):
    provider: str = Field(default="tencent", alias="ASR_PROVIDER")
    secret_id: str = Field(default="", alias="TENCENTCLOUD_SECRET_ID")
    secret_key: str = Field(default="", alias="TENCENTCLOUD_SECRET_KEY")
    region: str = Field(default="ap-guangzhou", alias="TENCENTCLOUD_REGION")
    endpoint: str = Field(default="asr.tencentcloudapi.com", alias="TENCENT_ASR_ENDPOINT")
    app_id: str = Field(default="", alias="TENCENT_ASR_APP_ID")
    engine_model_type: str = Field(default="16k_zh", alias="TENCENT_ASR_ENGINE_MODEL_TYPE")
    voice_format: str = Field(default="mp3", alias="TENCENT_ASR_VOICE_FORMAT")
    upload_dir: str = Field(default="storage/voices", alias="VOICE_UPLOAD_DIR")
    public_base_url: str = Field(default="", alias="VOICE_PUBLIC_BASE_URL")
    mock_transcript: str = Field(
        default="新增华峰矿业张总，采购负责人，电话 13800138000",
        alias="MOCK_ASR_TRANSCRIPT",
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )


class RedisSettings(BaseSettings):
    """Redis 连接配置。

    目前主要用于缓存 Java CRM 登录 token 和后续的线索字典数据。
    """

    host: str = Field(default="127.0.0.1", alias="REDIS_HOST")
    port: int = Field(default=6379, alias="REDIS_PORT")
    db: int = Field(default=0, alias="REDIS_DB")
    password: str = Field(default="", alias="REDIS_PASSWORD")
    socket_timeout_seconds: int = Field(default=5, alias="REDIS_SOCKET_TIMEOUT_SECONDS")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    @property
    def url(self) -> str:
        """生成 redis-py 可直接使用的连接地址。"""
        auth = f":{self.password}@" if self.password else ""
        return f"redis://{auth}{self.host}:{self.port}/{self.db}"


class JavaCrmSettings(BaseSettings):
    """Java CRM 系统接口配置。

    Python AI 服务通过这组配置登录原 CRM 系统，并复用原有业务接口完成写入。
    """

    base_url: str = Field(default="http://192.168.10.62:602", alias="JAVA_CRM_BASE_URL")
    username: str = Field(default="", alias="JAVA_CRM_USERNAME")
    password: str = Field(default="", alias="JAVA_CRM_PASSWORD")
    access_token: str = Field(default="", alias="JAVA_CRM_ACCESS_TOKEN")
    client_id: str = Field(default="", alias="JAVA_CRM_CLIENT_ID")
    client_secret: str = Field(default="", alias="JAVA_CRM_CLIENT_SECRET")
    authorization_header: str = Field(default="", alias="JAVA_CRM_AUTHORIZATION")
    org_id: str = Field(default="", alias="JAVA_CRM_ORG_ID")
    web_origin: str = Field(default="", alias="JAVA_CRM_WEB_ORIGIN")
    login_client: str = Field(default="psw-pc", alias="JAVA_CRM_LOGIN_CLIENT")
    locale_language: str = Field(default="zh_CN", alias="JAVA_CRM_LOCALE_LANGUAGE")
    user_session_id: str = Field(default="", alias="JAVA_CRM_USER_SESSION_ID")
    source_code: str = Field(default="", alias="JAVA_CRM_SOURCE_CODE")
    code: str = Field(default="", alias="JAVA_CRM_CODE")
    random_str: str = Field(default="", alias="JAVA_CRM_RANDOM_STR")
    client_ip: str = Field(default="", alias="JAVA_CRM_CLIENT_IP")
    no_verify_code: bool = Field(default=False, alias="JAVA_CRM_NO_VERIFY_CODE")
    grant_type: str = Field(default="password", alias="JAVA_CRM_GRANT_TYPE")
    scope: str = Field(default="server", alias="JAVA_CRM_SCOPE")
    admin_prefix: str = Field(default="/admin", alias="JAVA_CRM_ADMIN_PREFIX")
    login_path: str = Field(default="/auth/oauth2/token", alias="JAVA_CRM_LOGIN_PATH")
    leads_pool_page_path: str = Field(
        default="/admin/ui/list/data/page",
        alias="JAVA_CRM_LEADS_POOL_PAGE_PATH",
    )
    leads_pool_bind_func_id: str = Field(
        default="52c3d101ce6af07ce990118851dda059",
        alias="JAVA_CRM_LEADS_POOL_BIND_FUNC_ID",
    )
    leads_pool_list_id: str = Field(
        default="1042846943550304256",
        alias="JAVA_CRM_LEADS_POOL_LIST_ID",
    )
    leads_pool_element_id: str = Field(
        default="3a42d6d0f5304a519c748e62943ac577",
        alias="JAVA_CRM_LEADS_POOL_ELEMENT_ID",
    )
    leads_pool_director_key: str = Field(
        default="xHcN+U+E5FXo049j0dHucQ==",
        alias="JAVA_CRM_LEADS_POOL_DIRECTOR_KEY",
    )
    leads_pool_sort_field_id: str = Field(
        default="06962e4d1e7c44add17eb1904fd51ea3",
        alias="JAVA_CRM_LEADS_POOL_SORT_FIELD_ID",
    )
    timeout_seconds: int = Field(default=20, alias="JAVA_CRM_TIMEOUT_SECONDS")
    token_ttl_seconds: int = Field(default=1800, alias="JAVA_CRM_TOKEN_TTL_SECONDS")
    metadata_ttl_seconds: int = Field(default=0, alias="JAVA_CRM_METADATA_TTL_SECONDS")
    metadata_auto_refresh_enabled: bool = Field(
        default=True,
        alias="JAVA_CRM_METADATA_AUTO_REFRESH_ENABLED",
    )
    metadata_refresh_interval_seconds: int = Field(
        default=1800,
        alias="JAVA_CRM_METADATA_REFRESH_INTERVAL_SECONDS",
    )
    token_cache_key: str = Field(
        default="intellisales:java_crm:access_token",
        alias="JAVA_CRM_TOKEN_CACHE_KEY",
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )


class CrmWriteSettings(BaseSettings):
    """CRM 写库默认配置。

    测试阶段先用现有库里可用的一组负责人、组织、部门默认值。
    后续接登录态后，可以由前端或网关把真实销售人员身份传进来覆盖这些值。
    """

    default_owner_id: str = Field(
        default="9c6becd0d4ca00900b5d97b2c45a1084",
        alias="CRM_DEFAULT_OWNER_ID",
    )
    default_org_id: str = Field(
        default="1111ok5499d5403f924249dbf035b188",
        alias="CRM_DEFAULT_ORG_ID",
    )
    default_dept_id: str = Field(
        default="00427929b8b79c29fa191d096ce5ccb6",
        alias="CRM_DEFAULT_DEPT_ID",
    )
    default_group_customer_id: str = Field(
        default="35342059886255cb820fcfeded23fa82",
        alias="CRM_DEFAULT_GROUP_CUSTOMER_ID",
    )
    default_create_by: str = Field(default="dev-sales-user", alias="CRM_DEFAULT_CREATE_BY")
    default_state: str = Field(
        default="047f9914d3cb45efaea982a67034a298",
        alias="CRM_DEFAULT_STATE",
    )
    default_type_id: str = Field(
        default="ff33514b4d9111ec81f04437e6bc55ee",
        alias="CRM_DEFAULT_CUSTOMER_TYPE_ID",
    )
    default_category_id: str = Field(
        default="874508e30c42f6b0bbaf7002cf6fe6ec",
        alias="CRM_DEFAULT_CUSTOMER_CATEGORY_ID",
    )
    default_audit_state: int = Field(default=1, alias="CRM_DEFAULT_AUDIT_STATE")
    snowflake_worker_id: int = Field(default=100, alias="CRM_SNOWFLAKE_WORKER_ID")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )


class Settings(BaseSettings):
    app_name: str = Field(default="intellisales_ai_service", alias="APP_NAME")
    app_env: str = Field(default="local", alias="APP_ENV")
    debug: bool = Field(default=True, alias="DEBUG")
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    llm: LLMSettings = Field(default_factory=LLMSettings)
    asr: TencentAsrSettings = Field(default_factory=TencentAsrSettings)
    redis: RedisSettings = Field(default_factory=RedisSettings)
    java_crm: JavaCrmSettings = Field(default_factory=JavaCrmSettings)
    crm_write: CrmWriteSettings = Field(default_factory=CrmWriteSettings)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
