from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.config import settings
from src.elicitation.engine import ElicitationEngine


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def run_catalog_report(engine: ElicitationEngine, jira: Any, *, use_context: bool = True) -> dict[str, Any]:
    fixtures = settings.fixtures_dir
    created = load_json(fixtures / "issues" / "PROJ-123-created.json")
    reply = load_json(fixtures / "comments" / "customer-reply-1.json")
    approve = load_json(fixtures / "comments" / "approve.json")

    log: list[dict[str, Any]] = []

    r1 = engine.on_issue_created(created, use_context=use_context)
    log.append({"step": "issue-created", "result": r1})

    issue = jira.get_issue(created["issue"]["key"])
    bot_questions = [c for c in (issue.comments if issue else []) if "Clarify" in c.get("body", "")]
    log.append({"step": "questions-posted", "botComments": len(bot_questions)})

    r2 = engine.on_comment_added(reply, use_context=use_context)
    log.append({"step": "customer-reply", "result": r2})

    r3 = engine.on_comment_added(approve, use_context=use_context)
    log.append({"step": "approve", "result": r3})

    issue = jira.get_issue(created["issue"]["key"])
    return {
        "scenario": "catalog-report",
        "useContext": use_context,
        "issueKey": created["issue"]["key"],
        "finalStatus": issue.status if issue else None,
        "descriptionLength": len(issue.description) if issue else 0,
        "commentCount": len(issue.comments) if issue else 0,
        "log": log,
        "issue": _issue_snapshot(issue) if issue else None,
    }


def _issue_snapshot(issue: Any) -> dict[str, Any]:
    return {
        "key": issue.key,
        "summary": issue.summary,
        "status": issue.status,
        "description": issue.description[:2000],
        "comments": [{"author": c["author"], "body": c["body"][:500]} for c in issue.comments],
    }
