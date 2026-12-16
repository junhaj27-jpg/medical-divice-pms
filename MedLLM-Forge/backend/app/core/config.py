from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "sqlite:///./artifacts/forge.db"
    redis_url: str = "redis://localhost:6379/0"
    forge_api_key: str = ""
    jwt_secret: str = ""
    model_id: str = "Qwen/Qwen2.5-0.5B-Instruct"
    model_revision: str = "main"
    model_backend: str = "transformers"
    allow_downloads: bool = False
    vllm_url: str = "http://vllm:8000"
    vllm_api_key: str = ""
    max_upload_bytes: int = 5_000_000
    request_timeout: int = 120
    max_concurrent: int = 2
    rate_limit: int = 60
    local_jobs: bool = False


Path("artifacts").mkdir(exist_ok=True)
settings = Settings()
