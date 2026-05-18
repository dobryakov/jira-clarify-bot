from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from jsonschema import ValidationError
from pydantic import BaseModel, Field

from src.adapters.in_memory_jira import InMemoryJiraStore
from src.config import settings
from src.elicitation.engine import ElicitationEngine
from src.scenarios import run_catalog_report
from src.validation.webhooks import (
    format_validation_error,
    validate_comment_added,
    validate_issue_created,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

jira_store = InMemoryJiraStore()
engine = ElicitationEngine(jira_store)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    profile = settings.profile
    logger.info(
        "jira-clarify-bot started mock_llm=%s profile=%s bible=%s",
        settings.use_mock_llm,
        settings.context_profile,
        profile.bible_path.name,
    )
    yield


app = FastAPI(
    title="jira-clarify-bot",
    description="Demonstration clarify service — no live Atlassian calls",
    version="1.0.0",
    lifespan=lifespan,
)


class WebhookResponse(BaseModel):
    ok: bool = True
    result: dict[str, Any] = Field(default_factory=dict)


@app.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "mockLlm": str(settings.use_mock_llm),
        "contextProfile": settings.context_profile,
    }


@app.post("/webhooks/jira/issue-created", response_model=WebhookResponse)
def webhook_issue_created(
    payload: dict[str, Any],
    context: bool = Query(default=True, description="Include project context pack"),
) -> WebhookResponse:
    try:
        validate_issue_created(payload)
        result = engine.on_issue_created(payload, use_context=context)
        return WebhookResponse(result=result)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=format_validation_error(exc)) from exc
    except Exception as exc:
        logger.exception("issue-created failed")
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/webhooks/jira/comment-added", response_model=WebhookResponse)
def webhook_comment_added(
    payload: dict[str, Any],
    context: bool = Query(default=True, description="Include project context pack"),
) -> WebhookResponse:
    try:
        validate_comment_added(payload)
        result = engine.on_comment_added(payload, use_context=context)
        return WebhookResponse(result=result)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=format_validation_error(exc)) from exc
    except Exception as exc:
        logger.exception("comment-added failed")
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/demo/issues/{key}")
def demo_get_issue(key: str) -> dict[str, Any]:
    issue = jira_store.get_issue(key)
    if not issue:
        raise HTTPException(status_code=404, detail=f"Issue {key} not found")
    return {
        "key": issue.key,
        "summary": issue.summary,
        "status": issue.status,
        "description": issue.description,
        "component": issue.component,
        "comments": issue.comments,
        "elicitation": {
            "round": engine.state(key).round,
            "phase": engine.state(key).phase,
            "internalLog": engine.state(key).internal_log,
        },
    }


@app.post("/demo/run-scenario/{name}")
def demo_run_scenario(name: str, context: bool = Query(default=True, alias="context")) -> dict[str, Any]:
    jira_store.reset()
    engine.reset()
    if name == "catalog-report":
        return run_catalog_report(engine, jira_store, use_context=context)
    raise HTTPException(status_code=404, detail=f"Unknown scenario: {name}")
