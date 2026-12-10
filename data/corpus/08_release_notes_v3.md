---
doc_id: 08_release_notes_v3
title: Meridian Platform v3.0 Release Notes and Breaking Changes
category: release_notes
version: v3.0
effective_date: 2026-01-15
---

# Meridian Platform v3.0 Release Notes and Breaking Changes

Meridian v3.0 went GA on January 15, 2026, introducing expanded API throughput, stricter SAML cryptography, and cursor-based pagination.

## Updated API Rate Limits (Supersedes v2.1)
Effective January 15, 2026, v3.0 supersedes the legacy v2.1 rate-limit schedule for all workspaces:
- **Starter**: Remains unchanged at **30 requests per minute** (`30 req/min`).
- **Pro**: Doubled from 60 to **120 requests per minute** (`120 req/min`), with a 1.5x burst multiplier.
- **Enterprise**: Doubled from 300 to **600 requests per minute** (`600 req/min`), with custom burst ceilings on request.

## Removed Headers
The legacy `X-Legacy-Workspace-Id` header has been removed in v3.0. All requests must pass the workspace UUID in the URL path `/v3/workspaces/{workspace_id}/...`.
