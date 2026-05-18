from __future__ import annotations

import itertools
import threading
from typing import Any

from src.ports.jira import Issue, JiraPort

_id_counter = itertools.count(1)
_lock = threading.Lock()


class InMemoryJiraStore(JiraPort):
    """In-memory Jira simulation for demo and tests."""

    def __init__(self) -> None:
        self._issues: dict[str, Issue] = {}

    def reset(self) -> None:
        with _lock:
            self._issues.clear()

    def seed_issue(self, payload: dict[str, Any]) -> Issue:
        fields = payload.get("issue", payload).get("fields", payload.get("fields", payload))
        key = payload.get("key") or payload.get("issue", {}).get("key") or fields.get("key", "UNKNOWN")
        summary = fields.get("summary", "")
        description = _adf_to_text(fields.get("description", ""))
        status = fields.get("status", {}).get("name", "Needs clarification") if isinstance(fields.get("status"), dict) else str(fields.get("status", "Needs clarification"))
        components = fields.get("components", [])
        component = components[0].get("name") if components else fields.get("component")
        parent = fields.get("parent", {})
        epic = parent.get("key") if isinstance(parent, dict) else fields.get("epic")

        issue = Issue(
            key=key,
            summary=summary,
            description=description,
            status=status,
            component=component,
            epic=epic,
            metadata={"raw": payload},
        )
        with _lock:
            self._issues[key] = issue
        return issue

    def get_issue(self, key: str) -> Issue | None:
        with _lock:
            issue = self._issues.get(key)
            return _copy_issue(issue) if issue else None

    def list_issues(self) -> list[Issue]:
        with _lock:
            return [_copy_issue(i) for i in self._issues.values()]

    def add_comment(self, key: str, body: str, *, author: str | None = None, comment_id: str | None = None) -> str:
        with _lock:
            issue = self._require(key)
            cid = comment_id or f"mem-{next(_id_counter)}"
            issue.comments.append({"id": cid, "author": author or "unknown", "body": body})
            return cid

    def update_description(self, key: str, text: str) -> None:
        with _lock:
            self._require(key).description = text

    def transition(self, key: str, status: str) -> None:
        with _lock:
            self._require(key).status = status

    def _require(self, key: str) -> Issue:
        if key not in self._issues:
            raise KeyError(f"Issue {key} not found")
        return self._issues[key]


def _copy_issue(issue: Issue) -> Issue:
    return Issue(
        key=issue.key,
        summary=issue.summary,
        description=issue.description,
        status=issue.status,
        component=issue.component,
        epic=issue.epic,
        comments=[dict(c) for c in issue.comments],
        metadata=dict(issue.metadata),
    )


def _adf_to_text(description: Any) -> str:
    if isinstance(description, str):
        return description
    if not isinstance(description, dict):
        return str(description or "")
    parts: list[str] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("type") == "text":
                parts.append(node.get("text", ""))
            for child in node.get("content", []):
                walk(child)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(description)
    return "\n".join(p.strip() for p in "\n".join(parts).split("\n") if p.strip())
