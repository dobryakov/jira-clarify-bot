from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    mock_llm: bool = True
    context_profile: str = "demo-shop"
    max_clarify_rounds: int = 3
    bot_author: str = "jira-clarify-bot"

    @property
    def context_dir(self) -> Path:
        return ROOT / "context" / self.context_profile

    @property
    def fixtures_dir(self) -> Path:
        return ROOT / "fixtures"

    @property
    def use_mock_llm(self) -> bool:
        return self.mock_llm or not self.llm_api_key.strip()


settings = Settings()
