---
doc_id: 07_api_rate_limits_v2
title: REST API Rate Limits (Legacy v2.1)
category: api
version: v2.1
effective_date: 2025-03-01
---

# REST API Rate Limits (Legacy v2.1)

Note: This document describes the legacy v2.1 rate-limit schedule effective March 1, 2025. Check v3.0 release notes for current limits.

## Per-Workspace Request Quotas (v2.1)
- **Starter**: 30 requests per minute (`30 req/min`), burst allowance up to 45 requests over 10 seconds.
- **Pro**: 60 requests per minute (`60 req/min`), burst allowance up to 90 requests over 10 seconds.
- **Enterprise**: 300 requests per minute (`300 req/min`), burst allowance up to 450 requests over 10 seconds.

## Headers
Responses include `X-RateLimit-Limit`, `X-RateLimit-Remaining`, and `X-RateLimit-Reset`. Legacy v2.1 integrations also required `X-Legacy-Workspace-Id` on multi-tenant OAuth apps.
