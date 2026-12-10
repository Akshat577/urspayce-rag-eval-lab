---
doc_id: 12_graphql_deprecation
title: GraphQL Beta Deprecation and Sunset Schedule
category: api
version: v3.0
effective_date: 2026-02-01
---

# GraphQL Beta Deprecation and Sunset Schedule

The experimental `/graphql` beta endpoint introduced in 2024 is officially deprecated and will be permanently shut down on **September 30, 2026**.

## Deprecation Signals and Migration Path
- Starting March 1, 2026, every `/graphql` response includes the HTTP header `X-Meridian-Deprecation-Warn: sunset=2026-09-30`.
- All query capabilities (spaces, tasks, permission checks, and audit queries) now have full parity on `/v3/workspaces/{workspace_id}/...` REST endpoints.
- Workspaces still calling `/graphql` after September 30, 2026 will receive HTTP `410 Gone`.
