from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Medical AI Agent"
    app_env: str = "development"
    log_level: str = "INFO"
    secret_key: str = "dev-secret-change-me"
    pilot_invite_code: str = ""
    database_url: str = "sqlite:///./medical_ai_agent.db"
    llm_provider: str = "gemini"
    llm_api_key: str = ""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
