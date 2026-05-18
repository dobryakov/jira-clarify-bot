# jira-clarify-bot

**Demonstration project** — shows how an agent runs **clarify** on a Jira issue: grounded questions, customer answers in comments, draft description + acceptance criteria, human `approve` — in the model **customer ↔ ticket ↔ bot**.

## Demonstration boundaries

**This repository makes no live calls to Jira Cloud, Confluence, or any `*.atlassian.net` API.**

| In this repo | Outside this repo (integrator / customer) |
|--------------|-------------------------------------------|
| HTTP webhooks accepting Jira-shaped JSON | Real Jira webhooks + OAuth/API token |
| `InMemoryJiraStore` | `AtlassianJiraClient` implementing `JiraPort` |
| `context/demo-shop/` bible + corpus in git | Confluence export → corpus refresh |
| Similar issues from `fixtures/similar-issues.json` | JQL against production Jira |
| `MOCK_LLM=true` for CI | Production LLM key + billing |

The demo proves **clarify mechanics + project context**, not a working Atlassian integration.

## Contract surface

External adapter or webhook relay should call:

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/webhooks/jira/issue-created` | Start clarify (body = issue fixture shape) |
| `POST` | `/webhooks/jira/comment-added` | Customer reply or `approve` |
| `GET` | `/health` | Healthcheck |
| `GET` | `/demo/issues/{key}` | Simulated ticket state |
| `POST` | `/demo/run-scenario/{name}` | End-to-end scenario on fixtures |

Payload contracts: [`openapi.yaml`](openapi.yaml), [`schemas/webhooks/`](schemas/webhooks/).

## Architecture

```
Webhook JSON → ElicitationEngine → Context pack (L1 bible + L2 corpus keywords + L3 fixtures)
              → LLM (or MOCK)     → InMemoryJiraStore (comments, description, status)
```

`JiraPort` is defined in [`src/ports/jira.py`](src/ports/jira.py). Only [`InMemoryJiraStore`](src/adapters/in_memory_jira.py) is implemented. See [`src/adapters/README.md`](src/adapters/README.md) for external `AtlassianJiraClient` guidance.

## How to run locally

```bash
cp .env.example .env   # MOCK_LLM=true by default
pip install -r requirements.txt
uvicorn src.main:app --host 0.0.0.0 --port 8080
```

Or with Docker:

```bash
cp .env.example .env
docker compose up --build
```

Health:

```bash
curl -s http://localhost:8080/health
```

Full scenario (fixtures → questions → reply → approve → `Ready for dev`):

```bash
curl -s -X POST http://localhost:8080/demo/run-scenario/catalog-report | jq .
```

Contrast **without** project context:

```bash
curl -s -X POST 'http://localhost:8080/demo/run-scenario/catalog-report?context=false' | jq .
```

Inspect simulated issue (after `run-scenario/catalog-report`):

```bash
curl -s http://localhost:8080/demo/issues/PROJ-123 | jq .
```

Example fragment (questions + internal audit log; citations are **not** sent to the customer in webhook responses — use this GET for howto):

```json
{
  "key": "PROJ-123",
  "status": "Ready for dev",
  "comments": [
    {
      "author": "jira-clarify-bot",
      "body": "**Clarify** — уточните, пожалуйста:\n\n1. В архитектуре каталог разделён: полный индекс в Elasticsearch и B2B-витрина в PostgreSQL..."
    }
  ],
  "elicitation": {
    "phase": "done",
    "internalLog": [
      {
        "action": "questions",
        "citations": ["bible#system-map", "corpus/b2b-vitrine", "PROJ-89"],
        "context": true
      },
      {
        "action": "draft",
        "citations": ["bible#integrations", "corpus/catalog-api", "PROJ-89"],
        "acceptance_criteria": ["Report includes SKU, name, list price..."]
      },
      { "action": "approved" }
    ]
  }
}
```

Webhooks accept optional `?context=false` (same as scenario). Payloads are validated against [`schemas/webhooks/`](schemas/webhooks/) (422 on invalid body).

## Project context (demo-shop)

- **L1** — [`context/demo-shop/bible.md`](context/demo-shop/bible.md) (glossary, system map, NFR)
- **L2** — keyword match over [`context/demo-shop/corpus/`](context/demo-shop/corpus/)
- **L3** — [`fixtures/similar-issues.json`](fixtures/similar-issues.json)

Profile: [`context/demo-shop/profile.yaml`](context/demo-shop/profile.yaml) — loaded at startup (`bible`, `corpus`, `jira_graph`, `question_policy`). Override profile via `CONTEXT_PROFILE`.

## Tests

```bash
MOCK_LLM=true pytest -q
```

No network required when `MOCK_LLM=true`. CI: [`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs the same on push/PR.

## Integration checklist (external)

If you connect real Jira **outside** this repo:

1. Implement `JiraPort` (`getIssue`, `addComment`, `updateDescription`, `transition`) against Jira REST v3.
2. Register webhooks in Jira → your relay → this service’s paths (or your fork with the real adapter injected).
3. Map ADF description/comments per project; configure AC custom field IDs.
4. Maintain bible/corpus in git; refresh corpus on schedule; optional JQL for L3 similar issues.
5. Provide `LLM_API_KEY`; set `MOCK_LLM=false` only in environments that should call the model.

**Do not expect** “paste Atlassian API token in `.env` and this repo talks to Jira” — that is intentionally out of scope.

## Environment

| Variable | Description |
|----------|-------------|
| `LLM_API_KEY` | OpenAI-compatible API key (optional if `MOCK_LLM=true`) |
| `LLM_BASE_URL` | API base URL |
| `LLM_MODEL` | Model name |
| `MOCK_LLM` | Fixed responses for CI/demo without network |
| `CONTEXT_PROFILE` | Context folder name under `context/` |
| `MAX_CLARIFY_ROUNDS` | Stop after N question rounds |

## License

MIT (demonstration / educational use).
