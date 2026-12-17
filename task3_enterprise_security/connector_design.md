# Enterprise connector design (Google Drive sandbox)

This implementation documents a connector design rather than requiring live Google credentials.

- **Scope:** one configured Drive folder containing HR policy documents.
- **Schedule:** incremental sync every 30 minutes; full reconciliation once per night.
- **Cursor:** persist the provider's modified-time / change token after each successful batch.
- **Freshness:** each ingested chunk stores `last_synced_at` in UTC ISO-8601 format. Search responses should expose this timestamp.
- **Change detection:** download changed files, calculate SHA-256, and re-index only when the hash differs from `index_registry.json`.
- **Deletion:** mark the source as deleted and remove its chunks after the provider confirms deletion.
- **Access control:** map Drive ACL/groups to `allowed_roles`; never broaden permissions when mapping fails (fail closed).
- **Reliability:** retry transient errors with exponential backoff; do not advance the cursor until a batch is committed.
- **Security:** OAuth service account with least privilege; secrets live in environment variables, never source control.
