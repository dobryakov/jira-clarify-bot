# Jira adapters

## InMemoryJiraStore

Used by this demo repository for all runtime and test scenarios. No outbound HTTP.

## AtlassianJiraClient

**Not implemented in this repository.**

To connect to a real Jira Cloud instance, implement `JiraPort` in a separate integration repository:

- `getIssue` — REST `GET /rest/api/3/issue/{key}`
- `addComment` — `POST /rest/api/3/issue/{key}/comment`
- `updateDescription` — `PUT /rest/api/3/issue/{key}` with ADF body
- `transition` — transitions API for workflow statuses

Wire your client via dependency injection in a fork or deployment overlay. This demo only accepts webhook-shaped JSON and writes to `InMemoryJiraStore`.
