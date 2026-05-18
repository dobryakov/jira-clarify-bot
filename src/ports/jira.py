from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Issue:
    key: str
    summary: str
    description: str = ""
    status: str = "Needs clarification"
    component: str | None = None
    epic: str | None = None
    comments: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


class JiraPort(ABC):
    """Port for Jira operations. Implement AtlassianJiraClient in an external integration repo."""

    @abstractmethod
    def get_issue(self, key: str) -> Issue | None:
        ...

    @abstractmethod
    def add_comment(self, key: str, body: str, *, author: str | None = None, comment_id: str | None = None) -> str:
        ...

    @abstractmethod
    def update_description(self, key: str, text: str) -> None:
        ...

    @abstractmethod
    def transition(self, key: str, status: str) -> None:
        ...
