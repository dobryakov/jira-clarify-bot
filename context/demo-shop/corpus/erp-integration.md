# ERP integration contours

## 1C (Russia)

Nightly stock sync via `integration-adapter-1c`. Write-back of orders is async.

## SAP (EU)

Pricing updates via IDoc ingestion; no direct catalog service calls.

Tickets mentioning "ERP integration" must name **1C vs SAP** and **read vs write**. Default for catalog reporting: **no ERP scope** unless explicitly required.
