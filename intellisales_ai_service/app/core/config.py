from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    host: str = Field(default="127.0.0.1", alias="MYSQL_HOST")
    port: int = Field(default=3306, alias="MYSQL_PORT")
    user: str = Field(default="root", alias="MYSQL_USER")
    password: str = Field(default="", alias="MYSQL_PASSWORD")
    database: str = Field(default="sone_v324_sipingprod", alias="MYSQL_DB")

    model_config = SettingsConfigDict(extra="ignore", populate_by_name=True)

    @property
    def sqlalchemy_url(self) -> str:
        return (
            "mysql+pymysql://"
            f"{self.user}:{self.password}@{self.host}:{self.port}/{self.database}"
            "?charset=utf8mb4"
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

    model_config = SettingsConfigDict(extra="ignore", populate_by_name=True)


class Settings(BaseSettings):
    app_name: str = Field(default="intellisales_ai_service", alias="APP_NAME")
    app_env: str = Field(default="local", alias="APP_ENV")
    debug: bool = Field(default=True, alias="DEBUG")
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    llm: LLMSettings = Field(default_factory=LLMSettings)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
