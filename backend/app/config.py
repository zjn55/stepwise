"""全局配置：所有外部依赖都从这里读，代码里不许写死。"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # 数据
    database_url: str = "sqlite:///./stepwise.db"

    # AI：fake = 不调模型，直接返回预置文档（演示兜底 / 前期联调）
    ai_mode: str = "fake"  # fake | real
    llm_base_url: str = "https://api.deepseek.com/v1"   # DeepSeek（OpenAI 兼容接口）
    llm_api_key: str = ""
    llm_model: str = "deepseek-chat"
    llm_timeout: int = 45
    llm_max_attempts: int = 2

    # 跨域：前端地址，逗号分隔
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"


settings = Settings()
