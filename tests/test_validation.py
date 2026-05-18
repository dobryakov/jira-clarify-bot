import os

import pytest
from fastapi.testclient import TestClient
from jsonschema import ValidationError

os.environ["MOCK_LLM"] = "true"

from src.main import app
from src.validation.webhooks import validate_issue_created


def test_validate_issue_created_rejects_missing_issue():
    with pytest.raises(ValidationError):
        validate_issue_created({"webhookEvent": "jira:issue_created"})


def test_webhook_issue_created_422_on_invalid_payload():
    client = TestClient(app)
    resp = client.post("/webhooks/jira/issue-created", json={"foo": "bar"})
    assert resp.status_code == 422


def test_webhook_context_query_param():
    client = TestClient(app)
    from src.main import engine, jira_store

    jira_store.reset()
    engine.reset()
    payload = {
        "issue": {
            "key": "PROJ-999",
            "fields": {"summary": "Test", "description": "catalog report b2b"},
        }
    }
    resp = client.post("/webhooks/jira/issue-created?context=false", json=payload)
    assert resp.status_code == 200
    log = engine.state("PROJ-999").internal_log
    assert log and log[-1].get("context") is False
