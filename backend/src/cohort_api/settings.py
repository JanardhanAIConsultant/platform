from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="COHORT_")

    api_tokens: dict[str, str] = {}  # token -> tenant id, as JSON. Empty rejects everyone.
    database_url: str = "sqlite:///cohort.db"
    openai_api_key: SecretStr | None = None
    model: str = "gpt-4o-mini"
    static_dir: str | None = None  # built frontend, set in the deployment image
