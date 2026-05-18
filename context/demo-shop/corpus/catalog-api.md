# Catalog API (read paths)

## B2B vitrine export

Read-only endpoint `GET /api/v1/b2b/export` returns active offers for authenticated B2B accounts.

- Source: PostgreSQL replica `b2b_ro`
- Max page size: 1000; for full dumps use **batch export job** (not synchronous pagination in request path)
- Forbidden: triggering Elasticsearch reindex from this API

## Report jobs

Scheduled exports registered in `report-scheduler`:

| Job | Source | Sink |
|-----|--------|------|
| `b2b-quarterly-sales` | vitrine + orders | `s3://demo-reports/b2b/sales/` |
| `catalog-sku-snapshot` | Elasticsearch | `s3://demo-reports/catalog/es/` |

New report types require component `catalog` and NFR review.
