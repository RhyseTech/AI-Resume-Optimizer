from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    groq_timeout_seconds: float = 30.0
    groq_max_retries: int = 2
    groq_retry_backoff_seconds: float = 1.0
    groq_cost_per_1k_tokens: float = 0.0006  # USD per 1 000 tokens (input+output)

    rewrite_rate_limit: int = 3
    rewrite_rate_window_seconds: int = 3600

    redis_url: str = "redis://localhost:6379/0"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
