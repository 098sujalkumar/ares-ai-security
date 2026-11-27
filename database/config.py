from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+asyncpg://ares:ares@localhost:5432/ares"
    debug: bool = False


def get_database_settings() -> DatabaseSettings:
    return DatabaseSettings()
