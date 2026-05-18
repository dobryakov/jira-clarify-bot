import os

os.environ["MOCK_LLM"] = "true"

from src.adapters.in_memory_jira import InMemoryJiraStore
from src.elicitation.engine import ElicitationEngine
from src.scenarios import load_json
from src.config import settings


def test_approve_uses_acceptance_criteria_from_internal_log():
    store = InMemoryJiraStore()
    engine = ElicitationEngine(store)
    created = load_json(settings.fixtures_dir / "issues" / "PROJ-123-created.json")
    reply = load_json(settings.fixtures_dir / "comments" / "customer-reply-1.json")
    approve = load_json(settings.fixtures_dir / "comments" / "approve.json")

    engine.on_issue_created(created)
    engine.on_comment_added(reply)
    draft_entries = [e for e in engine.state("PROJ-123").internal_log if e["action"] == "draft"]
    assert draft_entries
    assert len(draft_entries[0]["acceptance_criteria"]) >= 3

    engine.on_comment_added(approve)
    assert store.get_issue("PROJ-123").status == "Ready for dev"
