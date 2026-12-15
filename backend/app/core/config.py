from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env",
        extra="ignore",
        hide_input_in_errors=True,
    )
    auth_mode: Literal["local", "supabase"] = "local"
    data_dir: Path = Path(".data")
    offline: bool = True
    use_worker: bool = False
    origin: str = "http://localhost:3000"
    rate_per_minute: int = 20
    pool_daily_limit: int = 20
    byok_encryption_master_key: str = ""
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    redis_url: str = ""
    r2_account_id: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    r2_bucket_name: str = ""
    r2_public_url: str = ""
    groq_api_key: str = ""
    google_ai_api_key: str = ""
    cloudflare_api_token: str = ""
    cloudflare_account_id: str = ""
    hf_token: str = ""
    together_api_key: str = ""
    nvidia_nim_api_key: str = ""
    upscaler_url: str = ""
    bg_remover_url: str = ""


settings = Settings()
