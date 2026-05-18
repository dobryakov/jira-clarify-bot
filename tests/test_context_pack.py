from src.adapters.in_memory_jira import InMemoryJiraStore
from src.context.pack_builder import build_context_pack


def test_context_pack_includes_bible_and_corpus():
    store = InMemoryJiraStore()
    issue = store.seed_issue(
        {
            "key": "PROJ-123",
            "fields": {
                "summary": "Отчёт по каталогу B2B",
                "description": "Нужен export из vitrine PostgreSQL, не ERP",
                "components": [{"name": "catalog"}],
            },
        }
    )
    pack = build_context_pack(issue, use_context=True)
    assert "Elasticsearch" in pack.bible_excerpt or "B2B" in pack.bible_excerpt
    assert pack.corpus_hits
    assert pack.similar_issues
    assert any("PROJ-89" in s["key"] for s in pack.similar_issues)


def test_context_pack_without_context_is_minimal():
    store = InMemoryJiraStore()
    issue = store.seed_issue({"key": "X-1", "fields": {"summary": "test", "description": ""}})
    pack = build_context_pack(issue, use_context=False)
    assert pack.bible_excerpt == ""
    assert pack.corpus_hits == []
