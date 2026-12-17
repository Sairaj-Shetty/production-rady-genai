from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_name: str = "Rady GenAI Support"
    environment: str = "development"
    database_url: str = "postgresql+psycopg://rady:rady_dev_password@db:5432/rady"
    secret_key: str = "change-this-development-secret-before-production"
    access_token_minutes: int = 720
    cors_origins: str = "http://localhost:8501"
    openai_api_key: str | None = None
    llm_model: str = "gpt-4o-mini"
    rate_limit_per_minute: int = 60

    @property
    def production(self) -> bool:
        return self.environment == "production"


settings = Settings()
