# Demo Shop — Project Bible (redacted)

> Fictional e-commerce platform for demonstration. Not a real customer system.

## Glossary

| Term | Meaning |
|------|---------|
| **ERP** | Enterprise resource planning: in this org **1C** (Russia) and **SAP** (EU). Specify which contour in every integration ticket. |
| **B2B vitrine** | PostgreSQL-backed product storefront for business buyers (`b2b-vitrine` service). |
| **Full catalog index** | Elasticsearch cluster holding searchable SKU index for site search (read-optimized). |
| **order-manager** | Service owning order lifecycle; event-sourced writes. |

## System map

```
[Browser] → [API Gateway] → [b2b-vitrine] → PostgreSQL (offers, prices)
                         → [catalog-search] → Elasticsearch (full index)
                         → [order-manager] → Kafka → [fulfillment]
[ERP 1C / SAP] ←── event bus (async) ──→ [integration-adapter]
```

Reporting read paths must not block vitrine SLA (p99 **200 ms** on synchronous reads).

## Integrations

- **Between internal services:** prefer **Kafka events**; synchronous REST only for read-only queries with strict timeouts.
- **ERP:** no direct synchronous REST from vitrine to ERP in v1 architecture; use `integration-adapter` and nightly reconciliation jobs.
- **Exports:** batch reports land in **`s3://demo-reports/`** with date partitions; no PII columns unless legal approves a separate data contract.

## NFR

| Area | Target |
|------|--------|
| B2B vitrine read SLA | p99 200 ms |
| Batch report generation | ≤ 15 min for 50k SKUs |
| Catalog index rebuild | off-peak windows only |
| PII in reports | excluded by default; retention policy TBD in legal ADR |

## Accepted decisions

- ADR-014: Catalog search stays on Elasticsearch; vitrine prices authoritative in PostgreSQL.
- ADR-021: New ERP writes go through event bus, not point-to-point REST from catalog services.

## Components

| Component | Owner | Notes |
|-----------|-------|-------|
| `catalog` | Platform team | Search + reporting requests |
| `b2b-vitrine` | B2B squad | Storefront API |
| `integrations` | Integration team | ERP adapters |
