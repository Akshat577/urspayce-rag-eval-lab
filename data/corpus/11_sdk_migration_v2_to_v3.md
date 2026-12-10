---
doc_id: 11_sdk_migration_v2_to_v3
title: Official Python and TypeScript SDK Migration Guide (v2 to v3)
category: sdk
version: v3.0
effective_date: 2026-01-15
---

# Official Python and TypeScript SDK Migration Guide (v2 to v3)

Upgrading from SDK `2.x` to `3.x` aligns client constructors and pagination with the v3 REST API.

## Client Initialization
In v2, applications initialized a global singleton via `meridian.connect(api_key=...)`. In v3, global singletons are removed in favor of explicit client instances:
- Python: `client = MeridianClient.from_env()` (reads `MERIDIAN_API_KEY` and `MERIDIAN_REGION`).
- TypeScript: `const client = MeridianClient.fromEnv();`

## Cursor Pagination
Offset-based pagination (`?offset=100&limit=50`) is deprecated for list endpoints. All v3 list methods return `next_cursor` and `has_more`, supporting deterministic keyset pagination up to `limit=200` items per page.
