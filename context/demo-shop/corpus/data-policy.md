# Data policy (excerpt)

- Customer PII must not appear in operational reports unless field approved in `LEGAL-PII-REGISTER`.
- Report files in S3: default retention **90 days**, bucket policy denies public ACLs.
- Access: role `report-reader` for PM/analytics; audit log enabled.

Gap: assortment export PII rules were not finalized when this corpus was written — escalate to legal for retention and access list.
