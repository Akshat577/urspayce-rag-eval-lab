---
doc_id: 10_api_error_codes
title: Meridian API Error Codes Reference
category: api
version: v3.0
effective_date: 2026-01-15
---

# Meridian API Error Codes Reference

All v3 REST endpoints return structured JSON error envelopes containing `error.code`, `error.message`, and `error.request_id`.

## Catalog of Platform Error Codes
- `ERR_AUTH_4018` (HTTP 401): SAML assertion timestamp exceeded the 120-second clock skew tolerance.
- `ERR_AUTH_4092` (HTTP 409): Refresh token reuse detected; entire session token family revoked.
- `ERR_BILL_4028` (HTTP 402): Active seat quota exhausted; upgrade plan or deactivate unused members before inviting.
- `ERR_WS_4291` (HTTP 429): Tenant concurrent export job limit exceeded. Each workspace is capped at **3 concurrent export jobs** (`POST /v3/exports`). Wait for an active job to complete before submitting another.
- `ERR_HOOK_5034` (HTTP 503): Webhook dead-letter queue overflow after sustained subscriber outage (>10,000 queued events per tenant).
