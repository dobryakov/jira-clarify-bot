# B2B vitrine service

PostgreSQL schema `b2b` holds:

- `offers` — SKU, list price, stock flag, visibility
- `accounts` — buyer org (PII: contact email, legal name)

**SLA:** synchronous reads p99 200 ms. Batch exports must use replica and must not run on primary during peak hours (10:00–14:00 UTC).

Historical ticket **PROJ-89** implemented quarterly **sales** report from orders joined to offers — not the same as full **assortment** export.
