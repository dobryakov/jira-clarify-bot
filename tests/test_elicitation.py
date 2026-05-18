import os

import pytest
from fastapi.testclient import TestClient

os.environ["MOCK_LLM"] = "true"

from src.adapters.in_memory_jira import InMemoryJiraStore
from src.elicitation.engine import ElicitationEngine
from src.main import app
from src.scenarios import load_json, run_catalog_report
from src.config import settings


@pytest.fixture
def store():
    s = InMemoryJiraStore()
    s.reset()
    return s


@pytest.fixture
def engine(store):
    e = ElicitationEngine(store)
    e.reset()
    return e


def test_idempotent_comment(engine, store):
    created = load_json(settings.fixtures_dir / "issues" / "PROJ-123-created.json")
    engine.on_issue_created(created)
    reply = load_json(settings.fixtures_dir / "comments" / "customer-reply-1.json")
    r1 = engine.on_comment_added(reply)
    assert r1.get("action") == "draft"
    r2 = engine.on_comment_added(reply)
    assert r2.get("skipped") is True


def test_bot_comment_ignored(engine, store):
    created = load_json(settings.fixtures_dir / "issues" / "PROJ-123-created.json")
    engine.on_issue_created(created)
    bot_payload = {
        "issue": {"key": "PROJ-123"},
        "comment": {
            "id": "bot-1",
            "author": {"displayName": "jira-clarify-bot"},
            "body": "test",
        },
    }
    r = engine.on_comment_added(bot_payload)
    assert r.get("skipped") is True


def test_catalog_report_scenario(engine, store):
    result = run_catalog_report(engine, store, use_context=True)
    assert result["finalStatus"] == "Ready for dev"
    assert result["descriptionLength"] > 50
    issue = store.get_issue("PROJ-123")
    clarify = [c for c in issue.comments if "Clarify" in c["body"]]
    assert len(clarify) >= 1
    assert clarify[0]["body"].count("1.") >= 1
    assert len([line for line in clarify[0]["body"].splitlines() if line.strip().startswith(("1.", "2.", "3."))]) >= 3


def test_health_and_scenario_endpoint():
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    resp = client.post("/demo/run-scenario/catalog-report")
    assert resp.status_code == 200
    data = resp.json()
    assert data["finalStatus"] == "Ready for dev"
