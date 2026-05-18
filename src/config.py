from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class ContextProfile:
    jira_project: str
    bible_path: Path
    corpus_dir: Path
    similar_issues_path: Path
    max_similar: int
    max_questions_per_round: int
    must_cite_internal: bool


def _resolve_path(raw: str) -> Path:
    path = Path(raw)
    return path if path.is_absolute() else (ROOT / path).resolve()


def load_context_profile(profile_name: str) -> ContextProfile:
    profile_file = ROOT / "context" / profile_name / "profile.yaml"
    data: dict[str, Any] = {}
    if profile_file.exists():
        loaded = yaml.safe_load(profile_file.read_text(encoding="utf-8"))
        data = loaded if isinstance(loaded, dict) else {}

    bible_raw = data.get("bible", {}).get("path", f"context/{profile_name}/bible.md")
    corpus_raw = data.get("corpus", {}).get("path", f"context/{profile_name}/corpus/")
    graph = data.get("jira_graph", {})
    similar_raw = graph.get("similar_source", "fixtures/similar-issues.json")
    policy = data.get("question_policy", {})

    return ContextProfile(
        jira_project=str(data.get("jira_project", profile_name.upper())),
        bible_path=_resolve_path(bible_raw),
        corpus_dir=_resolve_path(corpus_raw),
        similar_issues_path=_resolve_path(similar_raw),
        max_similar=int(graph.get("max_similar", 5)),
        max_questions_per_round=int(policy.get("max_per_round", 5)),
        must_cite_internal=bool(policy.get("must_cite_internal", True)),
    )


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
    def profile(self) -> ContextProfile:
        return load_context_profile(self.context_profile)

    @property
    def context_dir(self) -> Path:
        return self.profile.bible_path.parent

    @property
    def fixtures_dir(self) -> Path:
        return ROOT / "fixtures"

    @property
    def use_mock_llm(self) -> bool:
        return self.mock_llm or not self.llm_api_key.strip()


settings = Settings()
